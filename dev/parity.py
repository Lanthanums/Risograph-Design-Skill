"""Compare two cold v5 testkit audit runs made with the same fonts and renderer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

CASES = {"rocks-outline": 13, "rocks-pictures-outline": 13, "night-line-outline": 15,
         "night-line-off": 15, "seed-shelf": 13, "poster-night-bus-outline": 1,
         "poster-reading-outline": 1, "poster-repair-outline": 1, "poster-repair-plan": 1,
         "poster-riders-outline": 1}


def route(case):
    return "poster" if case.startswith("poster-") else "deck"


def build(root, kit, out, case):
    flag = "--outline" if case.endswith("-outline") else "--plan"
    command = [sys.executable, f"scripts/{route(case)}_run.py", flag, kit / (case + ".json"),
               "--out", out / case, "--auto", "--mode", "audit"]
    if route(case) == "deck" and flag == "--plan":
        command.append("--require-storyboard")
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
               RISO_DESIGN_STATE_DIR=str(out / "state" / case))
    with (out / (case + ".log")).open("wb") as log:
        subprocess.run(command, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=600)
    print(case, flush=True)


def snapshot(out):
    result = {}
    for case, count in CASES.items():
        folder = out / case
        for name in ("run.json", "run-manifest.json"):
            if json.loads((folder / name).read_bytes())["status"] != "RENDERED_QA_PASS":
                raise ValueError(f"failed audit in {folder / name}")
        pages = sorted((folder / "preview").glob("page-*.png"))
        if len(pages) != count:
            raise ValueError(f"{case} expected {count} pages, got {len(pages)}")
        for page in pages:
            result[f"{case}/{page.name}"] = sha256(page.read_bytes()).hexdigest()
        with zipfile.ZipFile(folder / (route(case) + ".pptx")) as package:
            for part in package.namelist():
                if part.startswith("ppt/"):
                    result[f"{case}/{part}"] = sha256(package.read(part)).hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--kit", type=Path, help="unpacked release testkit, omit to inspect existing output")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    out = args.output.resolve()
    if args.kit:
        out.mkdir(parents=True, exist_ok=False)
        with ThreadPoolExecutor(args.jobs) as pool:
            list(pool.map(lambda case: build(args.root.resolve(), args.kit.resolve(), out, case), CASES))
    current = snapshot(out)
    if args.compare:
        original = snapshot(args.compare)
        changed = sorted(k for k in current.keys() | original.keys() if current.get(k) != original.get(k))
        if changed:
            raise SystemExit(f"{len(changed)} mismatches\n" + "\n".join(changed))
    print(len(CASES), "audits,", sum(CASES.values()), "pages,", len(current), "digests")


if __name__ == "__main__":
    main()
