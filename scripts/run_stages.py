"""Stage timing, CLI execution and diagnostic logs for one authoring run."""
from contextlib import redirect_stderr, redirect_stdout
import importlib
import io
from pathlib import Path
import subprocess
import sys
import time


class Stages:
    def __init__(self, out, *, artifact, verbose=False):
        self.out = Path(out)
        self.artifact = artifact
        self.verbose = verbose
        self.timings = {}
        self.results = {}

    def timed(self, name, fn):
        started = time.perf_counter()
        try:
            result = fn()
            self.results[name] = {"exit_code": getattr(result, "returncode", 0)}
            return result
        except Exception:
            self.results[name] = {"exit_code": 1}
            raise
        finally:
            self.timings[name] = round(time.perf_counter() - started, 4)

    def _execute(self, module, args):
        argv = list(map(str, args))
        if module == "render" and self.artifact == "poster":
            # Poster conversion retains the bounded subprocess contract.
            return subprocess.run([sys.executable, str(Path(__file__).with_name("render.py")), *argv],
                                  capture_output=True, text=True, encoding="utf-8", timeout=300)
        stdout = io.StringIO()
        stderr = stdout if self.artifact == "deck" else io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = importlib.import_module(module).main(argv)
        return subprocess.CompletedProcess([module, *argv], rc, stdout.getvalue(),
                                           "" if stderr is stdout else stderr.getvalue())

    def command(self, name, args):
        module = name.split("-")[0]
        result = self.timed(name, lambda: self._execute(module, args))
        log = (result.stdout or "") + (result.stderr or "")
        (self.out / (name + ".log")).write_text(log, encoding="utf-8")
        if self.verbose:
            print(log)
        if result.returncode:
            failed = [line.strip() for line in log.splitlines() if "[FAIL]" in line]
            if self.artifact == "deck":
                self.results[name]["exit_code"] = 1
                detail = "\n".join(failed[:12]) if failed else log[-900:]
                raise ValueError(f"{name} failed ({name}.log has the full report):\n{detail}")
            detail = " | ".join(failed or log.strip().splitlines()[-12:])
            raise RuntimeError(f"{name} failed ({result.returncode}): {detail}")
        return result
