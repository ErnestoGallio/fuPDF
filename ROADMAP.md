# Personal PDF Annotator — Implementation Roadmap

**Status:** normative milestone sequence  
**Version:** 0.3\
**Date:** 2026-09-01

## 1. Purpose

This file defines **implementation order and stop gates**, not product behavior. Product behavior remains governed by `PROJECT_SPEC.md`, architecture by `ARCHITECTURE.md`, and release criteria by `ACCEPTANCE_TESTS.md`.

Codex may work autonomously **inside the currently assigned milestone**, including iterating on code and tests, but must stop at the milestone exit gate and report. It must not begin the next milestone without a new explicit instruction.

M0, M1 and M2 are completed milestones. Their definitions below remain unchanged as the historical scope and criteria for that work. The expanded v1 tool set and command/service requirements apply to future milestones only; this documentation update does not start M3 or reopen M0–M2.

Every milestone must end with:

- files changed;
- tests/commands run and results;
- acceptance-test IDs PASS / NOT RUN / BLOCKED;
- unresolved risks/limitations;
- no commit unless explicitly requested.

---

## M0 — Foundations and technical-risk spikes

### Goal
Validate the architectural assumptions that would be expensive to change later. This is not a product-feature milestone.

### In scope
- `pyproject.toml`, src/test package skeleton, pytest, minimal local logging.
- Pin Python 3.11-compatible PySide6 and PyMuPDF 1.28.x patch versions after verification.
- Minimal PySide6 window/entry point.
- Windows `multiprocessing`/`spawn` bootstrap.
- Typed IPC prototype with `document_id`, generations/request ids, bounded non-blocking GUI-side transport, graceful shutdown and worker-failure detection.
- Two simultaneous test workers opening two disposable PDFs to prove isolation.
- Canonical-coordinate contract implementation skeleton + tests for rotation/CropBox assumptions.
- Raster transport spike: RGB payload, ownership/lifetime, in-flight bound and oversized-raster policy.
- **Non-interactive disposable spikes** proving:
  - FreeText with independent fill/border while user text remains plain;
  - native FreeText callout with independent colors;
  - save→temporary candidate→one-shot validator→Windows replace/reopen feasibility.
- No writes to user production PDFs; spikes use fixtures/copies only.

### Out of scope
Viewer product UI, toolbar, sidebar, search, interactive annotations, layouts, full undo/redo, production Save/Save As.

### Exit gate
All M0 technical assumptions either pass with automated/reproducible evidence or are reported as blocking before M1. No unresolved coordinate/FreeText/IPC/save-feasibility ambiguity may be silently carried forward.

---

## M1 — Document lifecycle and multi-document sessions

### Goal
Open/close multiple PDFs safely with one persistent worker per document and independent tab/session state.

### In scope
- `DocumentManager` / `DocumentSession`.
- Open PDF metadata/page geometry without eager rasterization.
- Reject encrypted/protected/corrupt unsupported input cleanly.
- Canonical path + file identity/signature tracking.
- Duplicate-open activates existing tab.
- Basic document tabs, dirty indicator plumbing (no annotation mutations yet).
- Clean worker shutdown and failure isolation.

### Primary acceptance
AT-DOC-01/02/03/05/06/08/10, relevant worker-failure tests.

---

## M2 — Virtualized continuous viewer

### Goal
A correct lazy single-page continuous viewer before optimization complexity.

### In scope
- virtual page placeholders;
- active viewport tracking;
- visible-page rendering through worker;
- RGB page raster transport/adoption;
- stale render rejection;
- continuous vertical scrolling;
- mixed page sizes.

### Primary acceptance
AT-VIEW-01/04, AT-PERF-01/04/06.

### Stop gate
Do not start cache/zoom tuning until basic virtualization is correct and GUI never waits synchronously for rendering.

---

## M3 — Rendering performance, cache and zoom

### Goal
Make the viewer genuinely light and fluid.

### In scope
- global resident raster budget;
- in-flight raster budget/backpressure;
- maximum single-raster policy;
- bounded worker caches/optional DisplayList only if measured useful;
- nearby prefetch for active tab;
- inactive-tab raster trimming/no speculative prefetch;
- zoom immediate geometric scaling + debounced definitive render;
- instrumentation for render latency/cache hits/stale jobs/memory counters.

### Primary acceptance
AT-VIEW-06/07, AT-PERF-02/03/05/08/09/10/12/13.

### Stop gate
Record performance on representative 200–400 page PDF before proceeding. Do not introduce shared memory or render pools without measurements and spec change.

---

## M4 — Page layouts

### Goal
Add the remaining display modes without changing continuous-scroll semantics.

### In scope
- single;
- two-page spreads;
- two-page with isolated cover;
- layout switching preserving zoom/reading anchor.

### Primary acceptance
AT-VIEW-02/03/05 plus coordinate regression tests.

---

## M4.1 — Regional high-zoom rendering

### Goal
Preserve target raster density when a full-page raster would exceed the bounded single-raster policy.

### In scope
- keep full-page rendering at ordinary zoom when the ideal raster fits;
- select regional rendering from the estimated ideal full-page byte requirement, not an arbitrary zoom threshold;
- deterministic bounded regions with limited visible-first overscan/prefetch;
- full-page and regional entries in the same global multi-document raster cache;
- seam-free composition across CropBox, rotation, DPR and all M4 layouts;
- stale-response rejection, inactive-tab trimming and bounded cleanup for regional work;
- native Windows quality/performance evidence at 300–800%.

### Out of scope
Text selection, annotations, search, saving, a second cache budget, a render pool or changes to canonical PDF geometry.

### Primary acceptance
AT-PERF-02/03/04/05/06/08/09/12/13/14/15/16 and AT-VIEW-06/07.

### Stop gate
Stop before M5 if correct regional rendering would require a different worker model, a replacement viewer, a new dependency or a change to canonical coordinates.

---

## M5 — Annotation command/service foundation

### Goal
Establish the shared, source-independent command path before implementing interactive annotation tools.

### In scope
- Structured domain commands conceptually equivalent to `CreateInk`, `CreateHighlight`, `CreateTextBox`, `CreateCallout`, `CreateDeleteText`, `CreateInsertText` and `CreateReplaceText`.
- The A-06 path: UI → structured annotation/edit command → annotation service → document worker → PyMuPDF/PDF.
- Service submission/validation and authoritative worker-side handling through the existing isolated IPC architecture; no PDF encoding in UI handlers.
- Document/generation/revision identity and target preconditions; text targets carry page, canonical geometry and selection-derived range/boundary data, not only a string.
- Common routing for permitted later update/delete/undo operations; reuse serialized mutation and dirty/revision rules.
- Contract/dispatch tests with test doubles where concrete tool adapters are not yet implemented. Real PDF adapters are added in their respective milestones.

### Out of scope
Interactive annotation creation, unverified editorial encoding, automation interfaces, AI/LLM agents/APIs and semantic document models. Completed M0 probes are not retroactively refactored into product tools.

### Primary acceptance
ANN-11, A-06 and the foundation portion of AT-CMD-01; subsequent tool milestones complete its real-adapter coverage.

### Stop gate
Demonstrate one shared command domain and service boundary independent of GUI events, with no cross-document or stale-target mutation. Do not implement a second PDF mutation path for a tool or future caller.

---

## M6 — Text selection and Highlight

### Goal
Implement reliable char-aware single-page text selection and native PDF Highlight.

### In scope
- text geometry cache for visible/recent pages;
- endpoint→character-range resolution;
- reverse drag;
- multiline and two-column deterministic behavior;
- exact quad preview/commit identity;
- image-only no-op behavior;
- native Highlight persistence through the M5 `CreateHighlight` service path;
- selection-derived target data reusable by later Delete/Replace commands; character-boundary data for later Insert targeting, without introducing editorial tool UI or encoding yet.

### Primary acceptance
AT-ANN-05/06/07, AT-COORD-01/02, AT-ACROBAT-02 when manual test is available.

### Stop gate
Verify one saved Highlight manually in Acrobat before relying on the annotation layer design for later tools.

---

## M7 — Freehand Ink

### Goal
Implement immediate freehand preview and native PDF Ink persistence.

### In scope
- pen gesture/preview;
- preset stroke color;
- canonical point conversion;
- create/select/delete app-created Ink;
- `CreateInk` and permitted mutations through the M5 service;
- sidebar/event plumbing may remain minimal until M12.

### Primary acceptance
AT-ANN-01/02/10, coordinate tests, AT-ACROBAT-01.

---

## M7.1 — Move app-created Ink

### Goal
Add natural drag movement for app-created Ink without broadening the annotation surface or beginning M8.

### In scope
- Pen-off hit testing, selection and Qt-only translated drag preview for app-created Ink.
- One explicit typed `MoveInk` command through A-06 on release only; no IPC or PyMuPDF work during mouse move.
- Canonical unrotated translation deltas across all layouts, zooms, rotations and CropBox offsets.
- Deterministic whole-path boundary clamp on the original page; no cross-page movement or point-wise distortion.
- Worker adapter update of native `/Ink` geometry while preserving app `annotation_id`, `/NM`, style and path topology.
- Revision/dirty/stale/failure/cancel routing through the existing serialized service contract, plus targeted drag timing instrumentation and regression tests.

### Out of scope
- Highlight movement; external annotation movement; Text Box/Callout movement or resize; undo/redo implementation; M8 and later milestones.

### Primary acceptance
AT-ANN-01/02/10, AT-CMD-01, AT-COORD-01/02 and M7/M6/M4.1 regression smoke.

### Exit gate
Pass only when an app-created Ink drag is previewed locally, commits exactly one successful native `/Ink` mutation on release, preserves identity/style/topology except for translation, and does not regress Pen, M6 selection, Highlight, delete, dirty-close, multi-document isolation or canonical-coordinate behavior. Stop before M8.

---

## M8 — Text Box / FreeText

### Goal
Implement app-created plain-text boxes with independent fill/border and reliable saved appearance.

### In scope
- drag rectangle;
- plain-text editing;
- internal fixed escaped rich-text serialization only if required by pinned API;
- move/resize;
- same-document page transfer through one typed FreeText mutation;
- fill/border presets;
- Helvetica, Times and Courier with 6–72 PDF-point sizes;
- auto-confirm that retains failed editor state, and pending optimistic overlay replacement/rollback;
- overflow prevention;
- native FreeText persistence through `CreateTextBox` and the common service for permitted edits.

### Primary acceptance
AT-ANN-03/04/10, AT-ACROBAT-03.

---

## M9 — Callout / FreeTextCallout

### Goal
Implement native editable callouts compatible with Acrobat.

### In scope
- anchor + text-box gesture;
- native callout geometry/intent;
- move box/anchor, resize box;
- plain text + fixed internal styling path;
- fill/border-line colors;
- overflow prevention;
- `CreateCallout` and permitted mutations through the common service.

### Primary acceptance
AT-ANN-08/09/10, AT-ACROBAT-04.

### Stop gate
Complete AT-ACROBAT-01..04 for the Pen, Highlight, Text Box and Callout annotation/reporting group. The separate editorial-correction gates follow in M10/M11; these checks alone do not establish InDesign compatibility.

---

## M10 — Editorial comment encoding and interoperability spike

**2026-09-08 status: spike implemented; Acrobat interoperability and save/reopen
round trip PASS, confirmed by the user.** The probe opens correctly; Delete,
Insert and Replace are recognized and displayed with correct ranges, payloads
and Replace grouping. The full suite was run manually by the user: PASS, exit
code 0. The service/worker probe, reference comparison and evidence are in
[M10_REPORT.md](M10_REPORT.md). InDesign Import PDF Comments / Accept remains
NOT RUN because InDesign is unavailable. M10 is not a final PASS pending that
gate; M11 has not started. This status update changes documentation only and
does not rerun tests.

### Goal
Validate native Delete/Strikethrough, Insert and Replace comment encodings and their actual Acrobat/InDesign behavior before definitive interactive implementation.

### In scope
- Disposable fixtures from an unchanged InDesign source and its PDF export, with exact expected text and recorded application versions.
- Exercise the M5 command/service domain and M6 selection targets through a non-interactive test caller; PyMuPDF remains the writer inside the owning worker.
- Validate StrikeOut encoding and discover/verify Insert Text and Replace Text encoding without assuming a PDF subtype/dictionary combination is sufficient.
- Prefer the pinned public API; isolate, document and test any strictly necessary low-level dictionary manipulation. No additional PDF library without demonstrated need and an explicit dependency decision.
- Verify native Acrobat recognition, persistence, and app → Acrobat → save → app preservation.
- Verify InDesign Import PDF Comments type, availability of `Accept`, and its exact deletion/insertion/replacement effect, including Unicode payloads and repeated target text.
- Test app → Acrobat → save → InDesign as well as direct app → InDesign import; use fresh copies of the unchanged source for each case.
- A disposable save/export test harness sufficient for these checks, not production Save/Save As UI or recovery implementation.

### Primary acceptance
PDF-05/06; service/spike portions of AT-EDIT-01..03; AT-ACROBAT-06..09 and AT-INDESIGN-01..04.

### Stop gate
All three encodings must have reproducible automated persistence evidence and passing manual Acrobat/InDesign gates before M11. Wrong/generic comment type, unavailable `Accept`, incorrect target or lost payload fails the gate. Missing Adobe applications means NOT RUN/BLOCKED, never inferred compatibility. Report an unresolved encoding as blocking rather than substituting a Text Box/Callout or graphic mark. This is a future spike, not a reopening of M0.

---

## M11 — Interactive editorial corrections

### Goal
Implement the three required editorial tools using the encoding proven in M10 and the common command/service path.

### In scope
- Delete Text / Strikethrough from a confirmed text range and ordered quads.
- Insert Text at a confirmed character boundary with plain Unicode text; define the minimal insertion-point interaction in this milestone.
- Replace Text for a confirmed range with plain Unicode replacement text.
- Preview and commit use the same confirmed target; original PDF text remains unchanged.
- Create/select/delete each correction as one logical item, including all native objects required by its validated encoding.
- Apply document/generation/revision checks, dirty state and external-annotation preservation through the common service.
- Repeat the Acrobat/InDesign gates through actual interactive creation and disposable test export; production Save/Save As is still M15.

### Primary acceptance
ANN-08..11, PDF-05/06, AT-EDIT-01..04 (sidebar/undo portions completed in M12/M14), AT-CMD-01 real-adapter coverage, AT-ACROBAT-06..09 and AT-INDESIGN-01..04.

### Stop gate
All three interactive tools must preserve the M10 semantics and pass the manual import/`Accept` cases. Do not add formatting, retargeting workflows or extra annotation tools; do not proceed with an unverified substitute encoding.

---

## M12 — Annotation inventory and sidebar

### Goal
Provide the collapsible comments/interventions sidebar and navigation.

### In scope
- enumerate app/external annotations;
- app stable `/NM` identity; safe session identity for external missing/duplicate names;
- read-only policy for external annotations not losslessly representable;
- document-order sorting;
- click→scroll/reveal/flash;
- live create/edit/delete updates;
- all seven domain kinds, with each editorial correction represented as one logical entry showing its target/payload as appropriate, even if its encoding uses multiple PDF objects.

### Primary acceptance
AT-SIDE-01..04, AT-ANN-12, AT-COORD-03 and sidebar/preservation portions of AT-EDIT-04.

---

## M13 — Text search

### Goal
Implement progressive lightweight Ctrl+F search without degrading rendering.

### In scope
- find bar;
- NFKC + casefold with original-geometry mapping;
- page-sliced progressive search;
- provisional result count;
- cancellation/query generations;
- next/previous and post-completion wrap;
- temporary UI-only result overlays.

### Primary acceptance
AT-SEARCH-01..07, AT-PERF-05/10 regressions.

---

## M14 — Undo/redo and revision hardening

### Goal
Complete semantic undo/redo and harden the command/service model established in M5 before production saving; do not introduce a separate late command layer.

### In scope
- harden the existing serialized per-document mutation queue and service boundary;
- pending/confirmed/saved revision state;
- semantic command history, treating an editorial correction and its native components as one coherent operation;
- undo/redo for operations allowed by ANN-05 across all seven domain kinds;
- text-editor-local shortcut precedence;
- dirty-state correctness under delayed responses;
- multi-document history isolation.

### Primary acceptance
AT-ANN-10/11, AT-DOC-04/07/09, AT-CMD-01, remaining undo/revision portions of AT-EDIT-04 and revision-specific tests.

---

## M15 — Production Save, Save As and Acrobat/InDesign round trips

### Goal
Implement safe persistence without silent data loss.

### In scope
- revision save barrier;
- external file signature conflict check;
- incremental Save;
- full-save temporary candidate + validator + replace/reopen/recovery state;
- Save As confirmation/collision rules;
- preservation checks;
- preservation of editorial target/payload/relationships as one semantic correction;
- final Acrobat and InDesign round trips through production Save and Save As, repeating the earlier disposable-export gates.

### Primary acceptance
AT-DOC-11/12, AT-SAVE-01..05, AT-ANN-12, AT-EDIT-01..04, AT-ACROBAT-01..09 and AT-INDESIGN-01..04.

### Stop gate
This is a high-risk gate. Do not proceed on the basis of “PyMuPDF can reopen it” or Acrobat recognition alone; manual current-Acrobat and InDesign import/`Accept` gates plus failure-injection save tests must pass using the production persistence path.

---

## M15.1 — External annotation editing & Acrobat round-trip

### Goal
Enable interoperable editing of imported/external annotations only when their
round-trip is demonstrably lossless.

### In scope
- assess external FreeText, FreeTextCallout, Ink, Highlight/common markup and
  Sticky Note profiles;
- assess Delete Text, Insert Text and Replace Text editorial corrections where
  their external representation can be preserved safely;
- evaluate per-type/profile capability for move, resize, text edit, style edit,
  color/opacity/border changes and Callout anchor/leader changes;
- enable editing only when the complete relevant PDF representation can be
  preserved without loss: structure, `/AP`, `/RC`, `/DA`, `/RD`, `/CL`, `/IT`,
  Unicode, metadata and relevant relationships;
- prove the Acrobat → app → modify → Save → Acrobat round-trip for every
  enabled profile, covering visual fidelity, content, geometry, style,
  metadata/relationships and absence of information loss.

### Read-only policy
Recognized subtype alone never authorizes external editing. An annotation or
profile that is not proven lossless remains read-only, while remaining deletable
when M12 can prove that its logical deletion is safe.

### Scope boundary
Do not anticipate this work in M12–M15. M15 remains the production Save/Save As
and base round-trip milestone; M15.1 extends that work specifically to editing
external annotations.

### Primary acceptance
New focused external-editing round-trip cases, plus the applicable preservation,
Acrobat and Save/Save As acceptance gates from M15.

### Stop gate
Do not enable a capability on an external profile until the corresponding
Acrobat round-trip proves lossless preservation. PyMuPDF reopening alone is not
evidence of interoperability.

---

## M16 — Multi-document stress and resource hardening

### Goal
Prove the architecture remains light and isolated under realistic simultaneous use.

### In scope
- several open PDFs;
- interleaved render/search/mutation responses, including editorial commands and their logical component state;
- active/inactive priority behavior;
- worker crash/close during load;
- global raster/in-flight limits across tabs;
- duplicate-path and Save As collision regression;
- leak/resource cleanup investigation.

### Primary acceptance
AT-DOC-05..12, AT-PERF-07..13, AT-EDIT-04 and relevant save/dirty regressions.

---

## M17 — Minimal UI polish and Windows packaging

### Goal
Deliver the intended sparse personal desktop application without adding scope.

### In scope
- final spacing/icons/keyboard focus/accessibility basics;
- compact contextual color controls and the minimal seven-tool creation surface;
- robust error messages;
- Windows executable/package strategy;
- clean startup/shutdown;
- final full test/release checklist.

### Out of scope
Any new product feature, settings system, telemetry, updater, cloud integration or “nice to have” annotation tools.

### Exit gate
`ACCEPTANCE_TESTS.md` v1 checklist complete, including separate manual Acrobat and InDesign gates and a recorded representative performance run.

### M17A — UI/UX consolidation: COMPLETE

- Floating Pen / TextBox / Callout palette with graphite contextual property capsules,
  icon-only annotation controls and role-specific colour controls.
- Empty TextBox/Callout content, one-shot TextBox/Callout and native PDF
  Highlight/Delete/Replace actions, plus the context-menu Insert Text flow.
- Neutral single-click caret, canonical drag selection and double-click word
  selection; reduced resize hit zones and TextBox/Callout vertical auto-grow.
- Persistent red-default Pen, Ctrl+left-drag transient pan, compact page spacing,
  and consolidated File / Modifica / Visualizza chrome with real document tabs.
  Layout and zoom live under Visualizza; the former permanent toolbar is removed.
- Manual UX QA and the final full suite passed. The only intentional skip is the
  historical rejected custom-Callout AP spike. No worker, save or PDF architecture
  regression was introduced.


### M17B-B — First portable Windows build: COMPLETE

- PyInstaller one-folder; build-only PyInstaller 6.22.3 / hooks-contrib 2026.8 pins.
- Early frozen multiprocessing launcher, sanitized PATH/environment and native
  provenance gate; one shared Console/Windowed spec with bounded Qt plugin collection.
- fuPDF branding/icon/version metadata, physical fonts/licenses and verified
  PyMuPDF native binaries; LocalAppData windowed logs and native Windows pickers.
- User-confirmed Windows 10 Pro build 19045: sanitized probe, Console and Windowed
  PASS; multi-document/render/search/layout/zoom/annotation flow PASS; Save As,
  nested frozen validator and reopening PASS; zero processes/orphans after shutdown.
- Full pytest suite PASS as reported by the user; only the known intentional
  historical custom-Callout AP spike skipped. Not rerun during closeout.
- Evidence and reproducible commands: `tests/manual/windows_packaging.md`.

### M17B-C — COMPLETE WITH RECORDED LIMITATIONS

- Clean Hyper-V Windows 11 26H2 x64 build 26300.9457: portable Windowed build,
  no installed Python/PySide6/PyMuPDF/project fonts/developer environment,
  offline execution, spaces/Unicode/non-default path and arbitrary working
  directory PASS.
- Full 100% workflow PASS: launch/branding/native dialogs, multiple documents,
  render/scroll/search/zoom/layouts, all seven tools, dirty state, Save As,
  frozen nested validator, reopen, logging, source preservation and zero orphan
  processes.
- 125% and 150% DPI visual checks plus representative Open → annotate → Save As
  → close → reopen PASS. 200% and mixed-monitor DPI are explicitly NOT RUN.
- Formal three-run packaged/development comparison NOT RUN. A slower Save As on
  a different substantially longer PDF at 150% completed successfully and is
  retained only as an informal observation, not a DPI failure or comparison.
- Windows 10 Pro 22H2/build 19045 remains compatibility-tested/known working
  through M17B-B; Windows 11 remains the normative target.
- Evidence: `tests/manual/windows_release_qualification.md`.

At M17 closeout, AT-ACROBAT-01..09 and AT-INDESIGN-01..04 remained pending.
See the later interoperability reports for subsequent evidence. The public
distribution plan is tracked in M22.

## M21.2 — Offline review snapshot and batch preparation

Capture the current revision in its existing PDF worker. Prepare bounded
extracts from an immutable snapshot and keep the physical target/context map.
The exit checks are snapshot fidelity, complete target coverage and measured
same-worker delays (see AT-DOC-04, AT-SAVE-02 and AT-PERF-05/10). API transport,
concurrent scheduling, review application and GUI are later milestones.

## M21.2a — Explicit review extract lifetime

Keep independently releasable extracts available from the same snapshot. Check
two overlapping readers, cleanup on release or close, and rollback of failed
materialization. Keep the M21.2 worker ordering and extraction policy.

## M21.3 — Review scheduling, transport and results

Run explicitly started post-v1 analysis in one application scheduler with at
most two HTTPS attempts, RPM/TPM admission, bounded retries and atomic batch
results. Preserve M20's aggregate and report complete page coverage and
selective retry on the same snapshot. The exit checks use an injected transport,
controlled time, simulated persistence failures and the Save As barrier.
Application of results and the interactive workflow follow separately.

## M21.4 — Deferred application in the open document

After the analysis barrier, localize on the retained snapshot, reconfirm on
the live document and submit one native correction at a time through A-06.
Record per-proposal outcomes and reconcile uncertain intents by `/NM`. Check
AT-CMD-01 and the automated targeting, persistence and history portions of
AT-EDIT-01..04 with simulated analysis and a real PDF worker. The interactive
review controls and the manual Adobe gates are separate.

## M21.5 — Review window and Windows credentials

Open a non-modal review window from File with the current document bound at
opening. Expose profile, physical page range, context, Windows credential
management, measured progress and selective retry. Use the M21.4 application
path and confirm interruption before closing an active document. Test the
Qt lifecycle offline with a simulated transport and credential storage.
The manual development and Adobe procedure is in `M21_5_COLLAUDO.md`.

## M21.5a — Review monitor controls and Sticky Note display

Allow the monitor to minimize independently, keep the physical page range
ordered, and show newly created native Sticky Notes through the existing M18
overlay and reader. Exercise live application, margin hit testing, rotation,
Save As and reopening. Reuse the existing test PDF for the manual check.

## M21.5b — Model selection

Offer GPT-6.1 Sol and GPT-6.1 Terra with medium reasoning in the review
window. Default to Terra and retain the selected model for every
attempt and selective retry of the job. Verify pricing and model-specific
admission with simulated Responses calls.

## M22 — Open-source publication preparation

M22.1 audited the source and Windows bundle. M22.2 replaced private test
material with synthetic fixtures and documented the remaining Adobe checks.
M22.3 prepares the license, third-party notices and public documentation.
M22.3a adds the public Acrobat Reader reference. In M22.3b the project owner
approves GNU AGPLv3 and authorizes distribution of the branding. A later
milestone will create the separate public GitHub repository and qualify the
portable ZIP, including corresponding source, required notices and private
vulnerability reporting.

## M23.1 — Existing native Line annotations

Recognize, select, delete and rigidly drag native `/Line` annotations, including
externally authored ones. Reuse external inventory/capabilities, A-06 commands,
local gesture previews, exact native undo/redo and production Save/Save As.
Expose endpoints/style/metadata in the existing sidebar detail. Preserve `/AP`
and every native key except translated `/L`, `/Rect` and modification time.

No Line creation, resize, rotation or independent endpoint edit; no changes to
release version, stable Windows bundle, review APIs or other creation tools.
Run only targeted tests and `git diff --check` for this task, per explicit user
instruction. Primary acceptance: AT-LINE-01..04, relevant AT-CMD-01,
AT-ANN-10..12, AT-COORD-01/02 and AT-SAVE-01/02 portions. Stop after the report;
manual Acrobat round-trip evidence must not be inferred from internal tests.


## M23.2 — Highlight colors

Add five compact contextual Highlight presets (yellow default, green, light
blue, pink, purple), retained for subsequent selections in the document session.
Recolor selected app/external native Highlights through A-06, preserving native
quads, geometry, opacity and all unrelated metadata. Exact native history and
production Save/Save As remain authoritative. Custom colors are shown without
normalization; locked/unsafe profiles stay read-only. No changes to Ink/Line,
review APIs, release version or Windows bundle.

Primary acceptance: AT-HLC-01..04, AT-ANN-05/06/10..12, AT-CMD-01 and relevant
AT-SAVE-01/02 portions. Only targeted tests and git diff --check are run per
explicit instruction. Manual Acrobat round-trip is NOT RUN until recorded by
the owner; implementation is authorized independently of that manual gate.

## M24.1b — Native linear text export

Replace M24 paragraph reconstruction with native per-page sort=False text via
base_textpage. Export only pages/page/text, preserving internal spaces and
empty physical pages, replacing CR/LF with spaces. Remove obsolete paragraph
DTOs and batch infrastructure; retain existing worker/IPC/revision and atomic
background export. M24.2 can consume pages and reuse multimodal localization.
Target AT-TEXT-01..06; only targeted tests and git diff --check. No full suite,
API calls, build, commit or push.

## M24.1c — Deterministic line-end joining

Add only M24 alphabetic hyphen/line-break normalization before flattening.
Keep native sort=False extraction, JSON and multimodal localization unchanged.
Target AT-TEXT-07 and relevant AT-TEXT-01..06 regressions. Audit the two local
proofs, compounds, numeric/operator boundaries and C++ listings. Only targeted
tests and git diff --check; no full suite, APIs, build, commit or push.

## M24.1d — Conservative paragraph boundaries

On a new branch from main, classify existing native line breaks with transient
layout evidence and relative typography thresholds. Keep native sort=False,
minimal page/text JSON and multimodal localization. Preserve confident LF,
including terminal LF only with evidence; prefer merging ambiguous text.
No paragraph objects, segmentation, geometric ordering, batching or M24.2.
Target AT-TEXT-08 and relevant M24 regressions. Only targeted tests and
 git diff --check; no full suite, APIs, build, commit or push in this phase.

M24.1d refinement keeps alignment estimation conservative while removing word
and width minima from justified endings. Use robust margin dispersion and
local reference support. Check prova.pdf qualitatively and quantitatively,
plus existing M24 regressions; no commit/push until the owner's next review.

## M24.2 — Offline paragraph reconstruction and text batching

Consume the unchanged M24.1d minimal JSON in an independent pure-text domain
component. Only LF closes a paragraph; preserve cross-page continuations and
exact source offsets with explicitly synthetic join spaces. Keep internal
mapping separate from minimal batch previews and share paragraph objects in
memory. Greedily pack whole consecutive paragraphs at a configurable 12,000
content-character threshold, with oversized standalone batches.
Provide a small offline development command and coverage report; inspect the
refined prova.pdf JSON when available. Target AT-TEXT-09 with relevant
AT-TEXT-03/04/07/08 regressions. Only targeted tests and git diff --check; no
full suite, API, build, commit, push or next milestone. Preserve pre-existing
uncommitted M24.1d work while creating codex/m24-2-text-batching from main.

## M25.1 — Canonical document IR

Prerequisite: consolidated M24.1d/M24.2 and spacing correction on clean main.
Introduce a destination-independent immutable domain contract, M24 adapter,
body review projection reusing build_batches, deterministic versioned diagnostic
JSON and offline CLI. Represent structural blocks, formatting facts, notes and
links without recognizing them. Keep normalized provenance distinct from
unavailable native glyph geometry and transformation history. Target
AT-IR-01..04 and local M24 regressions. No M24 rewrite, UI, DOCX, AI, annotation
or multimodal pipeline changes. No dependency/full suite/build/API/commit/push.
M25.2 must address native evidence and note/reference recognition separately;
note inclusion in review batches is deferred to M25.3. Neither is started here.

## M25.2a — Structural note candidate diagnostics

Start from consolidated M25.1 main 230563e on codex/m25-2a-note-detection.
Reuse content-only native extraction and typography in a worker adapter; keep
the deterministic detector in a pure domain. Export offline JSON hypotheses
for footnotes/endnotes/references with exact source contracts, independent
identification/link states, duplicate-label handling and explicit ambiguities.
Target AT-NOTE-01..05 and necessary local M24/M25.1 regressions. Generate
controlled PDFs plus diagnostics and inspect available local real PDFs without
copying them. Keep M24, DocumentIR, multimodal review and annotations unchanged.
Only targeted tests and git diff --check; no full suite/build/API/commit/push.
Describe M25.2b separation, offset ledger and IR population alternatives in the
report only. Do not start M25.2b or M25.3.

## M25.2a.1 — Note integrity, boundaries and continuity

On the existing unmerged codex/m25-2a-note-detection branch, extend the current
detector with contextual note content reconstruction, multiparagraph/list
hypotheses and conservative physical continuation under one logical identity.
Expose independent content integrity and explicitly managed diagnostic versions.
Target AT-NCONT-01..05 and the original 29 fixtures. Preserve the sealed real
ground truth and baseline; recheck all 264 pages plus a predetermined additional
visual sample. No M24/DocumentIR/multimodal/Unicode repair, new dependencies,
full suite/build/release/commit/merge/push or next milestone. Deliver
M25_2A_1_REPORT.md and propose M25.2a.2 only; do not start it or M25.2b.

## M25.2a.2 — Reliable editorial note recognition and reference links

Explicitly requested follow-up on codex/m25-2a-note-detection. Target
AT-NLINK-01..04: convergent numeric/date/legal markers, bibliographic-note
certainty, short native context and conservative repeated/ambiguous links.
Freeze M25.2a.1 content reconstruction, M24, DocumentIR and multimodal review.
Preserve the original GT as development regression; select/annotate other local
editorial pages before predictions and reserve final unused cases. Keep all
45 prior fixtures and add at least twelve controlled cases. Deliver
M25_2A_2_REPORT.md; targeted tests/diff check only. No full suite, build, release,
commit, merge, push, branch consolidation or M25.2b without a new explicit task.

## M25.2a — Authorized consolidation

The separate consolidation task of 2026-11-26 authorizes committing M25.2a,
M25.2a.1 and M25.2a.2, integrating into main (prefer fast-forward), and an ordinary
push to origin after targeted checks and explicit file-list verification.
Preserve the four milestone/validation reports; exclude real PDFs, ground truth,
temporary diagnostics, renders and laboratory artifacts. No full suite, build,
release, tag or M25.2b. Stop on nontrivial divergence/conflicts.

Consolidation changes no activation policy: deterministic offline diagnostics
only, no automatic M24 note exclusion, DocumentIR population, AI/multimodal
integration, annotation mutation or DOCX conversion. The 20/20 result concerns
the development sample, not universal reliability. Residual false candidates,
unresolved links and Unicode/geometric limits remain documented in M25_2A_2_REPORT.md;
recognizable candidates are hypotheses, never automatically certain notes.

## M25.2b.1 — Non-destructive native note projection

Explicit task on codex/m25-2b1-note-projection from clean updated main 1518c9d.
Target AT-NPROJ-01..06: pure original/structured views over existing native DTOs,
conservative order-independent admission, exclusive ranges, semantic markers
kept in the residual and formally checked exact reconstruction. Versioned
offline diagnostic only. Recheck the 63 old fixtures and sealed real documents,
including 53/56/74, the p172 false start, figures, partial/unresolved notes and
negative pages. Preserve M24, DocumentIR, AI/multimodal behavior and source PDFs.
Deliver M25_2B_1_REPORT.md with the future native-to-normalized ledger contract
only; do not implement it. No app activation, M25.2b.2/.3, full suite, build,
release, new dependency, commit, merge or push. Run targeted local tests/diff check.

## M25.2b.2a — M24 normalization ledger and native provenance

Continue on codex/m25-2b1-note-projection, preserving uncommitted M25.2b.1.
Target AT-NLEDGER-01..06: seal pre-change baseline; instrument actual M24.1d/
M24.2 transformations with optional compact interval relations and a formal
validator. Default and enabled outputs/DTOs/batches must match the baseline.
Verify the native offset contract explicitly, compose provenance to real M24
paragraph IDs, and keep batches sharing those paragraphs. Distinguish unknown
native history, synthetic insertions, deletions and reconstruction exclusions.
Measure activation cost and retain small explicit diagnostics only. Check local
M24 proofs including available prova.pdf, DocumentIR and M25.2b.1 regressions.
Deliver M25_2B_2A_REPORT.md with the proposed next-stage contract only. No
admission-policy change, note exclusion, IR note population, AI/UI/annotation
change, new normalization rule, M25.2b.2b/.3, full suite/build/release/commit/merge/push.

## M25.2b.2b — Explicit M24 reconstruction with non-destructive note separation

Continue on codex/m25-2b1-note-projection and preserve both uncommitted stages.
Target AT-NSEP-01..06: seal ordinary baselines, verify native source contracts,
select B1 residual ownership before existing normalization, preserve rejected
candidates/references, and record structural boundary/separator policy in a
complete ledger. Reuse M24 reconstruction/batching; prove native note/body
disjointness, complete accounting and exact reference positions where possible.
Conservatively split uncertain new adjacencies; preserve supported multipage
body flow and logical note segments. Supply compact explicit offline diagnostics,
20+ integration cases, full development and available real corpus regressions,
ordinary M24/IR comparison and separate time/memory measurements.
Deliver M25_2B_2B_REPORT.md with a proposed M25.2b.3 contract only. No default
activation, admission-policy change, IR note population, AI/UI/annotation change,
Unicode repair, new dependency, full suite/build/release/commit/merge/push.

## M25.2b.3 — Notes and references in explicit editorial DocumentIR

Continue on codex/m25-2b1-note-projection, preserving all uncommitted B1/B2a/B2b.
Target AT-NIR-01..06: seal ordinary IR baseline, inspect/reuse M25.1 contracts,
choose a compatible explicit wrapper/extension, bind extraction identity and
projected provenance, and populate actual body, admitted logical notes and
references. Preserve existing note paragraphs/lists/segments, excluded candidates,
uncertainties and independent physical/logical order. Validate reciprocal links
without forcing unknown positions or certifying automatic decisions.
Add versioned compact offline diagnostics, synthetic cases, five full-document
regressions, a preselected visual paragraph assessment and incremental IR resource
measurements. Deliver M25_2B_3_REPORT.md, assessing remaining quality/maturity for
later consolidation. No recognizer/admission/boundary/M24 changes, automatic app/
AI/multimodal/UI/IPC activation, PDF mutation, DOCX, general optimization, new
dependency, full suite/build/release/commit/merge/push. Do not consolidate.

## M25.2b.4a — Reliable note delimitation and editorial completeness

Continue on the same branch and preserve uncommitted B1/B2a/B2b/B3. Target
AT-NBOUND-01..06: diagnose truncated notes 20/27 at their native recognition/
grouping source; seal baselines/new manual GT and separate frozen final controls.
Refine only responsible note boundaries using convergent generic evidence,
preserve genuine starts/body ownership and mark unresolved editorial tails
conservatively. Propagate through existing projection/ledger/editorial IR with
versioned evidence/policy and explicit line-level diagnostics. Recheck GT20,
53/56/74/150, false a, essays/technical negatives and all pertinent prior tests.
Report changed admission counts, actual completion, independent controls and
remaining limits in M25_2B_4A_REPORT.md. No general M24/caption/paragraph repair,
automatic app/AI/multimodal/UI/IPC activation, PDF mutation, DOCX, new dependency,
full suite/build/release/commit/merge/push or consolidation. Do not start B4b.

## M26 — Lightweight textual review

Start after the separately authorized local consolidation of M25.2b.1–4a and
the textual review audit on the current branch. Paragraph work considered for
M25.2b.4b moves to M26.2b. Each phase requires its own explicit task.

### M26.1 — Selective geometry acquisition

Promote audit prototype D to a reusable offline component and retain full
acquisition for comparison and fallback. Reuse 4a, B1, B2b and the existing
ledger. Target AT-SEL-01..04 and pertinent M25 regressions. Compare the sealed
audit corpus and available additional controls. Measure recognition and the
end-to-end path to separated paragraphs and ledger. Deliver M26_1_REPORT.md
with targeted tests and diff check. Leave M26.1 work uncommitted.

### M26.2a — Editorial handling of uncertain notes

Consolidate M26.1 locally before changes. Target AT-UNC-01..04. Keep note
identification, interval ownership and reference certainty independent.
Separate bounded unlinked notes and verified prefixes of incomplete notes.
Keep competing and uncertain intervals traceable in residual input.
Validate on the seven M26.1 PDFs with sealed ranges and visual review, then
repeat end-to-end measurements. Deliver M26_2A_REPORT.md and leave M26.2a
changes uncommitted.

### M26.2b — Paragraph reconstruction and reading order

Consolidate M26.2a locally before editing. Target AT-LAYOUTTEXT-01..04.
Seal the seven-PDF baseline and manually annotated development and reserved
cases. Offer explicit offline editorial boundaries and supported local moves
with B2b and the ledger. Preserve M26.2a note decisions, selective acquisition,
historical callers and the existing normalizer. Record visual results, parity,
provenance and performance in M26_2B_REPORT.md. Leave M26.2b uncommitted.

### M26.3 — Essential editorial classification

Complete the narrow visual M26.2b gate before local consolidation. Target
AT-ROLE-01..04. Add an explicit offline role view over the unchanged layout
and M26.2a note ownership. Seal before classification, compare the seven
PDFs and measure layout plus classification. Leave M26.3 uncommitted.

### M26.4 — Minimal JSON and batches

Consolidate M26.3 locally before editing. Target AT-BATCH-01..04. Build the
minimal UTF-8 JSON from the M26.3 views and keep provenance in the local
manifest and ledger. Compare both acquisition modes and M24 sizes on the
seven PDFs. Deliver M26_4_REPORT.md and leave M26.4 uncommitted.

### M26.4a — Editorial cohesion and self-contained payloads

Consolidate M26.4 locally. Target AT-COHESION-01..03. Fix evidenced prose
tails, local section boundaries and sparse folios. Keep each batch closed
over its note references and run the reduced budgets as well as the seven-PDF
comparison. Deliver M26_4A_REPORT.md and leave M26.4a uncommitted.

### M26.4b — Final text normalization

Consolidate M26.4a locally. Target AT-NORMREAD-01..03. Seal the seven-PDF
census, trace final text normalization over existing ownership, and verify
historical paths and both acquisition modes. Deliver M26_4B_REPORT.md and
leave M26.4b uncommitted.

### M26.5 — Rigorous correction localization

Consolidate M26.4b locally. Target AT-LOC-01..03. Resolve the exact sent item
through the existing ledger and on-demand geometry. Keep ambiguous,
stale, artifact and unrepresentable proposals explicit. Deliver the offline
validation and M26_5_REPORT.md. Leave M26.5 uncommitted.

### M26.6 — Application integration

#### M26.6a — Simulated native annotations

Consolidate M26.5 locally. Target AT-TEXTAPP-01..04. Integrate simulated
replies through the review scheduler, owning PDF worker and native annotation
services. Replay the 22 sealed cases and deliver diagnostic PDFs and
M26_6A_REPORT.md. Consolidated locally as `ac5f850` before M26.6b.

#### M26.6b — Production textual route

Connect the validated route to the existing review dialog and provider.
Target AT-TEXTPROD-01..04. Deliver `M26_6B_REPORT.md` and a screenshot.
The user starts the first paid review. Repeat the applicable manual
interoperability gates before making compatibility claims.

## M27 — Deterministic Unicode evidence for textual review

### M27.1 — Offline audit and prototype

Consolidate M26.6b locally and record the two completed provider jobs.
Audit the seven M26 PDFs and Testoa. Establish the source glyph identity,
compare embedded and optional local font evidence, and measure the selective
path. Target AT-UNICODE-01–04. Keep the prototype and fixtures under
`tmp/m27_1/` and deliver `M27_1_REPORT.md`. Leave the audit uncommitted.

### M27.2 — Unicode resolver in textual review

Consolidate M27.1 separately. Integrate bounded binding and embedded-font
recovery into the review snapshot, then project verified readings through
the ledger before editorial normalization. Add the optional local
proposal archive. Target AT-UNICODE-05–09 and repeat relevant textual
application tests using simulated replies. Preserve native streams and
whole-glyph geometry. Deliver `M27_2_REPORT.md`, leave the implementation
uncommitted, and keep paid review and Adobe checks separate.

### M27.3 — Textual application conflict replay

Consolidate M27.2 and replay the archived Testoa proposals. Target
AT-TEXTAPP-05. Correct false native conflicts only when the live range
proof supports the distinction. Deliver the report and saved replay.

### M28.1 — Interface polish

After local consolidation of M27.3, simplify the review descriptions, scope
resize cursors to their hit regions and align the annotation dock's visible
separator with its drag area. Target AT-UI-POLISH-01–03 with focused Qt
tests and record native manual checks separately in `M28_1_REPORT.md`.
Leave M28.1 uncommitted. Bidirectional annotation/sidebar synchronization
requires a separate M28.2 task.

### M28.2 — Annotation handles and bidirectional sidebar selection

Consolidate M28.1 locally. Align FreeText and Callout resize hit testing
with the cursor and keep the canonical corner through page transforms.
Synchronize logical selection in both directions. A PDF click expands and
reveals its card in the visible sidebar. Target AT-UI-POLISH-04 and
AT-SIDE-05 at 100% and 150% Qt scaling. Deliver `M28_2_REPORT.md` and leave
M28.2 uncommitted.

M28.2 was consolidated locally as `1204e64` after the user confirmed the
manual Windows checks for resize handles and annotation card synchronization.

### M29.1 — Feature freeze regression pass

Check the reported suite failures in PDF process isolation, M24
dehyphenation and M28.1 review copy. Preserve AT-TEXT-07/08 and exercise
AT-TEXTPROD-01/02 with simulated responses. Run the engine-free and direct
PDF engine tests in separate pytest processes and verify their combined
collection against ordinary discovery. The user ran the complete suite
with `tests.run_suite` after the isolation fix and confirmed PASS with only
the expected historical Callout spike skip. See `M29_1_REPORT.md`.

### M30.1 — Windows x64 release candidate v0.19.0

The user authorized packaging after M29.1 and the targeted test portability
checks. Further M29.2 checks are deferred. Target AT-RC-01 through AT-RC-04.
Reuse the v0.18.0 Windows procedure with a separate local source snapshot and
the system Visual C++ runtime. Produce the portable and source ZIPs, hashes and
`M30_1_REPORT.md`. Run focused checks on the candidate without starting a paid
review or repeating the full suite. Manual qualification of this build and
release publication remain separate steps.

The user confirmed the manual smoke test of the exact M30.1 Windows x64
candidate and authorized publication. The existing `/PageMode` save
limitation is recorded as non-blocking. M29.2 and unperformed checks remain
deferred.

### M30.2 — Publish v0.19.0

M30 is complete. The v0.19.0 stable release uses the exact Windows binary
tested in M30.1. The source ZIP matches the tagged commit. The local
stable installation was updated and the previous version was retained as
a recoverable backup. See `M30_2_REPORT.md` for the published assets,
verification results and deferred checks.

### M31.1 — Multimodal localization

Replay the archived schoolbook review offline and verify the seven missed text
references while preserving prior geometry and page content. AT-MM-01/02
passed. The independent check confirmed all 46 annotations and preservation of
the previous geometry and original content. Slight overlap of rationale icons
on printed page 257 is a non-blocking visual defect. See `M31_1_REPORT.md`.

### M31.2 — Retire desktop structured text export

Remove the File action, export dialog and Qt controller. Keep native
extraction, diagnostic JSON, editorial representations and both review routes.
Target AT-EXPORT-01/02 with focused offline checks. See `M31_2_REPORT.md`.

### M32 — Divisione ed estrazione delle pagine PDF (completata)

M32.1 ha completato il motore post-v1 DERIVE-01 nel worker. AT-DERIVE-01–04
PASS. Prima del consolidamento, la verifica indipendente dei quattro derivati
ha confermato i 46 interventi nelle tre parti e i 20 nell’estratto, con le
relative motivazioni. Vedere `M32_1_REPORT.md`.

M32.2 completa DERIVE-02 e M32.2a chiude le correzioni emerse dal collaudo.
AT-DERIVE-05–11 PASS. L’utente ha confermato su Windows divisione, estrazione
e scorrimento delle miniature. M32.3 è accorpata alle verifiche integrate
già registrate. Le verifiche Adobe Acrobat e InDesign sui derivati sono
NOT RUN. Vedere `M32_2_REPORT.md` e `M32_2A_REPORT.md`.

### M33 — Rifinitura estetica dell'interfaccia

M33.1 completata. Il collaudo manuale della nuova interfaccia Windows ha
avuto esito positivo secondo conferma dell’utente. Il consolidamento include
allineamento del marchio, superficie uniforme e conferme Qt in italiano.
Vedere AT-M33.1-01–02 e `M33_1_REPORT.md`.

M33.2 completata. L’utente ha confermato il superamento del collaudo manuale
delle undici icone. Vedere AT-M33.2-01 e `M33_2_REPORT.md`.

M33.3 è consolidata nel commit `53563d1`. L'utente ha confermato il
collaudo manuale Windows della schermata iniziale. I test di trascinamento
con eventi sintetici e le tre scale Qt sono in `M33_3_REPORT.md`.

### M34 — Collaudo, packaging e release v0.20.0

**M34.1/M34.1a.** Suite completa comunicata dall'utente: 1701 passati,
1 fallito, 1 skip storico previsto. Il commit `6518413` corregge la sola
fixture di polling. Sono passati 31 test mirati dopo la correzione. Vedere
`M34_1_REPORT.md`.

**M34.2.** Candidata Windows x64 portabile e Windowed, con la procedura
M30.1 e CRT Microsoft di sistema. Target AT-M34.2-01–04. La suite
completa resta quella registrata in M34.1. Percorso, hash e collaudi
della candidata sono registrati in `M34_2_REPORT.md`.
La build locale in `dist/windows/v0.20.0-rc/` ha superato la verifica
del bundle e lo smoke test dell'EXE con la limitazione sui selettori
nativi Windows descritta nel report. L'utente ha confermato il
superamento del collaudo manuale della candidata.

**M34.3 completata.** GitHub espone v0.20.0 come ultima release stabile.
Lo ZIP binario coincide con la candidata collaudata. Verificati i download
pubblici e la corrispondenza del sorgente del tag. L'installazione stabile
locale è aggiornata, con backup v0.19.0 verificato. Vedere
`M34_3_REPORT.md`.

### M35.1 — Politica permissiva di divisione ed estrazione PDF

Aggiorna DERIVE-01 e l’avviso di DERIVE-02 con AT-DERIVE-12–14 e le
regressioni M32. Privilegia pagine, risorse di stampa e annotazioni
native. Proietta o rimuove le strutture accessorie. Conserva la
transazione sullo snapshot e segnala le trasformazioni non verificabili.
Collaudo manuale superato, come confermato dall’utente in M35.2.
Le prove separate in Adobe Acrobat e InDesign restano NOT RUN.
Vedere `M35_1_REPORT.md`.

### M35.2 — Consolidamento e riferimenti GitHub

Aggiornati i riferimenti operativi e `origin` a
`Juan-DeDiosMartinez/fuPDF`. Corpus privato disponibile e isolamento
del runner verificato. L’utente ha confermato il superamento della suite
completa eseguita in modalità strict. Vedere `M35_2_REPORT.md`.

### M35.4 — Candidata locale Windows x64 v0.20.1

Preparare la candidata portabile Windowed con CRT di sistema secondo
M34.2. La suite completa in modalità strict è già stata superata,
come confermato dall’utente. Il gate di questa fase è statico.
Le verifiche statiche sono superate. L’utente ha confermato il collaudo
funzionale della candidata e autorizzato M35.5. Vedere `M35_4_REPORT.md`.

### M35.5 — Pubblicazione stabile v0.20.1

Pubblicata v0.20.1 come ultima release stabile. Verificati i cinque
download e aggiornato lo stabile con backup integro della v0.20.0.
Il collaudo runtime dell’installazione stabile spetta all’utente.
Vedere `M35_5_REPORT.md`.
