from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import check
import poster_run


class VariantTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.spec = self.out / "source.json"
        self.spec.write_text("{}")
        self.args = SimpleNamespace(spec=self.spec, out=self.out, mode="audit", plan_only=True,
                                    skip_plan=True, content_plan=None, render=False, autofit=False,
                                    element_density=None, kit=None, system=False, autodiscover=False, node=None)
        for column in (1, 2, 3):
            folder = self.out / f"columns-{column}"
            (folder / "preview").mkdir(parents=True)
            (folder / "preview/page-0001.png").write_bytes(b"old render")
            (folder / "draft.png").write_bytes(b"old draft")

    @staticmethod
    def execute(command, **kwargs):
        folder = Path(command[command.index("--out") + 1])
        error = folder.name == "columns-1"
        if not error:
            name = "preview/page-0001.png" if "--render" in command else "draft.png"
            (folder / name).write_bytes(b"current")
        return subprocess.CompletedProcess(command, int(error), "diagnostics", "")

    def run_variants(self):
        with patch("subprocess.run", side_effect=self.execute), patch("poster_preview.variants_contact") as contact:
            with redirect_stdout(StringIO()):
                self.assertEqual(poster_run.variants(self.args), 1)
        rows = json.loads((self.out / "variants.json").read_bytes())
        self.assertIsNone(rows[0]["preview"])
        self.assertEqual(contact.call_args.args[0], [r["preview"] for r in rows[1:]])
        for row in rows[1:]:
            self.assertEqual(Path(row["preview"]).read_bytes(), b"current")
            self.assertIn("--no-autofit", row["command"])
        return rows

    def test_draft_uses_only_current_children(self):
        for row in self.run_variants()[1:]:
            self.assertEqual(Path(row["preview"]).name, "draft.png")
            self.assertIn("audit", row["command"])

    def test_render_mode_and_backend_are_preserved(self):
        self.args.render = True
        self.args.plan_only = False
        for mode, kit, batched in [("fast", None, True), ("audit", None, False), ("fast", "kit.js", False)]:
            self.args.mode = mode
            self.args.kit = kit
            with patch.object(poster_run, "_render_batch") as batch:
                rows = self.run_variants()
                self.assertEqual(batch.called, batched)
                if batched:
                    self.assertEqual(batch.call_args.args[2], ["--system"])
            for row in rows[1:]:
                self.assertIn("--render", row["command"])
                self.assertEqual("--kit" in row["command"], bool(kit))
                self.assertEqual("audit" in row["command"], mode == "audit")
                self.assertEqual(Path(row["preview"]).name, "page-0001.png")

    def test_invalid_auxiliary_input_clears_prior_success(self):
        for preflight in (True, False):
            for key in ("spec", "plan"):
                self.spec.write_text("null")
                args = SimpleNamespace(preflight=preflight, variants=not preflight, out=self.out,
                                       plan=None, spec=None)
                setattr(args, key, self.spec)
                report = self.out / ("preflight.json" if preflight else "variants.json")
                report.write_text('[{"exit_code": 0, "preview": "prior.png"}]')
                with redirect_stdout(StringIO()):
                    self.assertEqual(poster_run._auxiliary(args, None), 1)
                data = json.loads(report.read_bytes())
                if preflight:
                    self.assertEqual(data["status"], "FAILED")
                else:
                    self.assertEqual(data, [])

    def test_missing_batch_backend_allows_individual_rendering(self):
        self.args.render = True
        self.args.plan_only = False
        self.args.mode = "fast"
        with patch.object(poster_run, "_render_batch", side_effect=RuntimeError("no raster")), patch("sys.stderr", new_callable=StringIO) as log:
            rows = self.run_variants()
        self.assertIn("no raster", log.getvalue())
        self.assertTrue(all("--render" in row["command"] for row in rows[1:]))
