import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from check import SCRIPTS
from artifact_io import sha, write_json
import input_cache
import metric_cache
import render
import render_cache


class CacheContracts(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, RISO_DESIGN_STATE_DIR=tmp.name, USERPROFILE=tmp.name, HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)

    def test_key_tracks_selected_binary_build_and_home_assets(self):
        soffice = self.root / "console.com"
        soffice.write_bytes(b"exe")
        photo = self.root / "image.webp"
        photo.write_bytes(b"original")
        media = self.root / "plates"
        media.mkdir()
        background = media / "bg1.jpg"
        background.write_bytes(b"plate")
        source = self.root / "brief.json"
        write_json(source, {"image": "~/image.webp", "meta": {"media": "~/plates"}})
        def key():
            return input_cache.key({"spec": source}, {"system": True, "artifact": "deck"})
        with patch.object(render, "find_soffice", return_value=str(soffice)):
            first, payload = key()
            self.assertIn(str(soffice.resolve()), payload["renderer"])
            self.assertEqual(payload["assets"][str(photo.resolve())], sha(photo))
            self.assertEqual(payload["assets"][str(background.resolve())], sha(background))
            (self.root / "version.ini").write_text("buildid=next")
            second, _ = key()
            self.assertNotEqual(first, second)
            soffice.write_bytes(b"new executable")
            self.assertNotEqual(second, key()[0])

    def test_private_environment_and_optional_renderer(self):
        with patch.dict(os.environ, RISOSLIDES_SOFFICE="missing-soffice", RISO_TOKEN="private-value"):
            key, payload = input_cache.key({}, {"system": True})
            self.assertNotIn("private-value", json.dumps(payload))
            os.environ["RISO_TOKEN"] = "changed"
            self.assertNotEqual(key, input_cache.key({}, {"system": True})[0])
            with self.assertRaises(ValueError):
                render.find_soffice()

    def test_cache_lookup_keeps_render_dependencies_lazy(self):
        code = """import sys, input_cache
input_cache.key({}, {'system': True})
assert not set(sys.modules) & {'PIL', 'numpy', 'pptx', 'pymupdf'}
"""
        subprocess.run([sys.executable, "-S", "-c", code], cwd=SCRIPTS, check=True)

    def test_invalid_optional_metrics_are_misses(self):
        bank = self.root / "bank.json"
        for bad in ([], None, 7, {"face": "bad"}, {"face": {"lines": "bad"}}, {"face": float("nan")}):
            write_json(bank, bad)
            with patch.object(metric_cache, "_bank", None), patch.object(metric_cache, "_path", return_value=bank):
                self.assertIsNone(metric_cache.get("face"))

    def test_verified_render_requires_matching_source_and_retained_pdf(self):
        preview = self.root / "preview"
        preview.mkdir()
        deck = self.root / "deck.pptx"
        deck.write_bytes(b"source")
        page = preview / "page-0001.png"
        page.write_bytes(b"sample png")
        pdf = preview / "deck.pdf"
        pdf.write_bytes(b"sample pdf")
        info = dict(source_sha256=sha(deck), dpi=110, pages=[page.name], png_hashes={page.name: sha(page)})
        write_json(preview / "render.json", info)
        with patch.object(render, "find_soffice", return_value=None):
            signature = render_cache.identity(deck, ["--system", "--keep-pdf"], font_rows=[])
        record = render_cache.remember(deck, preview, [], signature=signature)
        self.assertIsNotNone(render_cache.verified(preview, record["key"]))
        for damage in ("pdf", "source", "identity", "extra"):
            bad = json.loads(json.dumps(record))
            if damage == "pdf":
                del bad["files"][pdf.name]
            if damage == "source":
                write_json(preview / "render.json", dict(info, source_sha256="other"))
                bad["files"]["render.json"] = sha(preview / "render.json")
            if damage == "identity":
                bad["identity"]["options"]["dpi"] = 115
            if damage == "extra":
                (preview / "notes.txt").write_text("personal")
                bad["files"]["notes.txt"] = sha(preview / "notes.txt")
            write_json(preview / ".render-cache.json", bad)
            self.assertIsNone(render_cache.verified(preview, record["key"]), damage)
            write_json(preview / "render.json", info)

    def test_metrics_follow_workspace_and_flush_to_original_owner(self):
        with patch.multiple(metric_cache, _location=None, _bank=None, _enabled=False, _dirty=False,
                            _hits=0, _misses=0):
            metric_cache.enable()
            metric_cache.put("first", 2)
            a = metric_cache._path()
            other = self.root / "second"
            other.mkdir()
            with patch.dict(os.environ, RISO_DESIGN_STATE_DIR=str(other)):
                b = metric_cache._path()
                write_json(b, {"second": 4})
                self.assertIsNone(metric_cache.get("first"))
                self.assertEqual(metric_cache.get("second"), 4)
                metric_cache.enable()
                metric_cache.put("third", 8)
            metric_cache.flush()
            self.assertEqual(json.loads(a.read_bytes()), {"first": 2})
            self.assertEqual(json.loads(b.read_bytes()), {"second": 4, "third": 8})

    def test_malformed_fit_recomputed_and_valid_fit_reused(self):
        from typefit import Fit
        fit = Fit("hello", ("hello",), "Example", 18, False, 1.2, 0, 40, 20, 21)
        with patch.multiple(metric_cache, _location=metric_cache._path(), _bank={}, _dirty=False):
            for invalid in (42, {}, {"lines": "missing"}, dict(fit.to_dict(), lines=[]),
                            dict(fit.to_dict(), font=None), dict(fit.to_dict(), height=float("nan"))):
                metric_cache.put("f", invalid)
                self.assertIsNone(metric_cache.get("f", decode=Fit.from_record))
            metric_cache.put("f", fit.to_dict())
            self.assertEqual(metric_cache.get("f", decode=Fit.from_record), fit)

    def test_doctor_rejects_a_previous_renderer(self):
        import doctor
        binary = self.root / "office.exe"
        binary.write_bytes(b"first")
        env = self.root / "env.json"
        route = ["soffice+fitz", str(binary), None]
        record = dict(ready=True, ready_render=True, renderer_route=route, soffice=str(binary),
                      interpreter=sys.executable, dependencies={}, state_dir=str(doctor.state_dir()),
                      profile_path=str(render.profile_path()),
                      engine_version=doctor.engine_version(), probe_code_hash="same",
                      renderer_version=doctor.renderer_version(binary),
                      binaries=render_cache.binary_stamps(route[1:]))
        write_json(env, record)
        def check():
            return doctor._verified_probe(env, SCRIPTS.parent, {}, "same")
        with patch.object(render, "pick_route", return_value=route), patch.object(
                render, "find_soffice", return_value=str(binary)):
            self.assertEqual(check(), record)
            write_json(env, dict(record, ready=False))
            self.assertIsNone(check())
            write_json(env, record)
            with patch.dict(os.environ, RISO_RENDER_PROFILE=str(self.root / "alternate")):
                self.assertIsNone(check())
            binary.write_bytes(b"replacement")
            self.assertIsNone(check())
        with patch.object(render, "pick_route", side_effect=ValueError("missing renderer")):
            self.assertIsNone(check())

    def test_render_metadata_preserves_order_and_page_hashes(self):
        source = self.root / "file.pptx"
        source.write_bytes(b"deck")
        images = [self.root / name for name in ("page-0002.png", "page-0001.png")]
        for image in images:
            image.write_bytes(image.name.encode())
        result = render.render_metadata(source, "kit", 72, iter(images), batch=True)
        self.assertEqual(result["pages"], [p.name for p in images])
        self.assertEqual(result["source_sha256"], sha(source))
        self.assertEqual(result["png_hashes"], {p.name: sha(p) for p in images})
        self.assertTrue(result["batch"])

    def test_doctor_cache_uses_the_expanded_output(self):
        import doctor
        with patch.object(render, "pick_route", return_value=None):
            doctor.inspect("~/probe/out")
        self.assertTrue((self.root / "probe" / "out" / "doctor-report.json").is_file())
        self.assertTrue((self.root / "probe" / ".riso-state" / "env.json").is_file())

    def test_doctor_refresh_uses_an_empty_kit_destination(self):
        import doctor
        from PIL import Image

        def convert(route, deck, directory):
            path = Path(directory) / "probe.pdf"
            path.parent.mkdir()
            path.write_bytes(b"%PDF-")
            return str(path), {}

        def raster(route, pdf, directory, dpi):
            path = Path(directory)
            path.mkdir(exist_ok=False)
            Image.new("RGB", (144, 144), "black").save(path / "page-0001.png")

        with patch.object(render, "to_pdf", side_effect=convert), patch.object(render, "render_pdf", side_effect=raster):
            for _ in range(2):
                self.assertEqual(doctor._probe(("kit", "node", "cli"), self.root), "PASS")
        self.assertTrue((self.root / "renderer-probe/png/page-0001.png").is_file())
