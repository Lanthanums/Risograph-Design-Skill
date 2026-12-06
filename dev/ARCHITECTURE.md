# Maintaining Riso Slides

Start from the checkout containing VERSION and SKILL.md. The published v5.0 baseline is
310ab896785b543954e81b118d6bd022af908422. The two previous commits introduced deck collage
and rebuilt both authoring workflows. The gallery commit preserved their runtime.

## Ownership and dependency map

Run `python dev/check.py --graph` for all 102 runtime modules. The graph includes
local imports, literal lazy imports and named runner stages. The process section
lists the six subprocess owners separately. The bounded poster variant child
does not receive the parent variant flag. Dynamic target selection still requires
integration tests. The route labels come from `input_cache.pipeline_code`, with
32 deck, 26 poster and 44 shared modules.
The arrow means "depends on". Cross-route calls are restricted to the historical
content_plan deck converter. Conditional dispatch in shared QA selects by canvas.

| Work area | Entry and downstream dependencies | State and contract |
| --- | --- | --- |
| Routing and design | SKILL.md → references/deck-workflow.md or poster-workflow.md → conditional art references | English, source binding and visual review belong to the selected route. No application UI, account system or server API. |
| Deck input | deck_run → deck_outline → deck_content_plan → deck_storyboard, deck_source_profile | Outline, plan or gated spec. The author owns copy and images. Keep content-plan.json, storyboard.md and source.json traceable. |
| Deck drawing | build_deck → deck_layout, deck_renderer, deck_* type, chart, quote, print and collage modules | Editable native shapes above seeded plates. Preserve picture treatments, clipping, print order, measured text and opt-out pages. |
| Poster input | poster_run → poster_outline, content_plan, build_poster, poster_contract | Keep schema, explicit controls, reports, roles and source paths. Poster layout failures have their own capacity diagnostics. |
| Poster drawing | poster_flow → infographic → poster_print, poster_collage, evidence_forms. poster_direction builds prepared plans | Flat fallback, measured collage and legacy spec families have different constraints. poster_layouts and poster_legacy_compose retain family and decoration controls. |
| Source contracts | plan_ledger → source_evidence, evidence_scale and artifact_io | Route compilers supply copy fields and validation. The deck compiler also checks the full storyboard. The ledger owns source atoms, binding and the coverage report. |
| Native evidence | deck_evidence_forms and evidence_forms → evidence_marks, evidence_style, evidence_metrics, native_vectors | mark_writers resolves the current objects after trials. Keep fitted type, chart placement and story structure in their route. chart_checks verifies saved shapes. |
| Print | deck_plate and poster builders → make_textures, ink_colors. Collage composers → collage_pieces. Stock adapters → paper_stock | Geometry, seeded noise and measured highlights are shared. Routes select ink roles, thresholds, crop and draw order. DeckPlates owns original, washed and embedded media. |
| Shared drawing | riso_kit, canvas, layout, native_vectors, elements, place_decor, make_textures | Points and rects, font measurements and seeded raster operations. Keep randomness local and preserve draw order. No new dependencies on route orchestration. |
| Local files and access | artifact_io, state_paths, element_runtime | Inputs resolve relative to the source. Output owns PPTX, style and media with legacy aliases. History is route-specific, with filtered legacy reads. State uses RISO_DESIGN_STATE_DIR or OS defaults. No credentials needed. |
| Text and reuse | font_catalog, textmetrics, typefit, metric_cache, input_cache, render_cache | Font face and engine identity bound measurements. Full-run and rendered caches have distinct keys, file checks and lifetimes. Keep optional cache failure separate from rendering failure. |
| External tools | doctor, render, run_manifest | System LibreOffice and explicit Node/kit have different discovery and execution contracts. RISOSLIDES_SOFFICE, RISOSLIDES_NODE, RISOSLIDES_KIT, DSH_HOME and RISO_RENDER_PROFILE affect selection or isolation. Preserve locks, timeouts, fallback reasons and build provenance. |
| Validation | qa, layout_check → chart, pixel, content and route review checks | CLI exits, stage logs, timings, run.json, summary.json and run-manifest.json describe an invocation. A rendered pass still needs human inspection. |
| Development | dev/check.py, unittest, dev/parity.py, bench, doctor | Python 3.10+, python-pptx, Pillow, NumPy, optional PyMuPDF and renderer. Keep dev files, gallery and generated work outside the runtime manifest. |

## State and failure boundaries

| Lifetime | Authoritative writer | Readers and recovery |
| --- | --- | --- |
| Input | Author or outline compiler | Resolve source-relative assets before publication. A plan hash binds content. A required storyboard also binds layout and page assignments. |
| Trial and page | Route planner, DeckPlates, Ctx.for_page and PaperLayers | Discard probe lists on rollback. Never reuse RNG state between renders. An embedded-plates index locates bytes. Only an authored print manifest declares reversals and inks. |
| Invocation | deck_run or poster_run with run_stages.Stages | Stage logs, timings, run.json, summary.json and run-manifest.json report this invocation. Successful producers register each file. Reused directories can contain older files outside the manifest. Check exit code and status first. |
| Review | Human reviewer in visual/review.json | Preserve a matching review only when presentation, render, plan and source identities agree. A QA pass alone leaves inspection pending. |
| Full run | input_cache under state_path("input-cache") | Verify the expected request payload and file hashes before restoration. Scope by route, code, inputs, options, assets, fonts and renderer. Publish index last. |
| Rendering and fitting | render_cache, metric_cache and font_catalog | Bind previews to source, renderer and DPI. Bind text to the font face and engine. Invalid optional entries are misses. Flush records to the workspace that loaded them. |
| User | state_paths and element_runtime | RISO_DESIGN_STATE_DIR overrides OS defaults. Unwritable explicit paths fail. Default storage can warn and fall back to a per-user temp root. Use separate history files and filter old mixed records. |
| Conversion | render.profile_lock, render.pick_route and doctor | One writer per LibreOffice profile. A busy profile fails explicitly. Direct PNG validation can fall back to PDF. Fast variant batches may fall back to individual runs. No background retry loop or credential store. |

## Parallel changes and verification

One owner per affected domain. Coordinate shared primitives, command contracts and
manifest regeneration at integration. Give concurrent runs separate output and state
directories. Use a separate process per runner because output capture and some font
caches are process-wide. Keep RISO_RENDER_PROFILE unset when using separate state
roots, or explicitly allocate one profile per worker. Run scripts directly with
`python scripts/<entry>.py`. For Python probes put the scripts directory on
sys.path. The project uses flat modules.

Stage runtime files first, run `python dev/check.py --write-manifest`,
stage MANIFEST.json, then run `python dev/check.py` and `python -m unittest discover -s dev`.
CI runs these checks without an office installation. It rejects cycles, undeclared
route edges, untracked runtime modules, unresolved globals, unmapped subprocess
owners and duplicate cross-module function bodies of at least three statements.
The comparison ignores comments, formatting and docstrings. It cannot identify
all semantically similar code. A new subprocess destination needs a manual map
review. The isolation test imports each route with the other scripts absent.
The shared validators and legacy bridge also need live dispatch tests when edited.

For release parity use the v5.0 testkit ZIP (SHA-256
d37932b4553c29eac8cdabb03ce48ee7622afe46b602a3b6b9b9b1b7b48311ff).
Unpack once. Use the same absolute kit, interpreter, fonts and renderer for both runs.

```sh
python dev/parity.py ../before --root ../clean-v5 --kit ../riso-slides-testkit
python dev/parity.py ../after --kit ../riso-slides-testkit --compare ../before
```

Use new output directories. Require successful cold audits and verify each manifest
against the files it names. Compare full PPTX files and their editable parts, PNG
previews, plans, media, style, layout, QA and review artifacts. QA must point at its
own presentation before the machine-specific path is removed. Exclude timings,
logs, invocation metadata and renderer scratch files from equality comparisons.
Inspect visual sheets and exercise legacy and failure cases separately.
Do not infer universal aesthetic equivalence from a finite test set.
