"""One bounded poster workflow. Detailed evidence in files; <=40 summary lines."""

import argparse
from copy import deepcopy
import json
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from importlib.metadata import version

from artifact_io import sha, write_json as write
from run_stages import Stages
from runtime import prepare


def _review(execution, deck, p, mode):
    from poster_preview import contact
    from poster_contract import weakness_example

    out, write = execution.out, execution.write
    preview = out / "preview"
    from evidence_presence import measure
    from artifact_io import background_file

    presence = measure(preview / "page-0001.png", p, background_file(out / "poster-media", 1))
    write(out / "evidence-presence.json", presence)
    if p.get("infographic_metrics"):
        p["infographic_metrics"]["evidence_presence"]["raster_ink"] = presence
    from poster_review import review_images, RUBRIC

    visual = out / "visual"
    provenance = review_images(preview / "page-0001.png", visual)
    contact(preview / "page-0001.png", visual / "contact.png", p["dialect"])
    template = dict(
        provenance,
        dialect=p["dialect"],
        mode=mode,
        reviewer="",
        viewed=dict(full=False, thumbnail=False, blur=False),
        scores=dict.fromkeys(RUBRIC, None),
        weaknesses=[weakness_example()],
        metrics=dict(
            voids=p["voids"],
            reading_order="checked",
            body_floor=min(o["fit"]["size"] for o in p["objects"] if o["kind"] == "text"),
            graphic_design=p["graphic_design"],
        ),
    )
    template.update(plan_sha256=sha(out / "poster.plan.json"), pptx_sha256=sha(deck))
    target = visual / "review.json"
    previous = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    if any(previous.get(k) != template[k] for k in ("render_sha256", "plan_sha256", "pptx_sha256")):
        write(target, template)
    execution.reviewed(visual)
    execution.record("visual/contact.png")


def _reports(execution, p, status, start, parameters, environment, renderer_info):
    out, write = execution.out, execution.write
    timings, stages = execution.timings, execution.results
    from run_manifest import engine_version, fonts

    font_rows = fonts(p) if p else []
    timings["total"] = round(time.perf_counter() - start, 4)
    write(
        out / "run-manifest.json",
        dict(
            schema_version="1.1",
            artifact_hashes=execution.hashes(),
            engine_version=engine_version(),
            content_plan=status.get("content_plan"),
            parameters=parameters,
            effective_controls=p.get("effective_controls", {}),
            stages={k: dict(v, seconds=timings[k]) for k, v in stages.items()},
            engine_seconds=timings["total"],
            exit_code=1 if status["status"] in ("FAILED", "CAPACITY_FAILED") else 0,
            fallback_reasons=p.get("autofit", {}).get("changes", []),
            fonts=font_rows,
            renderer=renderer_info,
            environment=environment,
            status=status["status"],
        ),
    )
    write(out / "timings.json", dict(environment=environment, seconds=timings))
    write(out / "run.json", status)
    write(
        out / "summary.json",
        dict(
            status=status["status"],
            engine_seconds=timings["total"],
            stages=timings,
            render=status["render"],
            content_plan=status.get("content_plan"),
            metrics=p.get("infographic_metrics", p.get("coordination")),
            warnings=p.get("contract_warnings", []),
            visual_review=status["visual_review"],
            tool_calls=dict(
                simulated_minimal=3,
                independent_agent=False,
                record_real_calls="Count command, image inspection, edit and validation calls separately",
            ),
            error=status.get("error"),
        ),
    )


def run(
    spec,
    out,
    render=False,
    mode="fast",
    autofit=True,
    verbose=False,
    plan_only=False,
    content_plan=None,
    skip_plan=False,
    element_density=None,
    render_options=None,
    draft_only=False,
    *,
    compiled=False,
):
    from build_poster import normalize
    from poster_flow import make_plan, preflight, CapacityError
    from poster_preview import wireframe

    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    p = {}
    s = {}
    renderer_info = {"status": "NOT_INVOKED"}
    status = {"status": "STARTED", "render": "NOT_REQUESTED", "visual_review": "AWAITING_INSPECTION"}
    execution = Stages(out, artifact="poster", verbose=verbose)
    timed, command, write = execution.timed, execution.command, execution.write
    if compiled:
        execution.record("compiled-spec.json")
    environment = dict(
        python=sys.version.split()[0],
        platform=platform.platform(),
        packages={k: version(k) for k in ("python-pptx", "Pillow", "numpy")},
        sample_count=1,
        mode=mode,
        cold_warm="process cold; OS/font/LibreOffice cache state not controlled",
    )
    try:
        path = Path(spec).resolve()
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
        from content_plan import gate

        status["content_plan"] = timed("content-plan", lambda: gate(raw, content_plan, skip_plan, path))
        if content_plan and Path(content_plan).resolve() != out / "content-plan.json":
            shutil.copyfile(content_plan, out / "content-plan.json")
        if content_plan:
            execution.record("content-plan.json")
        s = timed("validate", lambda: normalize(raw, path.parent))
        s.setdefault("art_direction", {})
        s["art_direction"]["autofit"] = autofit
        if element_density:
            s["art_direction"].update(element_density=element_density, ornament="classic")
        write(out / "source.json", s)
        p = timed("plan", lambda: make_plan(s))
        write(out / "poster.plan.json", p)
        write(out / "preflight.json", preflight(s, plan=p))
        if not render:
            status["wireframe"] = timed("wireframe", lambda: wireframe(p, out / "wireframe.png"))
            from poster_preview import draft

            status["draft"] = timed("draft", lambda: draft(p, out / "draft.png"))
            execution.record("wireframe.png", "draft.png")
        write(
            out / "plan-summary.json", {k: v for k, v in p.items() if k not in ("objects", "content_roles")}
        )
        if plan_only or draft_only:
            blocking = [e for e in p["coordination"]["fails"] if not e.startswith("Accent area below")]
            if blocking:
                raise ValueError("; ".join(blocking))
            p.setdefault("contract_warnings", []).extend(
                e for e in p["coordination"]["fails"] if e.startswith("Accent area below")
            )
            status.update(
                status="PLANNED",
                body_size=p["scale_ladder"]["body"],
                hero_share=p["hero"]["share"],
                dialect=p["dialect"],
                archetype=p["archetype"],
                recipe=p["graphic_design"]["recipe"],
                meaning=p["graphic_design"]["meaning"],
                warnings=p.get("contract_warnings", []),
                next="Inspect wireframe.png and plan-summary.json. Saved-PPTX geometry and pixels remain UNVERIFIED; omit --plan-only and add --render for final build.",
            )
            return status
        from poster_direction import build as build_prepared

        deck = out / "poster.pptx"
        timed("build", lambda: build_prepared(s, deck, plan=p))
        write(
            out / "plan-summary.json", {k: v for k, v in p.items() if k not in ("objects", "content_roles")}
        )
        execution.record(deck, "poster.style.json", "poster-media/manifest.json")
        page = json.loads((out / "poster-media/manifest.json").read_bytes())["pages"][0]
        execution.record(out / "poster-media" / page["file"])
        if "paper_plate" in page:
            execution.record(out / "poster-media" / page["paper_plate"]["file"])
        command("qa", ["--deck", deck, "--json", out / "qa.json"])
        # qa runs layout_check's exact modern poster checker on the saved PPTX.
        # Export that same per-run result, never a stale plan-only approval.
        checked = json.loads((out / "qa.json").read_text(encoding="utf-8"))["poster_layout"]
        timed(
            "layout_check",
            lambda: write(
                out / "layout.json",
                dict(
                    deck=deck.name,
                    artifact="poster",
                    pages=checked,
                    **{"pass": bool(checked) and all(q["pass"] for q in checked)},
                    provenance="same saved-PPTX checker result from qa; no duplicate traversal",
                ),
            ),
        )
        status.update(
            body_size=p["scale_ladder"]["body"],
            hero_share=p["hero"]["share"],
            archetype=p["archetype"],
            meaning=p["graphic_design"]["meaning"],
            warnings=p.get("contract_warnings", []),
            status="GEOMETRY_PASS",
            dialect=p["dialect"],
            recipe=p["graphic_design"]["recipe"],
            fields=p["preflight"]["fields"],
            words=p["content_words"],
            autofit=p["autofit"]["changes"],
            voids=p["voids"],
        )
        if p.get("collage"):
            # One line says how the sheet was set, so the plan need not be opened.
            from poster_collage import summary

            status.update(sheet=summary(p))
            # Report only what the author can act on: a module that moved, a full sheet.
            moves = [c for c in p["autofit"]["changes"] if not c.startswith("Body ")]
            floor = max(18, (p.get("constraints") or {}).get("body_min", 18))
            if p["scale_ladder"]["body"] <= floor:
                moves.append(f"body is at the {floor:g}pt floor; cut or merge a module for larger type")
            if moves:
                status["adjusted"] = "; ".join(moves)
        if render:
            # PPTX hash includes source, geometry, font names, all native objects
            # and paper. Renderer environment/code participates in the cache key.
            import render as renderer

            soffice = renderer.find_soffice()
            stamp = (
                str(Path(soffice).stat().st_mtime_ns) if soffice and Path(soffice).is_file() else "unknown"
            )
            renderer_info = dict(path=soffice, stamp=stamp, status="DISCOVERED", version="UNVERIFIED")
            from run_manifest import renderer_version

            renderer_info["version"] = timed("renderer-version", lambda: renderer_version(soffice))
            from render_cache import render_cached

            preview = out / "preview"
            options = render_options or ["--system"]
            status["render"] = timed(
                "render-cache",
                lambda: render_cached(
                    deck,
                    preview,
                    options,
                    lambda: command("render", ["--deck", deck, "--out", preview, *options]),
                    mode,
                ),
            )
            execution.rendered()
            environment["render_cache"] = "warm hit" if status["render"] == "CACHE_HIT" else "cold miss"
            renderer_info["status"] = status["render"]
            command(
                "qa-rendered",
                ["--deck", deck, "--render", preview, "--require-render", "--json", out / "qa-rendered.json"],
            )
            _review(execution, deck, p, mode)
            status["status"] = "RENDERED_QA_PASS"
        status["next"] = (
            (
                "Look at the review image once: full sheet, 10% thumbnail and blur. Fill visual/review.json only when a review record is asked for."
                if p.get("collage")
                else "Inspect visual/contact.png and fill 9 scores plus 0–5 located weaknesses in visual/review.json; validate with poster_review --review."
            )
            if render
            else "Inspect wireframe.png; run the same command with --render for final visual review."
        )
    except CapacityError as e:
        calibrated = preflight(s, diagnostic=e.report)
        write(out / "capacity-error.json", e.report)
        write(out / "preflight.json", calibrated)
        status.update(
            status="CAPACITY_FAILED",
            error=calibrated["estimated_capacity"] + "; " + str(e),
            next="Read capacity-error.json for columns, tallest modules and repairs; source is unchanged.",
        )
    except Exception as e:
        status.update(
            status="FAILED",
            error=str(e),
            next="Change the outline or spec as the error says, then run again.",
        )
    finally:
        parameters = dict(
            spec=str(spec),
            out=str(out),
            render=render,
            mode=mode,
            autofit=autofit,
            plan_only=plan_only,
            skip_plan=skip_plan,
        )
        _reports(execution, p, status, start, parameters, environment, renderer_info)
    return status


def _render_options(args):
    flags = []
    if args.system:
        flags.append("--system")
    if args.autodiscover:
        flags.append("--autodiscover")
    if args.kit:
        flags.extend(["--kit", args.kit])
    if args.node:
        flags.extend(["--node", args.node])
    return flags or ["--system"]


def _compile_plan(path, out, parser=None):
    """Bind every plan entry point to the same validated poster spec."""
    from content_plan import to_spec

    plan = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(plan, dict):
        raise ValueError("poster plan must be a JSON object")
    if plan.get("target", "poster") != "poster":
        reason = "Use deck_run.py for target=deck"
        if parser is not None:
            parser.error(reason)
        raise ValueError(reason)
    target = Path(out).resolve()
    target.mkdir(parents=True, exist_ok=True)
    spec = target / "compiled-spec.json"
    write(spec, to_spec(plan))
    return str(spec)


def cached_run(args):
    from input_cache import key, restore, store

    spec, content_plan = args.spec, args.content_plan
    inputs = dict(spec=spec, plan=args.plan or content_plan)
    options = {
        k: v
        for k, v in vars(args).items()
        if k not in ("out", "mode", "verbose", "spec", "plan", "content_plan", "outline")
    }
    started = time.perf_counter()
    try:
        cache, payload = key(inputs, options)
        if args.mode != "audit":
            result = restore(cache, args.out, expected_payload=payload)
            if result:
                return result
        if args.plan:
            spec = _compile_plan(args.plan, args.out)
            content_plan = args.plan
    except (ValueError, TypeError, KeyError, OSError, AttributeError, IndexError) as exc:
        from run_manifest import input_failure

        return input_failure(
            args.out,
            "input",
            exc,
            started,
            dict(plan=args.plan, spec=args.spec, mode=args.mode, render=args.render),
        )
    result = run(
        spec,
        args.out,
        render=args.render,
        mode=args.mode,
        autofit=args.autofit,
        verbose=args.verbose,
        plan_only=args.plan_only,
        content_plan=content_plan,
        skip_plan=args.skip_plan,
        element_density=args.element_density,
        render_options=_render_options(args),
        compiled=bool(args.plan),
    )
    if result["status"] not in ("FAILED", "CAPACITY_FAILED"):
        store(cache, args.out, payload)
    return result


def _render_batch(out, rows, options):
    from render import batch_render
    from render_cache import identity, remember

    folders = [out / f"columns-{row['columns']}" for row in rows]
    batch_render([dict(deck=str(folder / "poster.pptx"), out=str(folder / "preview")) for folder in folders])
    for folder in folders:
        deck = folder / "poster.pptx"
        signature = identity(deck, options)
        metadata = json.loads((folder / "preview/render.json").read_bytes())
        if signature["route"] and signature["route"][0] == metadata["route"]:
            remember(deck, folder / "preview", options, signature=signature)


def variants(args):
    """Separate subprocesses isolate CLI state and LibreOffice profiles."""
    from concurrent.futures import ThreadPoolExecutor
    from poster_preview import variants_contact

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    original = json.loads(Path(args.spec).read_text(encoding="utf-8-sig"))
    if not isinstance(original, dict):
        raise ValueError("poster spec must be a JSON object")

    def execute(columns):
        candidate = deepcopy(original)
        candidate.setdefault("art_direction", {}).update(columns=columns, archetype="auto")
        folder = out / f"columns-{columns}"
        folder.mkdir(exist_ok=True)
        source = folder / "spec.json"
        write(source, candidate)
        command = [sys.executable, str(Path(__file__).resolve()), "--spec", str(source), "--out", str(folder)]
        if args.content_plan:
            command += ["--content-plan", str(Path(args.content_plan).resolve())]
        if args.skip_plan:
            command += ["--skip-plan"]
        if args.plan_only:
            command += ["--plan-only"]
        if args.mode == "audit":
            command.extend(["--mode", args.mode])
        if not args.autofit:
            command.append("--no-autofit")
        for flag in ("system", "autodiscover"):
            if getattr(args, flag):
                command += ["--" + flag]
        for flag in ("kit", "node", "element_density"):
            if getattr(args, flag):
                command += ["--" + flag.replace("_", "-"), str(getattr(args, flag))]
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=360)
        (folder / "variant.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        png = folder / "draft.png"
        return dict(
            columns=columns,
            exit_code=result.returncode,
            preview=str(png) if not result.returncode and png.is_file() else None,
            command=command,
        )

    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(execute, (1, 2, 3)))
    if args.render and not args.plan_only:
        valid = [r for r in rows if r["exit_code"] == 0]
        opts = _render_options(args)
        # Only a fast system run can reuse the output of a shared conversion.
        # Explicit kit and audit runs perform their own conversion and validation.
        if valid and args.mode != "audit" and "--system" in opts:
            try:
                _render_batch(out, valid, opts)
            except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                # Batch conversion is an optimization. Single sheets can also
                # use the verified direct PNG renderer without a PDF backend.
                print(f"Batch unavailable, rendering individual variants: {exc}", file=sys.stderr)
        for row in valid:
            folder = out / f"columns-{row['columns']}"
            command = row["command"] + ["--render"]
            result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=360)
            (folder / "variant-render.log").write_text(result.stdout + result.stderr, encoding="utf-8")
            png = folder / "preview/page-0001.png"
            row.update(
                exit_code=result.returncode,
                command=command,
                preview=str(png) if not result.returncode and png.is_file() else None,
            )
    good = [r for r in rows if r["preview"]]
    if good:
        variants_contact(
            [r["preview"] for r in good],
            out / "variants-contact.png",
            [f"columns={r['columns']} exit={r['exit_code']}" for r in good],
        )
    write(out / "variants.json", rows)
    print(json.dumps(rows, indent=2))
    return int(any(r["exit_code"] for r in rows))


def _auxiliary(args, parser):
    """Report a failed planning request without leaving an earlier success in its report."""
    out = Path(args.out) if args.out else Path(args.plan or args.spec).resolve().parent
    try:
        if args.plan:
            args.spec = _compile_plan(args.plan, out, parser)
            args.content_plan = args.plan
        if not args.preflight:
            return variants(args)
        from build_poster import normalize
        from poster_flow import preflight
        from run_manifest import engine_version

        engine_version()
        source = Path(args.spec).resolve()
        spec = normalize(json.loads(source.read_text(encoding="utf-8-sig")), source.parent)
        report = preflight(spec)
        out.mkdir(parents=True, exist_ok=True)
        write(out / "preflight.json", report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        RuntimeError,
        subprocess.TimeoutExpired,
    ) as exc:
        if args.out:
            _failed_planning_output(args, exc)
        print(str(exc))
        return 1


def _failed_planning_output(args, error):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.preflight:
        write(out / "preflight.json", {"status": "FAILED", "error": str(error)})
    elif args.variants:
        write(out / "variants.json", [])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec")
    ap.add_argument("--out")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--mode", choices=["fast", "audit"], default="fast")
    ap.add_argument("--autofit", action=argparse.BooleanOptionalAction, default=True)
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--describe-spec", action="store_true")
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--variants", action="store_true")
    ap.add_argument("--system", action="store_true")
    ap.add_argument("--autodiscover", action="store_true")
    ap.add_argument("--kit")
    ap.add_argument("--node")
    ap.add_argument("--element-density", choices=["sparse", "normal", "rich"])
    ap.add_argument("--plan")
    ap.add_argument("--outline")
    ap.add_argument("--content-plan")
    ap.add_argument("--skip-plan", action="store_true")
    a = ap.parse_args()
    notes = []
    if a.auto and not a.draft:
        a.render = True
    if a.draft:
        a.plan_only = True
    if a.system and (a.kit or a.autodiscover):
        ap.error("--system is exclusive with --kit/--autodiscover")
    if a.plan_only and a.render:
        ap.error("--plan-only and --render are mutually exclusive")
    if a.describe_spec:
        from poster_flow import describe_spec

        print(json.dumps(describe_spec(), indent=2))
        return 0
    if a.outline:
        # The short format: expand it to a full plan beside the output.
        if a.spec or a.plan:
            ap.error("choose --outline, --plan or --spec")
        if not a.out:
            ap.error("--out directory required")
        from poster_outline import compile_outline

        target = Path(a.out).resolve()
        target.mkdir(parents=True, exist_ok=True)
        started = time.perf_counter()
        ok, notes = compile_outline(a.outline, target / "content-plan.json")
        if not ok:
            from run_manifest import input_failure

            error = "\n".join(line.removeprefix("error: ") for line in notes if line.startswith("error: "))
            if a.preflight or a.variants:
                _failed_planning_output(a, error)
            input_failure(
                target,
                "outline",
                error,
                started,
                dict(outline=str(Path(a.outline).resolve()), mode=a.mode, render=a.render),
            )
            print("status: FAILED\n" + "\n".join(n for n in notes if not n.startswith("outline:")))
            return 1
        a.plan = str(target / "content-plan.json")
    if not a.spec and not a.plan:
        ap.error("--outline, --plan or --spec required")
    if a.spec and a.plan:
        ap.error("choose --spec or --plan")
    if not a.out and not a.preflight:
        ap.error("--out directory required")
    if a.preflight or a.variants:
        return _auxiliary(a, ap)
    result = cached_run(a)
    # A print collage reports in a few lines; the files hold the detail.
    saved = Path(a.out) / "run.json"
    if "sheet" not in result and saved.is_file():
        # A cache restore returns only its status: read the report it restored.
        previous = json.loads(saved.read_text(encoding="utf-8"))
        result.update(
            {k: previous[k] for k in ("sheet", "adjusted", "next") if k in previous and k not in result}
        )
    lean = "sheet" in result or bool(a.outline)
    keys = (
        ("status", "cache", "sheet", "adjusted", "error")
        if lean and not a.verbose
        else (
            "status",
            "cache",
            "body_size",
            "hero_share",
            "dialect",
            "archetype",
            "recipe",
            "meaning",
            "sheet",
            "adjusted",
            "warnings",
            "fields",
            "words",
            "render",
            "visual_review",
            "error",
        )
    )
    for k in keys:
        if k in result:
            print(k + ": " + str(result[k]))
    if lean and not a.verbose and result.get("warnings"):
        print("warnings: " + "; ".join(map(str, result["warnings"])))
    for line in notes:
        print(line)
    if (Path(a.out) / "visual/contact.png").is_file() and result["status"] == "RENDERED_QA_PASS":
        print("review: " + str(Path(a.out).resolve() / "visual/contact.png"))
    if "next" in result:
        print("next: " + str(result["next"]))
    if not lean or a.verbose:
        print("evidence: " + str(Path(a.out).resolve()))
    return 1 if result["status"] in ("FAILED", "CAPACITY_FAILED") else 0


if __name__ == "__main__":
    prepare()
    raise SystemExit(main())
