import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from check import SCRIPTS
import input_cache
from artifact_io import sha, write_json


class OutputTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "out"
        self.out.mkdir()

    def test_failed_invocation_never_binds_stale_artifacts(self):
        plan = self.root / "bad.json"
        for route, mode, value in (("deck", "--plan", {}), ("poster", "--plan", []),
                                   ("deck", "--spec", {"pages": [None]}),
                                   ("deck", "--spec", {"meta": None})):
            with self.subTest(route=route, value=value):
                write_json(plan, value)
                (self.out / f"{route}.pptx").write_bytes(b"previous")
                (self.out / f"{route}.style.json").write_text("corrupt")
                write_json(self.out / "run.json", {"status": "RENDERED_QA_PASS"})
                cmd = [sys.executable, f"{route}_run.py", mode, plan, "--mode", "audit",
                       "--out", self.out]
                if mode == "--spec":
                    cmd.append("--skip-plan")
                result = subprocess.run(cmd, cwd=SCRIPTS, capture_output=True,
                                        env=dict(os.environ, RISO_DESIGN_STATE_DIR=str(self.root / "state")))
                self.assertEqual(result.returncode, 1)
                for name in ("run.json", "summary.json", "run-manifest.json"):
                    report = json.loads((self.out / name).read_bytes())
                    self.assertEqual(report["status"], "FAILED")
                self.assertFalse(set(report["artifact_hashes"]) & {f"{route}.pptx", f"{route}.style.json"})
                self.assertEqual((self.out / f"{route}.pptx").read_bytes(), b"previous")

    def test_only_manifest_outputs_reach_cache(self):
        cache = self.root / "cache"
        target = self.root / "new"
        for name in ("run.json", "timings.json", "summary.json"):
            write_json(self.out / name, {"status": "PLANNED", "render": "NOT_REQUESTED"})
        for name in ("poster.pptx", "draft.png", "wireframe.png", "personal.json"):
            (self.out / name).write_bytes(b"image")
        owned = {name: sha(self.out / name) for name in ("draft.png", "wireframe.png")}
        write_json(self.out / "run-manifest.json", {"artifact_hashes": owned, "status": "PLANNED"})
        payload = {"options": {"plan_only": True}}
        input_cache.store(cache, self.out, payload)
        self.assertIsNone(input_cache.restore(cache, target, expected_payload={"options": {}}))
        self.assertFalse(target.exists())
        self.assertEqual(input_cache.restore(cache, target, expected_payload=payload)["cache"], "INPUT_HIT")
        self.assertEqual({p.name for p in target.iterdir()},
                         {*owned, "run.json", "timings.json", "summary.json", "run-manifest.json"})
        (cache / "draft.png").write_bytes(b"corrupt")
        self.assertIsNone(input_cache.restore(cache, target))

    def test_webp_changes_invalidate_the_deck_cache(self):
        from unittest.mock import patch
        from PIL import Image
        from deck_picture import resolve
        source = self.root / "source.json"
        image = self.root / "art.webp"
        write_json(source, {"image": image.name})
        keys = []
        with patch.dict(os.environ, RISO_DESIGN_STATE_DIR=str(self.root)):
            for color in ("red", "blue"):
                Image.new("RGB", (405, 410), color).save(image)
                self.assertEqual(resolve(image.name, self.root)["path"], str(image.resolve()))
                directory, payload = input_cache.key({"spec": source}, {"system": True, "artifact": "deck"})
                self.assertEqual(payload["assets"][str(image.resolve())], sha(image))
                keys.append(directory)
        self.assertNotEqual(*keys)

    def test_review_anchors_and_generated_paths(self):
        cache = self.root / "cache"
        target = self.root / "new"
        review = "visual/review.json"
        (self.out / "visual").mkdir()
        (target / "visual").mkdir(parents=True)
        for name in ("run.json", "timings.json", "summary.json"):
            write_json(self.out / name, {"status": "RENDERED_QA_PASS"})
        write_json(self.out / review, {"reviewer": "", "pptx_sha256": "new"})
        write_json(self.out / "compiled-spec.json", {})
        owned = {name: sha(self.out / name) for name in (review, "compiled-spec.json")}
        write_json(self.out / "run-manifest.json",
                   {"artifact_hashes": owned, "status": "RENDERED_QA_PASS"})
        input_cache.store(cache, self.out, {})
        for anchor, expected in (("new", "local"), ("old", "")):
            write_json(target / review, {"reviewer": "local", "pptx_sha256": anchor})
            self.assertEqual(input_cache.restore(cache, target)["cache"], "INPUT_HIT")
            self.assertEqual(json.loads((target / review).read_bytes())["reviewer"], expected)
            manifest = json.loads((target / "run-manifest.json").read_bytes())
            self.assertEqual(manifest["parameters"]["spec"], str(target.resolve() / "compiled-spec.json"))
            self.assertEqual(manifest["artifact_hashes"][review], sha(target / review))
