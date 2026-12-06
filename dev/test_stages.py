import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from check import SCRIPTS
from run_stages import Stages


class StageTests(unittest.TestCase):
    def test_cli_state_and_failure_diagnostics(self):
        original = sys.argv
        def main(argv):
            self.assertIs(sys.argv, original)
            self.assertEqual(argv, ["--deck", "sheet.pptx"])
            print("[PASS] other")
            print("[FAIL] overlap", file=sys.stderr)
            return 4

        for route, error, code in [("deck", ValueError, 1), ("poster", RuntimeError, 4)]:
            with TemporaryDirectory() as tmp, patch("run_stages.importlib.import_module") as load:
                load.return_value.main = main
                run = Stages(tmp, artifact=route)
                with self.assertRaisesRegex(error, "overlap") as caught:
                    run.command("qa-rendered", ["--deck", Path("sheet.pptx")])
                self.assertNotIn("[PASS]", str(caught.exception))
                self.assertIn("[PASS]", (Path(tmp) / "qa-rendered.log").read_text())
                self.assertEqual(run.results["qa-rendered"]["exit_code"], code)
                self.assertIn("qa-rendered", run.timings)
                self.assertIs(sys.argv, original)
                load.assert_called_once_with("qa")

    def test_poster_timeout(self):
        with TemporaryDirectory() as tmp, patch("subprocess.run") as call:
            call.side_effect = subprocess.TimeoutExpired("render", 300)
            run = Stages(tmp, artifact="poster")
            with self.assertRaises(subprocess.TimeoutExpired):
                run.command("render", [])
            self.assertEqual(call.call_args.kwargs["timeout"], 300)
            self.assertEqual(run.results["render"]["exit_code"], 1)

    def test_imports_leave_exception_hook_alone(self):
        code = """import sys
hook = sys.excepthook
import build_deck, build_poster, qa, render, layout_check, doctor
assert sys.excepthook is hook
"""
        subprocess.run([sys.executable, "-c", code], cwd=SCRIPTS, check=True)

    def test_cli_reports_unicode_on_legacy_console(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "例.json"
            source.write_text("{}", encoding="utf-8")
            result = subprocess.run([sys.executable, "deck_run.py", "--plan", str(source),
                                     "--out", str(Path(tmp) / "例"), "--mode", "audit"],
                                    cwd=SCRIPTS, capture_output=True, encoding="utf-8",
                                    env=dict(os.environ, PYTHONIOENCODING="cp1252",
                                             RISO_DESIGN_STATE_DIR=tmp))
            self.assertEqual(result.returncode, 1)
            self.assertIn("status: FAILED", result.stdout)
            self.assertIn("例", result.stdout)
            self.assertNotIn("UnicodeEncodeError", result.stderr)

    def test_renderer_profile_is_invocation_local(self):
        import render
        with TemporaryDirectory() as root, patch.dict(os.environ, RISO_RENDER_PROFILE="old"):
            profile = str(Path(root) / "profile")
            batch = Path(root) / "batch.json"
            batch.write_text("[]")
            with patch.dict(os.environ, RISO_DESIGN_STATE_DIR=root), patch.object(render, "batch_render", return_value=[]) as call:
                with patch("builtins.print"):
                    self.assertEqual(render.main(["--profile", profile, "--batch", str(batch)]), 0)
                self.assertEqual(os.environ["RISO_RENDER_PROFILE"], "old")
                self.assertEqual(call.call_args.kwargs["profile"], profile)
                self.assertEqual(render.prepare_profile(profile), Path(profile).resolve())

    def test_kit_receives_profile_in_both_child_processes(self):
        import render
        with TemporaryDirectory() as tmp, patch.dict(os.environ, RISO_RENDER_PROFILE="parent"):
            route = ("kit", "node", "cli.js")
            with patch("subprocess.run") as call:
                call.return_value = subprocess.CompletedProcess([], 0, "{}", "")
                pdf, _ = render.to_pdf(route, "deck.pptx", tmp, profile="child")
                render.render_pdf(route, pdf, tmp, 110, profile="child")
            self.assertEqual([c.args[0][2] for c in call.call_args_list], ["convert", "render"])
            for c in call.call_args_list:
                self.assertEqual(c.kwargs["env"]["RISO_RENDER_PROFILE"], os.path.abspath("child"))
            self.assertEqual(os.environ["RISO_RENDER_PROFILE"], "parent")
