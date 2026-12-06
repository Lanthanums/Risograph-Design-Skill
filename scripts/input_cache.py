"""Verified full-run cache, stdlib only; checked before PPTX/Pillow imports."""

import hashlib, json, os, shutil, sys, tempfile, time
from pathlib import Path
from font_catalog import catalog_stamp

from artifact_io import PICTURE_SUFFIXES, resolve_input, sha, write_json as dump


REPORTS = {"summary.json", "run.json", "timings.json", "run-manifest.json"}


# Rendering, fonts, vector primitives, legacy element placement and source
# evidence parsing are common infrastructure. Composition code is route-local.
POSTER_FILES = {
    "auto_garnish",
    "build_poster",
    "content_plan",
    "evidence_forms",
    "chart_qa",
    "source_profile",
    "infographic",
}


def pipeline_code(root, artifact):
    files = {}
    for path in sorted(root.glob("*.py")):
        stem = path.stem
        is_deck = stem.startswith("deck_") or stem in ("build_deck", "compose")
        is_poster = stem.startswith("poster_") or stem in POSTER_FILES
        if (artifact == "deck" and is_poster) or (artifact == "poster" and is_deck):
            continue
        files[path.name] = sha(path)
    return files


def _asset_hashes(inputs, artifact):
    assets = {}

    def walk(value, base):
        if isinstance(value, dict):
            for entry in value.values():
                walk(entry, base)
        elif isinstance(value, list):
            for v in value:
                walk(v, base)
        elif (
            isinstance(value, str)
            and len(value) < 4096
            and Path(value).suffix.lower()
            in PICTURE_SUFFIXES + (".svg", ".ttf", ".otf", ".ttc", ".js", ".exe", ".com", ".json")
        ):
            try:
                p = resolve_input(value, base)
            except (RuntimeError, OSError, ValueError):
                return  # A copy field can also end in a filename suffix.
            if p.is_file():
                assets[str(p)] = sha(p)

    for path in inputs.values():
        if path:
            p = Path(path)
            try:
                document = json.loads(p.read_text(encoding="utf-8-sig"))
            except ValueError:
                continue
            base = p.resolve().parent
            walk(document, base)
            if artifact == "deck" and isinstance(document, dict):
                source = document.get("source", {}) if document.get("mode") == "editorial" else document
                meta = source.get("meta") if isinstance(source, dict) else None
                media = meta.get("media") if isinstance(meta, dict) else None
                if isinstance(media, str):
                    directory = resolve_input(media, base)
                    if directory.is_dir():
                        for child in directory.rglob("*"):
                            if child.is_file():
                                assets[str(child.resolve())] = sha(child)
    return assets


def _renderers(options):
    from render_cache import binary_stamps
    from run_manifest import renderer_version
    import render

    try:
        soffice = render.find_soffice()
        build = renderer_version(soffice)
    except (OSError, ValueError):
        # Drafts do not need a renderer. Actual conversion reports discovery errors.
        soffice, build = None, None
    renderer = binary_stamps((soffice, shutil.which("pdftoppm")))
    # Explicit and registered kit/node changes must invalidate complete-run hits,
    # even when the path and the input JSON remain unchanged.
    configured = {}
    if not options.get("system"):
        import argparse

        node, kit = render.find_kit(
            argparse.Namespace(
                kit=options.get("kit"),
                node=options.get("node"),
                autodiscover=options.get("autodiscover", False),
            )
        )
        for name in (node, kit):
            if name and Path(name).is_file():
                configured[str(Path(name).resolve())] = sha(name)
    return renderer, build, configured, str(render.profile_path())


def key(inputs, options):
    root = Path(__file__).resolve().parent
    artifact = options.get("artifact", "poster")
    code = pipeline_code(root, artifact)
    code["VERSION"] = (root.parent / "VERSION").read_text().strip()
    assets = _asset_hashes(inputs, artifact)
    renderer, build, configured, profile_path = _renderers(options)
    from importlib.metadata import version, PackageNotFoundError

    packages = {}
    for name in ("python-pptx", "Pillow", "numpy", "PyMuPDF"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    # Changes to environment settings invalidate hits without storing their values.
    environment = {
        k: hashlib.sha256(os.fsencode(v)).hexdigest()
        for k, v in os.environ.items()
        if k.startswith(("RISO", "FONT", "LIBREOFFICE"))
    }
    payload = dict(
        code=code,
        inputs={k: sha(v) for k, v in inputs.items() if v},
        assets=assets,
        options=options,
        packages=packages,
        environment=environment,
        renderer=renderer,
        renderer_build=build,
        profile_path=profile_path,
        configured_renderer=configured,
        fonts=catalog_stamp(),
        python=sys.version,
        platform=dict(
            sys_platform=sys.platform,
            os_name=os.name,
            architecture=os.environ.get("PROCESSOR_ARCHITECTURE", ""),
        ),
    )
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    from state_paths import state_path

    directory = state_path("input-cache") / artifact / digest
    return directory, payload


def restore(directory, out, *, expected_payload=None):
    start = time.perf_counter()
    directory = Path(directory)
    out = Path(out).resolve()
    try:
        record = json.loads((directory / "cache.json").read_text(encoding="utf-8"))
        if expected_payload is not None and record.get("payload") != expected_payload:
            return None
        files = record["files"]
        if not isinstance(files, dict) or not REPORTS <= files.keys():
            return None
        for name, h in files.items():
            path = (directory / name).resolve()
            if (
                Path(name).is_absolute()
                or ".." in Path(name).parts
                or directory.resolve() not in path.parents
                or out not in (out / name).resolve().parents
                or not path.is_file()
                or sha(path) != h
            ):
                return None
        for name, h in record.get("fonts", {}).items():
            if not Path(name).is_file() or sha(name) != h:
                return None
        previous = {}
        for name in files:
            if not name.startswith("visual/") or not name.endswith("review.json"):
                continue
            try:
                review = json.loads((out / name).read_text(encoding="utf-8"))
                if review.get("reviewer"):
                    previous[name] = review
            except (ValueError, OSError):
                pass
        cached_manifest = json.loads((directory / "run-manifest.json").read_text(encoding="utf-8"))
        artifacts = cached_manifest["artifact_hashes"]
        if set(files) != set(artifacts) | REPORTS or any(files[k] != h for k, h in artifacts.items()):
            return None
        if cached_manifest["status"] in ("FAILED", "CAPACITY_FAILED", "STARTED"):
            return None
        out.mkdir(parents=True, exist_ok=True)
        for name in files:
            target = (out / name).resolve()
            if out not in target.parents:
                return None
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_file() and sha(target) == files[name]:
                continue
            shutil.copy2(directory / name, target)
        changed = set()
        for name, review in previous.items():
            cached = json.loads((out / name).read_text(encoding="utf-8"))
            anchors = ("pptx_sha256", "render_sha256", "plan_sha256", "source_sha256")
            if all(review.get(k) == cached.get(k) for k in anchors):
                dump(out / name, review)
                changed.add(name)
        summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
        rendered = "preview/render.json" in files
        summary.update(
            cache="INPUT_HIT",
            render="INPUT_CACHE_HIT" if rendered else "NOT_REQUESTED",
            cached_stages=summary.get("stages"),
            stages=dict(cache_restore=round(time.perf_counter() - start, 4)),
            engine_seconds=round(time.perf_counter() - start, 4),
            verification="SHA-verified cached QA; validators not rerun",
        )
        dump(out / "summary.json", summary)
        status = json.loads((out / "run.json").read_bytes())
        status.update(cache="INPUT_HIT", render="INPUT_CACHE_HIT" if rendered else "NOT_REQUESTED")
        for field in ("draft", "wireframe"):
            if field + ".png" in files and isinstance(status.get(field), dict) and "path" in status[field]:
                status[field]["path"] = str(out / (field + ".png"))
        dump(out / "run.json", status)
        changed.update(("run.json", "summary.json"))
        manifest = cached_manifest
        manifest.update(
            cache=dict(status="INPUT_HIT", cache_key=directory.name, sha_verified=True),
            parameters={**manifest.get("parameters", {}), "out": str(out)},
        )
        if "compiled-spec.json" in files:
            manifest["parameters"]["spec"] = str(out / "compiled-spec.json")
        manifest["artifact_hashes"] = {
            n: sha(out / n) if n in changed else files[n] for n in manifest.get("artifact_hashes", {})
        }
        dump(out / "run-manifest.json", manifest)
        return status
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def store(directory, out, payload):
    try:
        _publish(directory, out, payload)
    except OSError as exc:
        # The manifest and published output remain valid on a read-only cache.
        import warnings

        warnings.warn(f"Input cache write skipped: {exc}")


def _publish(directory, out, payload):
    """Publish only the manifest's invocation-owned artifacts and required reports."""
    directory = Path(directory)
    out = Path(out).resolve()
    manifest = json.loads((out / "run-manifest.json").read_bytes())
    if manifest["status"] in ("FAILED", "CAPACITY_FAILED", "STARTED"):
        return
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".entry-", dir=directory.parent) as staging:
        stage = Path(staging)
        files = {}
        for name in sorted(REPORTS | manifest["artifact_hashes"].keys()):
            path = (out / name).resolve()
            if Path(name).is_absolute() or ".." in Path(name).parts or out not in path.parents:
                raise ValueError(f"Invalid run artifact {name}")
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            files[name] = sha(target)
            if files[name] != manifest["artifact_hashes"].get(name, files[name]):
                return  # a concurrent edit invalidated the snapshot
        fonts = {
            row["path"]: row["sha256"]
            for row in manifest.get("fonts", [])
            if row.get("path") and row.get("sha256")
        }
        dump(stage / "cache.json", dict(files=files, fonts=fonts, payload=payload))
        directory.mkdir(exist_ok=True)
        # Publish the index last. Readers verify every listed file before copying.
        for name in [*files, "cache.json"]:
            target = directory / name
            if directory.resolve() not in target.resolve().parents:
                raise ValueError(f"Invalid cache destination {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(stage / name, target)
