"""One command: source plan -> editable deck -> geometry -> render -> QA -> manifest."""

import argparse
import json
import shutil
import time
from pathlib import Path

from artifact_io import sha
from run_stages import Stages
from runtime import prepare


def render_options(args):
    if getattr(args, "kit", None):
        options = ["--kit", args.kit]
    elif getattr(args, "autodiscover", False):
        options = ["--autodiscover"]
    else:
        options = ["--system"]
    if getattr(args, "node", None):
        options += ["--node", args.node]
    return options + ["--dpi", str(args.dpi)]


def draft_slide(slide, width):
    """Draw each text shape once. Shape proxies change on every iteration."""
    from PIL import Image, ImageDraw
    import textmetrics as tm

    image = Image.new("RGB", (960, 540), "#faf7ef")
    draw = ImageDraw.Draw(image)
    scale = 960 / width
    for shape in slide.shapes:
        if not shape.has_text_frame or not shape.text.strip():
            continue
        run = next((r for p in shape.text_frame.paragraphs for r in p.runs), None)
        font = (
            tm.font(
                run.font.name or "Arial",
                round((run.font.size.pt if run.font.size else 18) * scale),
                bool(run.font.bold),
            )
            if run
            else None
        )
        draw.multiline_text(
            (shape.left.pt * scale, shape.top.pt * scale), shape.text, font=font, fill="#172e49"
        )
    return image


def _review(execution, deck, spec):
    out = execution.out
    write = execution.write
    deck_hash = sha(deck)
    source_hash = sha(out / "source.json")
    from deck_preview import review_images, review_sheets, RUBRIC, variants_contact

    pngs = execution.rendered()
    visual = out / "visual"
    visual.mkdir(exist_ok=True)
    for png in pngs:
        row = review_images(png, visual / png.stem)
        row.update(
            reviewer="",
            viewed=dict(full=False, thumbnail=False, blur=False),
            scores=dict.fromkeys(RUBRIC),
            weaknesses=[],
            pptx_sha256=deck_hash,
            source_sha256=source_hash,
            plan_sha256=spec.get("content_plan", {}).get("plan_sha256"),
        )
        write(visual / png.stem / "review.json", row)
        execution.reviewed(visual / png.stem)
    variants_contact(pngs, visual / "contact.png")
    sheets = [p.relative_to(out).as_posix() for p in review_sheets(pngs, visual)]
    execution.record("visual/contact.png", *sheets)
    return sheets


def _reports(execution, args, spec, status, start):
    out, write = execution.out, execution.write
    timings, stages = execution.timings, execution.results
    from run_manifest import engine_version, presentation_fonts

    # Style sidecar is a regular artifact; source plans remain explicit.
    style = (
        json.loads((out / "deck.style.json").read_text(encoding="utf-8"))
        if "deck.style.json" in execution.outputs
        else {}
    )
    plans = [r["plan"] for r in style.get("evidence_pages", [])]
    font_rows = presentation_fonts(out / "deck.pptx") if stages.get("build", {}).get("exit_code") == 0 else []
    timings["total"] = round(time.perf_counter() - start, 4)
    status["next"] = (
        "Look at the review sheets, then open a full page in preview/ only to confirm a defect."
        if status.get("review")
        else "Fix the reported error and run again."
        if status["status"] == "FAILED"
        else "Render with --auto for review images."
    )
    if style:
        from deck_preview import page_map

        status["map"] = page_map(style, [p.get("archetype") for p in spec.get("pages", [])])
    write(out / "run.json", status)
    write(out / "timings.json", timings)
    source = spec if isinstance(spec, dict) else {}
    pages = source.get("pages")
    pages = pages if isinstance(pages, list) else []
    evidence = source.get("evidence")
    write(
        out / "summary.json",
        dict(
            status=status["status"],
            render=status["render"],
            engine_seconds=timings["total"],
            stages=timings,
            evidence_level=evidence.get("level") if isinstance(evidence, dict) else None,
            pages=len(pages),
            page_types=[p.get("archetype") if isinstance(p, dict) else None for p in pages],
            metrics=[p.get("infographic_metrics") for p in plans],
            error=status.get("error"),
            visual_review=status["visual_review"],
        ),
    )
    write(
        out / "run-manifest.json",
        dict(
            engine_version=engine_version(),
            status=status["status"],
            artifact_hashes=execution.hashes(),
            stages=stages,
            fonts=font_rows,
            parameters=dict(out=str(out), draft=args.draft, mode=args.mode),
            exit_code=int(status["status"] == "FAILED"),
        ),
    )


def run(args):
    start = time.perf_counter()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    status = dict(status="STARTED", render="NOT_REQUESTED", visual_review="AWAITING_INSPECTION")
    spec = {}
    execution = Stages(out, artifact="deck")
    timed, command, write = execution.timed, execution.command, execution.write
    try:
        from deck_content_plan import compile_plan, gate, text

        plan_path, content_plan = args.plan, args.content_plan
        require_storyboard = getattr(args, "require_storyboard", False)
        if getattr(args, "outline", None):
            from deck_outline import advice, expand
            from deck_content_plan import save

            authored = json.loads(Path(args.outline).read_text(encoding="utf-8-sig"))
            expanded = timed("outline", lambda: expand(authored))
            status["advice"] = advice(authored)[:5]
            plan_path = str(out / "content-plan.json")
            save(expanded, plan_path)
            execution.record("content-plan.md")
            require_storyboard = True
        if plan_path:
            plan = json.loads(Path(plan_path).read_text(encoding="utf-8-sig"))
            if plan.get("target") != "deck":
                raise ValueError("deck_run requires target=deck")
            spec, report = timed("compile", lambda: compile_plan(plan, require_storyboard=require_storyboard))
            content_plan = plan_path
            status["content_plan"] = (
                dict(skipped=True, reason="explicit --skip-plan compatibility escape")
                if args.skip_plan
                else report
            )
        else:
            spec = json.loads(Path(args.spec).read_text(encoding="utf-8-sig"))
            status["content_plan"] = timed(
                "content-plan",
                lambda: gate(
                    spec, content_plan, args.skip_plan, args.spec, require_storyboard=require_storyboard
                ),
            )
        write(out / "source.json", spec)
        if content_plan and Path(content_plan).resolve() != out / "content-plan.json":
            shutil.copy2(content_plan, out / "content-plan.json")
        if content_plan:
            execution.record("content-plan.json")
        if status["content_plan"].get("storyboard"):
            from deck_storyboard import markdown

            if not plan_path:
                plan = json.loads(Path(content_plan).read_text(encoding="utf-8-sig"))
            (out / "storyboard.md").write_text(markdown(plan, text), encoding="utf-8")
            execution.record("storyboard.md")
        from build_deck import build

        base = Path(args.spec or getattr(args, "outline", None) or plan_path).resolve().parent
        deck = out / "deck.pptx"
        media = set()
        timed("build", lambda: build(spec, deck, base, media_files=media))
        execution.record(deck, "deck.style.json", *media)
        command("qa", ["--deck", deck, "--json", out / "qa.json"])
        command("layout_check", ["--deck", deck, "--json", out / "layout.json"])
        if args.draft:
            from pptx import Presentation

            folder = out / "draft"
            folder.mkdir(exist_ok=True)
            prs = Presentation(deck)
            for i, slide in enumerate(prs.slides, 1):
                image = draft_slide(slide, prs.slide_width.pt)
                image.save(folder / f"page-{i:04d}.png")
                execution.record(folder / f"page-{i:04d}.png")
            status["status"] = "DRAFT_GEOMETRY_PASS"
        elif args.auto or args.render:
            opts = render_options(args)
            from render_cache import render_cached

            render_status = timed(
                "render-cache",
                lambda: render_cached(
                    deck,
                    out / "preview",
                    ["--keep-pdf", *opts],
                    lambda: command(
                        "render", ["--deck", deck, "--out", out / "preview", "--keep-pdf", *opts]
                    ),
                    args.mode,
                ),
            )
            command(
                "qa-rendered",
                [
                    "--deck",
                    deck,
                    "--render",
                    out / "preview",
                    "--require-render",
                    "--json",
                    out / "qa-rendered.json",
                ],
            )
            status.update(status="RENDERED_QA_PASS", render=render_status)
            status["review"] = _review(execution, deck, spec)
        else:
            status["status"] = "GEOMETRY_PASS"
    except Exception as exc:
        status.update(status="FAILED", error=str(exc))
    finally:
        _reports(execution, args, spec, status, start)
    return status


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ("spec", "plan", "outline", "content-plan", "out", "kit", "node"):
        ap.add_argument("--" + k)
    for k in ("auto", "render", "draft", "system", "autodiscover", "skip-plan", "require-storyboard"):
        ap.add_argument("--" + k, action="store_true")
    ap.add_argument("--mode", choices=["fast", "audit"], default="fast")
    ap.add_argument("--dpi", type=int, default=110)
    a = ap.parse_args()
    if not a.out or not (a.plan or a.spec or a.outline):
        ap.error("--out and one of --outline/--plan/--spec required")
    if sum(bool(v) for v in (a.plan, a.spec, a.outline)) > 1:
        ap.error("choose one of --outline, --plan or --spec")
    if a.skip_plan and a.require_storyboard:
        ap.error("--skip-plan cannot be combined with --require-storyboard")
    if a.system and (a.kit or a.autodiscover):
        ap.error("--system is exclusive with --kit/--autodiscover")
    a.system = not (a.kit or a.autodiscover)
    from input_cache import key, restore, store

    options = {k: v for k, v in vars(a).items() if k not in ("spec", "plan", "content_plan", "out", "mode")}
    options["artifact"] = "deck"
    started = time.perf_counter()
    try:
        cache, payload = key(dict(spec=a.spec, plan=a.outline or a.plan or a.content_plan), options)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        from run_manifest import input_failure

        input_failure(a.out, "input", exc, started, dict(mode=a.mode, draft=a.draft))
        print(f"status: FAILED\nerror: {exc}")
        return 1
    status = restore(cache, a.out, expected_payload=payload) if a.mode != "audit" else None
    if status is None:
        status = run(a)
        if status["status"] != "FAILED":
            store(cache, a.out, payload)
    for k in ("status", "render", "cache", "error"):
        if k in status:
            print(k + ": " + str(status[k]))
    for line in status.get("map", ()):
        print(line)
    for line in status.get("advice", ()):
        print("advice: " + line)
    if status.get("review"):
        print("review: " + " ".join(status["review"]))
    print("next: " + status["next"])
    print("evidence: " + str(Path(a.out).resolve()))
    return int(status["status"] == "FAILED")


if __name__ == "__main__":
    prepare()
    raise SystemExit(main())
