# Refactoring log and task pool

## Baseline

- v5.0 has 90 Python modules, 24,797 lines and five strongly connected components.
  The original runtime manifest verifies. Its ten release fixtures live outside Git.
- Added reproducible dependency, manifest and cold-render checks. The graph records
  370 edges including literal lazy imports and CLI stages. CI runs the portable subset.
- Independent review reproduced two additional hazards. Broken previous sidecars can
  mask a failed deck invocation. A poster draft cache can contain an unrelated old PPTX.

## Decisions

1. Keep design instructions, references, style thresholds, templates and seeded order
   stable. Compare editable parts as well as rendered images. A blanket merger of
   route modules would couple art direction and invalidate unrelated caches.
2. Keep the flat scripts import contract. Use existing owners or extract a dependency
   only when removing it would duplicate logic or restore an import cycle. Avoid a
   second package hierarchy. The developer tools are excluded from runtime packaging.

## Task pool

| State | Work and verification |
| --- | --- |
| Done | Separate measured poster review, contracts and legacy families. Exercise modern, flat and legacy callers. |
| Done | Resolve paper, typography, catalogue and placement cycles. Compare seeded outputs and native XML. |
| Done | Share source inventory, evidence scale, chart checks, binding and common marks. Keep storyboard and poster copy rules separate. |
| Done | Bind stage reports, cache keys, current outputs and render profiles. Reproduce stale input, failed refresh and variant cases. |
| Done | Isolate per-page random streams. Consolidate color arithmetic, measured sheet geometry and text grouping. |
| Done | Enforce import ownership, process ownership, duplicate checks, pruned imports and cold output comparisons. |
| Done | Check the final tree against the release kit, isolated CLI workloads and an exported archive. See the closing record. |

## Product decisions

- Preserve both the historical content_plan deck bridge and dedicated deck entry.
  The generic annotated classic conversion can reject evidence_basis on v5.0.
  Aligning the dialects or retiring the bridge needs an external contract decision.
- Plain legacy plans accept some absent evidence and a separately edited source
  hash. Requiring new fields would change old inputs. Keep strict storyboard
  verification. Decide separately how to handle corrupt or obsolete human reviews
  before allowing automated repair or replacement of approval records.
- Keep the measured print, flat, dialect and legacy layouts. Their fit objectives,
  fallback precedence, title placement, emphasis and ink rounding differ.
  Merging these large search functions or changing thresholds would need visual
  acceptance examples beyond the ten release fixtures. No visual policy was tuned.
- Keep explicit renderer choice, process timeouts and the existing fallback policy.
  Do not interpret old files as success when an argument parser or preflight
  exits without a current output destination.

## Poster planning

Moved the exact source walker and ink/archetype decisions to poster_design and the
read-only plan checks to poster_metrics. Legacy layout families use the same
poster_editorial typesetter. Consumers import their direct dependencies. This avoids
callbacks through both planners. Two cycles removed. Four tests passed. Independent
poster-repair draft comparison matched the v5.0 plan, source, preflight, summary
and both images byte for byte.

## Paper engine

All ten baseline audits passed (74 pages and 706 PNG/PPT part digests).
Shared paper_stock owns grain, tears, halftone, masks, shadow preparation and
compositing. The deck supplies its picture printer and full-size stroke, the poster
keeps its quiet ground, bounded strokes and ordered parallel scheduling. This broke
the picture cycle and removed the second raster engine. Five direct comparisons
including all three picture treatments and nine independent checks across scales
and worker counts matched v5.0. Six portable tests passed.

## Text measurement

textmetrics owns line tokens, rich-run measurement, no-wrap padding and font face
resolution. metric_cache takes a resolved path and index. The Venn figure now lives
with deck marks, so common drawing primitives no longer call the fitting layer.
The documented typefit.draw interface remains. Nine tests passed. A local comparison
of 18 font, weight and text combinations and native Venn XML was identical. Independent
measure_text checks covered fitting, explicit widths and missing fonts.

## Element catalogue and placement

One registry loads elements_a before elements_b in either import order. elements
provides the public catalogue and render CLI. element_dialects selects the safe pool,
place_decor owns placement and the route entrypoints keep their density and canvas
rules. Removed the CLI's second-copy repair. No cycle exemptions remain. Shared
upward edges are restricted to the two validators. All 74 seeded element images and
72 route/dialect combinations matched v5.0. Independent checks matched import order,
five CLI queries and a rendered group C sheet. Twelve tests passed.

## Stage execution

run_stages.Stages owns timing, command execution, logging and failure summaries.
QA, layout and rendering now accept explicit argv. Direct commands install their
UTF-8/error boundary once, imports leave the host exception hook alone. The poster
renderer still uses its 300-second subprocess. File hashes and indented JSON writes
share artifact_io. Independent review caught a cp1252 console regression and both
runners now initialize their own streams. A five-page legacy draft under a Unicode
path, saved-deck layout check, saved-poster QA and 16 tests passed.

## Poster ground regression

Full rendering caught a mistaken local import introduced during cleanup after
the small paper tests. Restored the shared paper import in render_ground and
checked it directly with the repair plan. CI now checks nested function globals
across every runtime script, including paths that draft mode skips.

## Run ownership and cache integrity

Replaced recursive directory inventory with producer records in Stages. The builders,
review sheets, QA reports and renderer declare current outputs. Cache publication
uses the resulting hashes and publishes its index last. Stale files are neither
recertified nor deleted. Early input errors invalidate previous reports. Restore
relocates generated draft and compiled-spec paths and preserves matching reviews.
The accepted picture suffixes now also drive asset invalidation, including WebP.

Three old failures were captured before migration. Independent review reproduced
the fixes and found malformed-source and asset edge cases. All eight malformed
input probes now exit 1 and write FAILED. Twenty tests passed. The legacy deck and
repair poster rendered, then restored in new directories with INPUT_HIT. All four
artifact maps rehashed cleanly. The repair PNG matched the v5.0 baseline.

## Evidence and chart validation

source_evidence owns number parsing, offsets, evidence statistics, form selection
and validation. chart_checks owns native saved label and zero-origin checks.
Removed the duplicate scale table and all deck_scale imports. The existing route
modules retain typed poster scalars, deck leading decimals, declared relations,
quoted units and visible poster-unit checks. Corrected route cache ownership.

Independent review found two accidental reads of deck-only data on the poster path.
Both now have regressions. The two profile CLIs and 136 comparisons covering
profiles, annotations, valid and altered plans, compiled output and saved native
chart checks matched the baseline. Twenty-six portable tests passed.

## Source ledger and copy contracts

- Moved inventory, lossless migration, source and module validation, annotation and
  outline serialization into plan_ledger. A separate compiler per route keeps
  storyboard ordering, visible copy fields and infographic budgets independent.
  Both compilers and poster design use artifact_io for canonical UTF-8 JSON digests.
- Matched 136 v5 comparisons and 527 independent checks including adaptation
  thresholds, nested copy, malformed plans and saved files. Legacy CLI and
  storyboard exports matched. Added four portable contract tests.
- Pending product decision. The historical generic --target deck with --annotate
  and --to-spec can reject a verbatim classic spec on evidence_basis. The old and
  new CLI agree. Keep strict provenance and the dedicated deck compiler.

## Paper layers, geometry and review

- PaperLayers owns sheet IDs, edge selection, construction order and shared offcuts.
  Route composers supply seed keys, inks, treatment, fitting and scene direction.
  Consolidated deck_material into evidence_style, retaining the poster print bypass
  and Swiss width. Both routes measure semantic bounds and produce review images once.
- Deck list hierarchy, poster negative space and garnish checks stay route-owned.
  Verified 76 release comparisons and 654 independent checks of scenes, seeded
  draws, legacy hierarchy, edges, image modes and review scaffolds. Added portable
  tests of layer order, margins, stroke weights and projected review sizes.

## Editable form writers

- Shared the form set, default icon map, statistic marks, pictograms, statistic
  rows, labeled items, stamp and measured module records. Kept heading units,
  tight collage sizes, poster figure overrides, label semantics and chart layout
  in their route writers. The smaller writers have no cross-route imports.
- 64 standard examples matched v5. Independent review found that a one-shot
  rectangle iterator was consumed twice. Passed the already measured region,
  added the iterator to tests and reran all 1,514 comparisons with no differences
  including 1,037 expected error cases and their partial outputs.

## Cache identity and state ownership

- Reproduced four failures before changing cache code. Full-run keys missed
  the selected console binary and home-relative images, retained environment
  values, malformed metrics broke optional reads and inconsistent render indices
  could pass verification. Share path resolution, catalog stamps, atomic JSON
  publication and streaming file hashing. Hash environment values before persistence.
- Metric records now belong to the directory that loaded them. Changing workspace
  flushes only to the original location. Invalid entries are misses. Verified
  separate workspaces with synthetic and actual fitted text.
- Review caught a PDF stem versus filename mismatch. Corrected the check, used
  real identity generation in tests, verified all ten v5 cache records with
  their original keys and exercised deck/poster hit, restore and DPI invalidation.
  Normal keys change with code. Typography and native XML matched under UTF-8.

## Runner identity and process isolation

- Both runners check the stored payload before copying cached output. A cache
  moved under a different request key was previously accepted. Deck outlines
  now bind the generated content-plan.md in their output manifest too.
- Pass profile options to conversion, batch and rasterization without changing
  the host environment. Review caught missing kit child environment propagation.
  Confirmed both steps with Node and a recording kit stub plus a real system
  conversion. Four real draft pairs restored correctly. Misplaced entries made
  no output. Tests cover both subprocess and in-process state.

## Renderer diagnostics and provenance

- A warm doctor report previously claimed success after the configured executable
  became invalid. Verify the binding, profile, binaries, state directory, package
  and last success. Probe in a fresh destination before publishing the sample.
  Use the same expanded output path for reading and writing diagnostic state.
- Share metadata construction for batch, PDF and direct conversion. File inputs
  now use artifact_io.sha. Embedded bytes and compound engine keys retain their
  own serialization. Historical metadata matched on all ten cases.
- Verified profile isolation in direct, fallback, batch, calibration and PDF paths.
  Seven recording-kit runs covered warm hits, repeated refresh, failed profiles
  and repaired package files. Real LibreOffice produced a nonblank 144 px probe.
  Added tests for invalidation and ordered hashes from a single-pass iterator.

## Deck plates

- Extracted plate preparation and finalization from build_deck. DeckPlates owns the
  original field, page reversal, measured chrome, composite and media records.
  Placement and refinement keep their execution order and fresh text bounds.
- Reproduced stale JPEG selection in a reused directory even when the new PNG
  was supplied or missing. Resolve originals in the input directory first.
  For unindexed media record the actual output plate so QA cannot read stale
  reversal, extensions or unwashed originals. No old user media is deleted.
- Prebuilt plain and indexed PPTX parts matched the original on clean builds.
  The reused-directory PNG now matches the clean build, a missing source fails.
  Review also matched generated classic, modern and explicit-index cases. Tests
  bind the final bytes to the PPTX picture and exercise priority and reversal.

## Unindexed media compatibility

- Review reproduced a missing token lookup and a spurious reversal failure when
  an embedded-file index was treated as an authored print design. Added the
  embedded-plates marker and a single manifest reader. Geometry, structure and
  pixel policy consult declared designs. Image lookup uses the actual plate.
- The one- and five-page unindexed cases retained the original PPTX and QA items,
  with all six embedded images now correctly located. Explicit and generated
  print manifests still undergo their original checks.

## Runner orchestration and variants

- Moved review assembly and report writing out of the build functions. Deck
  review hashes the presentation and source once. Plan compilation no longer
  rewrites normal runner arguments. One poster plan compiler and renderer option
  function serve normal, variant and preflight paths. Preserve their exit codes.
- Reproduced draft variants displaying stale renders even on failed columns.
  Respect audit, autofit and explicit backend choices. Only fast system jobs can
  use the batch optimization. On batch failure report the cause and use each
  successful column's regular renderer once. Keep failed columns out of contact
  sheets. Invalidate stale variant/preflight results on bad input with --out.
- Independent review covered 17 CLI comparisons, 71 review artifacts, six
  backend/option combinations, nine bad auxiliary requests and injected batch
  failure. Real repair variants blocked column one as before. Columns two and
  three now show their current drafts. Added mock-backed regression coverage.

## Stage 0 contract

The ledger owns BOM-aware input, platform-specific repair commands and plain-plan
verification. The deck compiler still compares the entire recompiled storyboard
spec. Reusing its gate for the skip report removes another CLI copy. Independent
comparison found identical results and errors on 128 cases, including altered
bindings, quoted paths and four release plans. All 136 evidence probes matched.
Tightening legacy handling of absent evidence or a separately changed source hash
needs a compatibility decision. The v5 checks on plan and output hashes stay intact.

## Drawing and trial layout

All three module planners now use evidence_marks.mark_writers. They replace
object lists when restoring measured trials, so callbacks always resolve the
current list. The collage routes use collage_pieces.add_marks for print layers.
Text fitting, emphasis and placement remain local. Independent comparison matched
91 cases including complete deck, print and flat plans, fallback, page furniture
and 18 rejected trials. Regression tests exercise restored lists and draw order.

## Texture state

The previous code reseeded two global generators. Tests reproduced both caller
state corruption and pixel drift in concurrent renders. A per-page shallow copy
holds independent Python and NumPy MT19937 streams, preserving the draw sequence
through circles, fields, quiet zones and registration. Direct drawing allocates
its own fallback streams lazily. Duotone owns its own noise. No callers of the
internal reseed helper remain. A lock would have serialized independent renders.
Independent review matched 81 samples, 162 threaded replays, three full-size
JPEGs and three duotone PNGs. The bundled selftest and the post-review comparison
of 1,075 color and texture samples against v5.0 passed.

## Palette ownership

ink_colors now owns the seven six-color palettes, document overrides, channel
conversion, tint and linearized contrast. Texture commands keep named palette
precedence. Poster plan multiplication rounds and poster collage overprint floors.
Legacy raw brightness and float32 paper math keep their own units. Import aliases
preserve flat-script callers. Direct package imports such as scripts.deck_ink
are outside the documented flat scripts convention and need scripts on sys.path.
Independent comparison matched 65,536 overprints, 256 gray values, 4,000 color
samples, 23,376 panel choices, 20,454 underprints and both texture commands.
All 1,075 release baseline color and texture probes matched.

## Sheet and overlap geometry

collage_pieces measures joined-line segments, highlight locations and list rows.
The six-word deck and seven-word poster limits, authored overrides, padding, ink
and opacity remain separate. layout now owns ordered connected components. The
only layer_groups caller, qa, migrated from textmetrics. Nearby decorations and
matching misregistration plates use different predicates. Independent review
matched text groups on all 74 pages, 222 geometry cases, 93 sheet samples, 13
span XML outputs, five posters and 33 highlights. Another 1,250 probes matched
the v5.0 release. No generated art or copy rules changed.

## Enforced boundaries and release checks

- The AST check now rejects copied cross-module bodies of at least three
  statements, unknown subprocess owners and runtime scripts missing from Git.
  The graph identifies the six process owners separately from its import graph.
  Physically pruned tests load 76 deck-side and 70 poster-side modules from
  separate temporary roots. Both include the same 44 shared modules.
- Cold audit comparison now requires audit mode, a single fresh render, successful
  reports, current file hashes, exact preview count and correct QA binding. It
  includes whole PPTX archives, editable parts, plans, native styles, images and
  review sheets. Two earlier 74-page candidate runs matched all 1,577 digests.
- Independent review found a time-dependent ZIP timestamp in a synthetic test.
  Fixed ZipInfo metadata and repeated with a delay across timestamp boundaries.
  Python 3.12 passed offline architecture checks. Local full tests use 3.14.

## Final integration record

The remote main branch and peeled v5.0 tag both resolved to 310ab896785b543954e81b118d6bd022af908422.
The verified scripts tree is 852a07c6d69656b434a9ff2538692df024365935.
The source archive contains 143 manifest entries including 102 scripts and 32 references.
SKILL.md, VERSION, all references, READMEs, gallery assets and requirements match
the release. No installed copy was replaced.

| Check | Result |
| --- | --- |
| Dependency audit | 90 modules and five cyclic components at entry. 102 modules, 426 recorded edges, zero cycles and zero duplicate bodies above the check threshold at exit. |
| Windows test environments | All 72 tests passed on Python 3.12.15 in an isolated venv and on Python 3.14.7. The stdlib-only gate, undefined-name lint, skill validation and Git whitespace checks passed. Hosted CI was not run. |
| Release kit | Ten fresh audit runs passed with LibreOffice. Five decks and five posters yielded 74 previews and 1,577 equal digests. All ten PPTX archives were byte-identical to v5.0. Each page retained native text objects. Rehashed all 747 reported artifact entries. |
| Compatibility | All 15 collage-off previews also matched the archived v4.5 fixture. Two fresh-directory cache restores reported INPUT_HIT and verified 138 deck and 24 poster entries. |
| Route isolation | The pruned deck set built and audited the 13-page picture outline and five-page legacy spec. The pruned poster set audited the repair outline and built the legacy graphic with 43 structural checks. Modern previews and PPTX parts matched v5.0. |
| Renderer load | One isolated poster conversion timed out at 180 seconds during overlapping cold runs. Replayed the isolated workloads sequentially with a dedicated warmed profile. All four paths passed. Keep production timeouts intact and reduce parallelism on saturated hosts. |

Review sheets were spot-checked, including picture treatment, charts and open
and reversed pages. This comparison covers the named fixtures on one host.
PowerPoint desktop and a real external Node kit were not used for the final
visual audit. No new review approvals were issued. The remaining decisions above
would change product behavior or require additional design evidence. Reopen the
task pool when an input, caller or failure demonstrates a new contract.
