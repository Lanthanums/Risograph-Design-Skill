"""Offline architecture report and release manifest check. Run from any directory."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
from input_cache import pipeline_code


def imports(tree):
    # Include local imports, literal lazy imports, and validator/renderer dispatch.
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (item.name for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield node.module
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant):
            name = node.args[0].value
            if isinstance(node.func, ast.Name) and node.func.id == "__import__":
                yield name
            elif isinstance(node.func, ast.Name) and node.func.id == "command" and isinstance(name, str):
                yield name.split("-")[0]
            elif isinstance(node.func, ast.Attribute) and node.func.attr == "import_module":
                yield name


def graph():
    files = {p.stem: p for p in SCRIPTS.glob("*.py")}
    return {name: set(imports(ast.parse(p.read_bytes(), filename=str(p)))) & files.keys()
            for name, p in sorted(files.items())}


def reachable(edges, start):
    seen = set()
    pending = list(edges[start])
    while pending:
        name = pending.pop()
        if name not in seen:
            seen.add(name)
            pending.extend(edges[name] - seen)
    return seen


def cycles(edges):
    paths = {m: reachable(edges, m) for m in edges}
    return {" ".join(sorted(d for d in deps if m in paths[d]))
            for m, deps in paths.items() if m in deps}


# Delete entries as each pre-existing component is broken.
BASELINE = {
    "layout metric_cache riso_kit textmetrics typefit",
    "compose element_runtime elements elements_b graphic_recipes place_decor poster_legacy_compose",
    "deck_paper_stock deck_picture",
    "poster_editorial poster_layouts",
    "infographic poster_contract poster_dialects poster_direction poster_flow poster_print",
}


def owners():
    # The full-run cache and architecture check must agree on route ownership.
    routes = {r: {Path(f).stem for f in pipeline_code(SCRIPTS, r)} for r in ("deck", "poster")}
    return {m: "shared" if m in routes["deck"] & routes["poster"] else
            "deck" if m in routes["deck"] else "poster" for m in routes["deck"] | routes["poster"]}


def manifest():
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sorted(tracked)
            if p and p != "MANIFEST.json" and not p.startswith((".github/", "dev/"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-manifest", action="store_true")
    parser.add_argument("--graph", action="store_true", help="print the full dependency map")
    args = parser.parse_args()
    edges = graph()
    owner = owners()
    errors = []
    for name, deps in edges.items():
        if args.graph:
            print(f"{owner[name]:6} {name} -> {' '.join(sorted(deps))}")
        for dep in sorted(deps):
            if owner[name] != "shared" and owner[dep] not in ("shared", owner[name]):
                if (name, dep) != ("content_plan", "deck_content_plan"):
                    errors.append(f"cross-route dependency {name} -> {dep}")
    if cycles(edges) != BASELINE:
        errors.append(f"unexpected cycle inventory {sorted(cycles(edges))}")
    path = ROOT / "MANIFEST.json"
    expected = manifest()
    if args.write_manifest:
        path.write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8", newline="\n")
    actual = json.loads(path.read_bytes())
    if actual != expected:
        errors.append("manifest differs " + str(sorted(k for k in actual.keys() | expected.keys()
                                                       if actual.get(k) != expected.get(k))))
    print(len(edges), "modules,", sum(map(len, edges.values())), "edges,", len(cycles(edges)), "cycles")
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
