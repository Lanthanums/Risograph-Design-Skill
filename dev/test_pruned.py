"""Exercise both script sets from disk with the other route physically absent."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from check import ROOT, SCRIPTS
from input_cache import pipeline_code


def isolate(root, route):
    scripts = root / "scripts"
    scripts.mkdir(parents=True)
    for name in pipeline_code(SCRIPTS, route):
        shutil.copyfile(SCRIPTS / name, scripts / name)
    shutil.copyfile(ROOT / "VERSION", root / "VERSION")
    return scripts


class PrunedImports(unittest.TestCase):
    def test_all_owned_imports_resolve_without_other_pipeline(self):
        code = """import importlib, pathlib, sys
root = pathlib.Path.cwd()
sys.path.insert(0, str(root))
for path in sorted(root.glob('*.py')):
    module = importlib.import_module(path.stem)
    assert pathlib.Path(module.__file__).resolve() == path, path
"""
        for route in ("deck", "poster"):
            with self.subTest(route=route), TemporaryDirectory() as tmp:
                scripts = isolate(Path(tmp), route)
                env = dict(os.environ, RISO_DESIGN_STATE_DIR=str(Path(tmp) / "state"))
                subprocess.run([sys.executable, "-E", "-B", "-c", code], cwd=scripts, env=env, check=True)
