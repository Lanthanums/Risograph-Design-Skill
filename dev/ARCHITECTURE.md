# Maintaining Riso Slides

Start from the checkout containing VERSION and SKILL.md. The published v5.0 baseline is
310ab896785b543954e81b118d6bd022af908422. The two previous commits introduced deck collage
and rebuilt both authoring workflows. The gallery commit preserved their runtime.

## Ownership and dependency map

Run `python dev/check.py --graph` for every module, including lazy imports and runner
commands. The route labels use the same partitions as input_cache.pipeline_code.
The arrow means "depends on". Cross-route calls are restricted to the historical
content_plan deck converter. Conditional dispatch in shared QA selects by canvas.

| Work area | Entry and downstream dependencies | State and contract |
| --- | --- | --- |
| Routing and design | SKILL.md → references/deck-workflow.md or poster-workflow.md → conditional art references | English, source binding and visual review belong to the selected route. No application UI, account system or server API. |
| Deck input | deck_run → deck_outline → deck_content_plan → deck_storyboard, deck_source_profile | Outline, plan or gated spec. The author owns copy and images. Keep content-plan.json, storyboard.md and source.json traceable. |
| Deck drawing | build_deck → deck_layout, deck_renderer, deck_* type, chart, quote, print and collage modules | Editable native shapes above seeded plates. Preserve picture treatments, clipping, print order, measured text and opt-out pages. |
| Poster input | poster_run → poster_outline, content_plan, build_poster, poster_contract | Keep schema, explicit controls, reports, roles and source paths. Poster layout failures have their own capacity diagnostics. |
| Poster drawing | poster_flow → infographic → poster_print, poster_collage, evidence_forms. poster_direction builds prepared plans | Flat fallback, measured collage and legacy spec families have different constraints. poster_layouts and poster_legacy_compose retain family and decoration controls. |
| Shared drawing | riso_kit, canvas, layout, native_vectors, elements, place_decor, make_textures | Points and rects, font measurements and seeded raster operations. Keep randomness local and preserve draw order. No new dependencies on route orchestration. |
| Local files and access | artifact_io, state_paths, element_runtime | Inputs resolve relative to the source. Output owns PPTX, style and media with legacy aliases. History is route-specific, with filtered legacy reads. State uses RISO_DESIGN_STATE_DIR or OS defaults. No credentials needed. |
| Text and reuse | font_catalog, textmetrics, typefit, metric_cache, input_cache, render_cache | Font face and engine identity bound measurements. Full-run and rendered caches have distinct keys, file checks and lifetimes. Keep optional cache failure separate from rendering failure. |
| External tools | doctor, render, run_manifest | System LibreOffice and explicit Node/kit have different discovery and execution contracts. RISOSLIDES_SOFFICE, RISOSLIDES_NODE, RISOSLIDES_KIT, DSH_HOME and RISO_RENDER_PROFILE affect selection or isolation. Preserve locks, timeouts, fallback reasons and build provenance. |
| Validation | qa, layout_check → chart, pixel, content and route review checks | CLI exits, stage logs, timings, run.json, summary.json and run-manifest.json describe an invocation. A rendered pass still needs human inspection. |
| Development | dev/check.py, unittest, dev/parity.py, bench, doctor | Python 3.10+, python-pptx, Pillow, NumPy, optional PyMuPDF and renderer. Keep dev files, gallery and generated work outside the runtime manifest. |

## Parallel changes and verification

One owner per affected domain. Coordinate shared primitives, command contracts and
manifest regeneration at integration. Give concurrent runs separate output and state
directories. Stage runtime files first, run `python dev/check.py --write-manifest`,
stage MANIFEST.json, then run `python dev/check.py` and `python -m unittest discover -s dev`.
CI runs these checks without needing local fonts or external executables.

For release parity use the v5.0 testkit ZIP (SHA-256
d37932b4553c29eac8cdabb03ce48ee7622afe46b602a3b6b9b9b1b7b48311ff).
Unpack once. Use the same absolute kit, interpreter, fonts and renderer for both runs.

```sh
python dev/parity.py ../before --root ../clean-v5 --kit ../riso-slides-testkit
python dev/parity.py ../after --kit ../riso-slides-testkit --compare ../before
```

The check compares rendered PNGs and the editable presentation parts including embedded
media. Inspect visual sheets and compare additional legacy and failure cases separately.
Do not infer universal aesthetic equivalence from a finite test set.
