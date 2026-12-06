from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import parity


class AuditTests(unittest.TestCase):
    def fixture(self, root):
        folder = root / "sample"
        preview = folder / "preview"
        preview.mkdir(parents=True)
        (preview / "page-0001.png").write_bytes(b"preview")
        deck = folder / "deck.pptx"
        with ZipFile(deck, "w") as package:
            package.writestr(ZipInfo("ppt/slides/slide1.xml"), b"editable")
        for name in ("qa.json", "qa-rendered.json"):
            (folder / name).write_text(json.dumps({"deck": str(deck), "checks": []}), encoding="utf8")
        for name in ("layout.json", "content-plan.json"):
            (folder / name).write_text("{}", encoding="utf8")
        for name in ("run.json", "run-manifest.json"):
            report = dict(render="RENDERED_ONCE", status="RENDERED_QA_PASS")
            if name == "run-manifest.json":
                report.update(exit_code=0, parameters={"mode": "audit"},
                              artifact_hashes={deck.name: sha256(deck.read_bytes()).hexdigest()})
            (folder / name).write_text(json.dumps(report), encoding="utf8")
        return folder

    @patch.dict(parity.CASES, {"sample": 1}, clear=True)
    def test_audit_tracks_editable_and_visual_output_and_checks_qa_binding(self):
        with TemporaryDirectory() as tmp:
            left = self.fixture(Path(tmp) / "a")
            right = self.fixture(Path(tmp) / "b")
            baseline = parity.snapshot(left.parent)
            self.assertEqual(baseline, parity.snapshot(right.parent))
            self.assertIn("sample/ppt/slides/slide1.xml", baseline)
            self.assertIn("sample/deck.pptx", baseline)
            (right / "preview/page-0001.png").write_bytes(b"changed")
            self.assertNotEqual(baseline, parity.snapshot(right.parent))
            (right / "qa.json").write_bytes((left / "qa.json").read_bytes())
            with self.assertRaisesRegex(ValueError, "wrong QA binding"):
                parity.snapshot(right.parent)

    @patch.dict(parity.CASES, {"sample": 1}, clear=True)
    def test_cached_or_partial_runs_are_not_cold_audits(self):
        with TemporaryDirectory() as tmp:
            folder = self.fixture(Path(tmp))
            (folder / "qa-rendered.json").unlink()
            with self.assertRaisesRegex(ValueError, "missing audit output"):
                parity.snapshot(folder.parent)
            (folder / "run.json").write_text(
                json.dumps(dict(status="RENDERED_QA_PASS", render="INPUT_HIT")), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "expected a cold render"):
                parity.snapshot(folder.parent)

    @patch.dict(parity.CASES, {"sample": 1}, clear=True)
    def test_changed_presentation_invalidates_manifest(self):
        with TemporaryDirectory() as tmp:
            folder = self.fixture(Path(tmp))
            (folder / "deck.pptx").write_bytes(b"unrelated presentation")
            with self.assertRaisesRegex(ValueError, "unverified artifact"):
                parity.snapshot(folder.parent)

    @patch.dict(parity.CASES, {"sample": 1}, clear=True)
    def test_first_fast_render_is_not_an_audit(self):
        with TemporaryDirectory() as tmp:
            folder = self.fixture(Path(tmp))
            path = folder / "run-manifest.json"
            manifest = json.loads(path.read_bytes())
            manifest["parameters"]["mode"] = "fast"
            path.write_text(json.dumps(manifest), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "expected a cold render"):
                parity.snapshot(folder.parent)
