"""Offline architecture report and release manifest check. Run from any directory."""
import argparse
import ast
import builtins
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import symtable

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


def undefined_globals(path):
    """Check deferred bodies too, including image and legacy paths skipped by drafts."""
    root = symtable.symtable(path.read_text(encoding="utf-8"), str(path), "exec")
    defined = {s.get_name() for s in root.get_symbols()
               if s.is_assigned() or s.is_imported() or s.is_namespace()}
    known = defined | set(dir(builtins)) | {"__file__", "__name__", "__package__", "__annotations__"}
    pending = [root]
    while pending:
        scope = pending.pop()
        pending.extend(scope.get_children())
        for symbol in scope.get_symbols():
            if symbol.is_referenced() and symbol.is_global() and symbol.get_name() not in known:
                yield f"{path.name} {scope.get_name()} uses undefined {symbol.get_name()}"


def parse_scripts():
    return {p.stem: ast.parse(p.read_bytes(), filename=str(p)) for p in sorted(SCRIPTS.glob("*.py"))}


def graph(trees=None):
    if trees is None:
        trees = parse_scripts()
    return {name: set(imports(tree)) & trees.keys() for name, tree in trees.items()}


def duplicate_bodies(trees):
    """Catch copied implementations across modules, ignoring docstrings and formatting."""
    groups = {}
    for name, tree in trees.items():
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = node.body[1:] if ast.get_docstring(node) is not None else node.body
            block = ast.Module(body=body, type_ignores=[])
            if sum(isinstance(child, ast.stmt) for child in ast.walk(block)) < 3:
                continue
            groups.setdefault(ast.dump(block), []).append((name, node.name, node.lineno))
    for locations in groups.values():
        if len({module for module, _, _ in locations}) > 1:
            yield "duplicate body " + ", ".join(f"{m}.{f} line {line}" for m, f, line in locations)


# Keep process boundaries separate from imports. Variant children receive no --variants.
PROCESSES = {
    "bench": ("deck_run", "poster_run"),
    "build_poster": ("render",),
    "doctor": ("Python probe",),
    "poster_run": ("poster_run single variant",),
    "render": ("LibreOffice", "Node kit", "pdftoppm"),
    "run_stages": ("render for posters",),
}


def process_owners(trees):
    return {name for name, tree in trees.items() if "subprocess" in imports(tree)}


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


# Shared validators dispatch by artifact. The old plan CLI can compile deck input.
DISPATCH = {
    "layout_check": {"poster_review", "poster_layouts", "compose"},
    "qa": {"chart_qa", "poster_review", "deck_chart_qa", "deck_qa"},
    "content_plan": {"deck_content_plan"},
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
    trees = parse_scripts()
    edges = graph(trees)
    owner = owners()
    errors = list(duplicate_bodies(trees))
    changed = process_owners(trees) ^ PROCESSES.keys()
    if changed:
        errors.append(f"review subprocess map for {sorted(changed)}")
    for name, deps in edges.items():
        errors.extend(undefined_globals(SCRIPTS / (name + ".py")))
        if args.graph:
            print(f"{owner[name]:6} {name} -> {' '.join(sorted(deps))}")
        for dep in sorted(deps):
            if owner[dep] not in ("shared", owner[name]) and dep not in DISPATCH.get(name, ()):
                errors.append(f"cross-route dependency {name} -> {dep}")
    if args.graph:
        for source, targets in PROCESSES.items():
            print(f"process {source} -> {', '.join(targets)}")
    components = cycles(edges)
    if components:
        errors.append(f"import cycles {sorted(components)}")
    path = ROOT / "MANIFEST.json"
    expected = manifest()
    for name in edges:
        if f"scripts/{name}.py" not in expected:
            errors.append(f"untracked runtime module {name}")
    if args.write_manifest and not errors:
        path.write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8", newline="\n")
    actual = json.loads(path.read_bytes())
    if actual != expected:
        errors.append("manifest differs " + str(sorted(k for k in actual.keys() | expected.keys()
                                                       if actual.get(k) != expected.get(k))))
    print(len(edges), "modules,", sum(map(len, edges.values())), "edges,", len(components), "cycles")
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
