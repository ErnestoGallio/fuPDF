# Personal PDF Annotator — Acceptance Tests

**Status:** release gate for v1  
**Version:** 0.5\
**Date:** 2026-09-01

## 1. Test philosophy

A milestone is not complete because the UI "looks right". It is complete when its relevant acceptance tests pass.

Automate what can be automated. Keep Adobe Acrobat interoperability and InDesign Import PDF Comments / Accept as separate explicit manual gates. No new test in this revision is implicitly passed by completed M0–M2 evidence; their historical scope and criteria are unchanged.

Record for manual performance runs:

- application build/commit;
- Windows version;
- CPU/RAM;
- PDF filename or fixture id;
- page count;
- file size;
- whether PDF is image-heavy or text-heavy.

---

## 2. Required fixtures

Create deterministic local test PDFs under `tests/fixtures/` or generate them during tests.

Minimum fixture set:

- `simple_text.pdf` — 5 pages, normal horizontal text;
- `simple_text_alt.pdf` — distinct 5-page text PDF used for multi-document isolation tests;
- `multiline_text.pdf` — paragraphs crossing multiple lines;
- `mixed_page_sizes.pdf` — A4 + landscape + differently sized pages;
- `rotated_pages.pdf` — pages rotated 90/180/270 degrees;
- `cropbox_offset.pdf` — CropBox not identical to MediaBox / non-trivial origin where feasible;
- `two_columns.pdf` — two-column text for selection/search behavior;
- `image_only.pdf` — scanned/image-only page with no text layer;
- `long_text_300p.pdf` — generated 300-page text PDF for virtualization/search/performance;
- `existing_annots.pdf` — includes app-like supported annotations, externally styled FreeText/callout variants, duplicate/missing `/NM` cases, and at least one unsupported annotation type;
- `incremental_save_ok.pdf` — normal PDF capable of incremental save;
- `damaged_or_repaired.pdf` — internal save-service fixture whose state prevents incremental save if reliably producible; it need not be accepted by normal UI open policy.
- `encrypted.pdf` — encrypted/protected fixture that v1 must reject.
- `large_page.pdf` — page large enough that a high zoom request would exceed the configured single-raster limit.
- `editorial_targets.pdf` — deterministic selectable text, repeated strings, multiline/two-column ranges and exact caret/range expectations; include rotated/CropBox variants for automated correction geometry checks and Unicode/plain-text payloads such as `caffè & tè <ok>`.
- `editorial_source.indd` + its exported `editorial_export.pdf` — manually prepared InDesign fixture pair, with recorded fonts/export settings, exact source text and expected edits. The source remains unchanged after export until the tested Accept action. A PyMuPDF-generated PDF cannot substitute for this pair in the InDesign gate.
- Acrobat-authored correction reference PDFs derived from the same export may be retained for encoding comparisons and a control import; these are distinct from app-generated samples and do not establish that our writer passes.

---

## 3. Document tests

### AT-DOC-01 — Open normal PDF

**Covers:** DOC-01

1. Launch app.
2. Open `simple_text.pdf`.
3. Verify page count.
4. Verify first page appears.

**Pass:** correct page count; no error; no full-document rasterization.

### AT-DOC-02 — Open long PDF lazily

**Covers:** DOC-01, PERF-01

1. Instrument render requests.
2. Open `long_text_300p.pdf`.

**Pass:** initial opening does not request/render all 300 page pixmaps. Only visible/nearby pages are requested.

### AT-DOC-03 — Unsupported/encrypted/corrupt file handling

**Covers:** DOC-01, error handling

Open representative unreadable/invalid/corrupt input and `encrypted.pdf`.

**Pass:** controlled concise error; application remains usable; no crash/hang.

### AT-DOC-04 — Dirty document-tab close prompt

**Covers:** DOC-04

1. Open two PDFs.
2. Create one annotation in the first document.
3. Close only the dirty document tab.

**Pass:** Save / Discard / Cancel prompt applies only to that document; the second tab remains open and unaffected; each branch behaves correctly.

### AT-DOC-05 — Multiple PDFs remain open

**Covers:** DOC-05

1. Open `simple_text.pdf`.
2. Open `simple_text_alt.pdf` without closing the first.
3. Switch repeatedly between both tabs.

**Pass:** both documents remain open; switching does not reopen/restart either document; each tab shows the correct PDF and page count.

### AT-DOC-06 — Independent per-document state

**Covers:** DOC-04, DOC-05

1. Open two PDFs.
2. In PDF A set a distinct page/zoom/layout, run a search and create an unsaved annotation.
3. In PDF B set different page/zoom/layout/search state and create a different unsaved annotation.
4. Switch between tabs.

**Pass:** each document restores its own reading position, zoom, layout, search/sidebar state, dirty state and annotation state; no state leaks between tabs.

### AT-DOC-07 — Independent undo/redo histories

**Covers:** DOC-05, ANN-06

1. Create annotation A in PDF A.
2. Create annotation B in PDF B.
3. Undo while PDF B is active.
4. Switch to PDF A.

**Pass:** only annotation B is undone; PDF A's history and annotation A are unchanged.

### AT-DOC-08 — Close one document releases only its resources

**Covers:** DOC-05

1. Open at least three PDFs.
2. Record their worker/session identifiers.
3. Close the middle tab.

**Pass:** only the closed document's worker terminates and its raster entries are released; remaining tabs/workers continue normally.

### AT-DOC-09 — Application close with multiple dirty documents

**Covers:** DOC-04, DOC-05

1. Open two PDFs and modify both.
2. Close the application.

**Pass:** the application provides a controlled Save / Discard / Cancel resolution for each dirty document and never silently discards either document's changes.

---

### AT-DOC-10 — Duplicate source activates existing tab

**Covers:** DOC-05

1. Open `simple_text.pdf`.
2. Attempt to open the same file again using the same and an equivalent/case-varied path where feasible on Windows.

**Pass:** no second writable session/worker is created; the existing tab is activated.

### AT-DOC-11 — Save As cannot target another open document

**Covers:** DOC-03, DOC-05

Open PDF A and PDF B, then attempt Save As from A to B's canonical path.

**Pass:** operation is rejected before writing; both sessions/files remain unchanged.

### AT-DOC-12 — External modification conflict

**Covers:** DOC-02

Open a fixture, then modify/replace its on-disk file externally in a controlled test before Save.

**Pass:** Save detects the signature/identity change and aborts without overwriting the external version; session remains dirty.

## 4. Annotation tests

### AT-ANN-01 — Ink creation and persistence

**Covers:** ANN-01, PDF-01

1. Open `simple_text.pdf`.
2. Select red pen.
3. Draw a curved stroke.
4. Save As.
5. Reopen saved PDF using PyMuPDF test code.

**Automated pass:** an Ink annotation exists on expected page with non-empty vertices and red-equivalent stroke color.

### AT-ANN-02 — Ink position and movement across transforms

**Covers:** ANN-01, ANN-05, PDF-01, PDF-03

1. Draw stroke at 100%.
2. With Pen off, select it and drag it to a new position; verify that mouse moves send no annotation IPC and mouse release sends exactly one typed mutation.
3. Repeat at 100%, 150%, 400% and 800%, rotations 0/90/180/270, non-trivial CropBox offsets, all three layouts and a right-hand double-layout page.
4. Drag beyond each page edge.
5. Export/reopen and compare the native annotation.

**Pass:** stroke remains anchored to identical page content with no zoom/layout/rotation/CropBox/DPR drift. Its path is translated by the canonical delta only; point count/topology, color, width, opacity, `annotation_id` and `/NM` remain unchanged. The path clamps as a whole at a page edge and remains on its original page. The real `/Ink` path is updated after reopen; base page content is unchanged, there is no flattening, and only successful release increments revision once. Esc, tab/close, stale/duplicate and worker-failure cases restore the prior confirmed geometry without a phantom revision.

### AT-ANN-03 — Text box creation

**Covers:** ANN-02

1. Drag a text box.
2. Enter `Testo di revisione`.
3. Choose pale-blue fill and red border.
4. Verify the editor immediately shows chosen fill, border, text color, Base-14 family and PDF-point size; confirm with `Ctrl+Enter`, then repeat by click/tool/tab auto-confirm.
5. Save/reopen.

**Automated pass:** FreeText annotation exists; plain user text, rectangle, independent fill and border colors, fixed font family and PDF-point size persist within tolerance through `/DA` and `/RC`. Auto-confirm emits one mutation only; `Esc` alone cancels; a rejected/overflow confirmation retains editable text and geometry. The implementation may use fixed internal escaped rich-text serialization, but no user rich-text semantics are introduced.

### AT-ANN-04 — Text box edit/move

**Covers:** ANN-02, ANN-05

1. Create text box.
2. Edit text.
3. Move and resize box; hold the new Qt geometry pending worker acknowledgement and verify no old-geometry flash.
4. Move the app-created box to a second page in every layout and rotation/CropBox fixture.
5. Save/reopen.

**Pass:** edited text and final geometry persist; sidebar updates. Same-document page transfer preserves `annotation_id`, `/NM`, text, style and one-revision lifecycle, leaving exactly one native FreeText on the destination page. Failure/stale transfer restores the original page/geometry without a phantom revision.

Overflow subcase: shrink the box until the fixed saved appearance cannot display all text.

**Pass:** confirmation/save of that edit is blocked with a concise overflow indication; no silently invisible text is committed.

### AT-ANN-05 — Single-line highlight

**Covers:** ANN-03

1. Highlight a known exact character range in one line, once left→right and once right→left.
2. Save/reopen.

**Automated pass:** Highlight annotation exists and uses quads corresponding to the same expected selected text range in both drag directions.

### AT-ANN-06 — Multi-line highlight

**Covers:** ANN-03

1. Highlight a known range crossing at least three lines in `multiline_text.pdf`.
2. In `two_columns.pdf`, select a known range whose endpoints both lie in the same column.
3. Attempt to drag outside the starting page before release.

**Pass:** line quads match the expected text; no large rectangular block spans margins; same-column selection does not pull text from the other column; selection remains confined to the starting page.

### AT-ANN-07 — Image-only page

**Covers:** ANN-03

Attempt highlight on `image_only.pdf`.

**Pass:** no fake text selection, no OCR, no crash; UI indicates/behaves as no selectable text.

### AT-ANN-08 — Callout creation

**Covers:** ANN-04

1. Place callout anchor near text.
2. Position text box away from anchor.
3. Enter `Verificare questo dato`.
4. Choose pale-yellow fill and blue border.
5. Save/reopen.

**Automated pass:** one FreeText annotation exists with native callout geometry/intent; plain user text and independent colors persist.

Overflow subcase: reduce the callout box until text cannot fit.

**Pass:** commit is blocked rather than silently clipping saved text.

### AT-ANN-09 — Callout edit/move anchor

**Covers:** ANN-04, ANN-05

Edit text, move box and move anchor.

**Pass:** final geometry persists after save/reopen and sidebar navigation targets it.

### AT-ANN-10 — Delete

**Covers:** ANN-05, ANN-07

For app-created Ink, Highlight, TextBox and Callout: select and delete.

**Pass:** removed visually, removed from sidebar, absent after save/reopen.

For an external annotation marked read-only: attempt Delete/move/edit.

**Pass:** destructive/edit operations are unavailable or rejected; annotation remains unchanged.

### AT-ANN-11 — Undo/redo

**Covers:** ANN-06, DOC-04

For each operation allowed by ANN-05 (create/delete; Ink move; TextBox move/resize/text/color; Callout box/anchor move/resize/text/color):

1. perform action and wait for worker confirmation;
2. undo and verify previous semantic state;
3. redo and verify action state;
4. save an intermediate revision;
5. perform a new mutation while/during a controlled delayed Save response.

**Pass:** commands remain per-document and ordered; saved revision is tracked correctly; an older Save response never clears dirty state for a newer mutation; view/search state is unchanged.

### AT-ANN-12 — Existing annotation preservation

**Covers:** ANN-07, PDF-04

1. Open `existing_annots.pdf` containing externally styled supported and unsupported annotations.
2. Record type, text, geometry, `/NM` where present, colors/appearance-relevant fields and a rendered/semantic preservation baseline for untouched annotations.
3. Add one new app annotation.
4. Save As.
5. Reopen and compare.

**Pass:** untouched external annotations remain materially equivalent and are not normalized merely by opening/saving. External annotations that cannot be represented losslessly are read-only; missing/duplicate `/NM` does not cause identity collisions.

### AT-LINE-01 — Existing native Line recognition and selection (M23.1)

Use synthetic horizontal, vertical, diagonal and reversed `/Line` annotations,
with native endpoints, thin/dashed strokes, line endings, metadata and optional
popups; include missing AP, rotations 0/90/180/270 and nonzero CropBox offsets.
Verify separate Line inventory/sidebar entries and read-only properties, exact
native appearance coverage, and segment hit testing with screen-pixel tolerance.
Clicks inside an empty diagonal bounding area must not select the Line. Ink
and page-content lines remain distinct. No creation/endpoint/resize tools.

### AT-LINE-02 — Native delete/history/persistence (M23.1)

Delete through the ordinary selected-annotation command. Verify removal from
viewer/inventory/sidebar and PDF, including an owned Popup. Undo/redo must
restore/remove the exact graph, including after Save As followed by Save.
Unsafe incoming relationships remain protected by the existing graph policy.

### AT-LINE-03 — Rigid drag/history/preservation (M23.1)

At 100/150/400/800%, all rotations and all layouts, drag a selected Line. Mouse
moves send no mutation; release sends one external MOVE command/revision.
Both endpoints receive the same canonical delta: length and inclination are
unchanged. Save/Save As/reopen preserves native Line type, endpoints, style,
endings, author, metadata and original AP streams/resources. Only `/L`, `/Rect`
and `/M` may change. Undo/redo restores the exact native before/after state.
Esc, a return to the press position, stale/duplicate commands and injected
post-write failure leave no partial geometry or phantom successful history.

### AT-LINE-04 — Manual Acrobat round trip (M23.1)

NOT RUN until recorded with current Adobe Acrobat: author several Lines there
(thin, dashed, decorated, with comments), open/select/move/delete in fuPDF,
undo/redo, Save and Save As, reopen in both applications. Check endpoint
positions, line endings, comments/author, native editability and an untouched
Ink/editorial control. Automated PyMuPDF reopen is insufficient for this gate.

### AT-CMD-01 — Shared source-independent command/service path

**Covers:** ANN-11, architecture A-06

Verify the domain equivalents of CreateInk, CreateHighlight, CreateTextBox, CreateCallout, CreateDeleteText, CreateInsertText and CreateReplaceText, plus the permitted update/delete and undo/redo commands.

**Pass:** GUI events produce structured DTOs submitted through the same annotation service contract used by direct test callers. Commands depend on no QWidget/input event; UI code contains no PDF encoding logic. Worker routing, generation checks and per-document revision acknowledgement remain authoritative. Wrong-document/stale commands fail without mutations; a rejected command does not create successful history or falsely clear dirty state.

At the command foundation milestone, validate DTOs and dispatch with test doubles; exercise real persistence incrementally as each adapter is implemented. Direct test callers do not imply a production automation/AI API. The full v1 test covers all seven tools and must expose no bypass path.

### AT-EDIT-01 — Delete Text / Strikethrough persistence

**Covers:** ANN-08, ANN-11, PDF-01/03/04/05

1. Select a known exact character range in `editorial_targets.pdf`, in both drag directions.
2. Include multiline/same-column ranges, a repeated string at a different location, and rotated/CropBox cases with independent expected coordinates.
3. Commit through CreateDeleteText; compare confirmed preview quads and persisted target.
4. Save/reopen using the encoding established by the spike; compare original base text/content before and after.

**Automated pass:** a native StrikeOut comment targets exactly the expected ordered quads/range, not a drawn line or page-content edit. Native type, target geometry and deletion intent survive reopening; original PDF text is unchanged. This is necessary but insufficient for interoperability: AT-ACROBAT-06 and AT-INDESIGN-01 must also pass.

### AT-EDIT-02 — Insert Text persistence

**Covers:** ANN-09, ANN-11, PDF-03/04/05

1. Resolve known insertion boundaries between characters, including before/after repeated words and line boundaries; record the exact expected position.
2. Enter Unicode plain text including accents, spaces and literal `&`, `<`, `>` characters.
3. Commit through CreateInsertText, then save/reopen and inspect using the verified encoding.

**Automated pass:** insertion position and full plain-text payload survive without normalization loss or markup interpretation; original PDF text remains unchanged. The saved native comment carries the insertion semantics proven by the spike, not a Text Box/Callout. Require AT-ACROBAT-07 and AT-INDESIGN-02 independently.

### AT-EDIT-03 — Replace Text persistence

**Covers:** ANN-10, ANN-11, PDF-03/04/05

1. Select a known range, including reverse/multiline/same-column cases and a repeated occurrence elsewhere that must remain untargeted.
2. Enter replacement text such as `revisione più chiara` and a Unicode/literal-markup-character case.
3. Commit through CreateReplaceText; save/reopen and inspect the complete logical correction using the verified encoding.

**Automated pass:** original range/quads and replacement plain text are preserved exactly; original PDF page content remains unchanged. The saved comment retains replacement semantics rather than a generic note or unrelated deletion/insertion fragments. Require AT-ACROBAT-08 and AT-INDESIGN-03 independently.

### AT-EDIT-04 — Correction targeting and complete logical lifecycle

**Covers:** ANN-05/06/07/08/09/10/11, DOC-04/05, PDF-04

For each editorial correction type:

- reject a stale selection/document generation, an ambiguous target and an image-only page without creating a comment, guessing another text occurrence or invoking OCR;
- keep gestures/ranges on their starting page; confirm that preview and commit use the same target;
- create/select/delete the complete logical correction; after undo/redo is available, undo/redo creation and deletion while another PDF has its own independent history;
- save/reopen after creation, deletion and undo/redo; if the verified encoding has associated objects, verify whole-comment identity and absence of orphaned fragments after failure/deletion;
- preserve untouched external correction semantics and text, marking unsafe mappings read-only instead of reconstructing them.

**Pass:** one confirmed logical operation has one coherent history/revision outcome; no partial or cross-document mutation is reported as success. Existing dirty/save-barrier rules apply. The sidebar later lists one logical correction and its target/payload, and deletion never deletes base PDF text. Each milestone runs the applicable subcases; full coverage is required before v1 release.

## 5. Layout/view tests

### AT-VIEW-01 — Single continuous

**Covers:** VIEW-01, VIEW-02

Open 5+ page fixture and scroll from page 1 to last page.

**Pass:** one page per row; continuous vertical scroll; no page snapping/navigation mode.

### AT-VIEW-02 — Double continuous

**Covers:** VIEW-03

Expected grouping for 6 pages:

```text
1 2
3 4
5 6
```

**Pass:** exact grouping and continuous vertical scroll.

### AT-VIEW-03 — Double with cover

**Covers:** VIEW-04

Expected grouping for 6 pages:

```text
  1
2 3
4 5
6
```

**Pass:** first page isolated; subsequent spreads correct.

### AT-VIEW-04 — Mixed page sizes

**Covers:** VIEW-02/03/04

Use `mixed_page_sizes.pdf` in each mode.

**Pass:** pages do not overlap; rows remain centered/aligned according to layout rules; scrolling bounds correct.

### AT-VIEW-05 — Layout switch anchor

**Covers:** VIEW-05

1. Scroll so page 120 is primary visible page.
2. Switch Single → Double → Double Cover → Single.

**Pass:** user remains approximately at page 120; no jump to document start.

### AT-VIEW-06 — Zoom interaction

**Covers:** VIEW-06, PERF-07

1. Rapidly zoom with Ctrl+wheel.
2. Observe immediate temporary scaling.
3. Stop input.

**Pass:** UI reacts immediately; definitive raster replaces scaled preview after debounce; no visible old-scale late render replaces newer one.

### AT-VIEW-07 — Zoom geometry integrity

**Covers:** PDF-03

With an annotation visible, zoom through several levels.

**Pass:** annotation remains aligned with same page content.

### AT-VIEW-08 — Current page indicator

**Covers:** VIEW-07

Scroll slowly through page boundaries.

**Pass:** indicator changes to page that is materially in reading focus; never shows 0-based numbering.

---

## 6. Sidebar tests

### AT-SIDE-01 — Collapse/restore

**Covers:** SIDE-01

**Pass:** sidebar collapses and restores without changing document position.

### AT-SIDE-02 — Inventory/order

**Covers:** SIDE-02, SIDE-03

Create annotations on multiple pages and positions.

**Pass:** entries show correct type/page/text/excerpt and sort in document order.

### AT-SIDE-03 — Click navigation

**Covers:** SIDE-04

From far away in document, click annotation on another page.

**Pass:** viewer scrolls to/reveals correct annotation in all three layouts.

### AT-SIDE-04 — Live update

**Covers:** SIDE-05

Create/edit/delete annotations.

**Pass:** no reopen/rescan required; sidebar changes immediately.

---

## 7. Search tests

### AT-SEARCH-01 — Open/close find bar

**Covers:** SEARCH-01

- Ctrl+F opens and focuses field.
- Escape closes it.

**Pass:** correct behavior; document unchanged.

### AT-SEARCH-02 — Basic search

**Covers:** SEARCH-02

Search a word with known occurrences.

**Pass:** visible matches get temporary overlays; result counter is correct after search completion; no PDF annotation is created.

### AT-SEARCH-03 — Italian case-insensitive Unicode

**Covers:** SEARCH-02

Fixture contains known variants including `È`, `è`, composed/decomposed equivalent forms, ligature/compatibility forms, and plain `e`.

**Pass:** NFKC + Unicode casefold behavior matches the documented expected set; canonically/compatibility equivalent forms match as intended; accents are not stripped (`e` does not automatically match `è`); result geometry maps back to the original PDF characters.

### AT-SEARCH-04 — Progressive/cancellable search

**Covers:** SEARCH-03

1. Search a common term in `long_text_300p.pdf`.
2. Before completion, replace query with a different term.

**Pass:** old results stop updating UI; stale search generation ignored; new query proceeds.

### AT-SEARCH-05 — Render priority during search

**Covers:** SEARCH-03, PERF-03

1. Start long search.
2. Rapidly scroll to a distant page.

**Pass:** visible page rendering is serviced without waiting for search to finish.

### AT-SEARCH-06 — Next/previous navigation

**Covers:** SEARCH-04

Run a deliberately slowed progressive search with results on early and late pages.

**Pass:** next/previous traverses known results while incomplete; total indicator is visibly provisional; global wrap is disabled until search completion; after completion navigation wraps correctly in document order.

### AT-SEARCH-07 — Image-only PDF

**Covers:** SEARCH-02

Search in `image_only.pdf`.

**Pass:** zero results; no OCR; no crash.

---

## 8. Rendering/performance tests

### AT-PERF-01 — No eager rasterization

**Covers:** PERF-01

Automated/instrumented.

Open `long_text_300p.pdf` and count rendered page keys after initial idle.

**Pass:** count is a small viewport-related subset, not proportional to all 300 pages.

### AT-PERF-02 — Bounded raster cache

**Covers:** PERF-05

1. Set deterministic small resident-cache, in-flight-byte and single-raster limits.
2. Scroll through many pages.
3. Hold scene references long enough to exercise eviction accounting.

**Pass:** app-controlled resident raster bytes obey the documented global policy; evicted-but-still-referenced images remain accounted until released; in-flight bytes remain bounded; old entries evict.

### AT-PERF-03 — Cache reuse

**Covers:** PERF-05

1. Visit pages 1–5.
2. Move forward a short distance.
3. Return before eviction.

**Pass:** expected recent pages produce cache hits rather than redundant renders.

### AT-PERF-04 — Stale and cross-document render rejection

**Covers:** PERF-04, DOC-05

Simulate/delay a render response, then change zoom/document generation and interleave responses from another open document.

**Pass:** stale responses are discarded; every valid response is routed only to its matching `document_id`; a raster from PDF A is never painted in PDF B.

### AT-PERF-05 — Long-document memory behavior

**Covers:** PERF-01, PERF-05, PERF-09

Manual/instrumented:

1. Open `long_text_300p.pdf`.
2. Scroll first→last.
3. Record resident raster bytes, in-flight raster bytes, worker cache counters and process working sets periodically.

**Pass:** app-controlled raster resources plateau according to policy and do not grow roughly linearly with pages visited. Worker/non-raster memory may vary, but any sustained unbounded growth must be investigated.

### AT-PERF-06 — Fast-scroll responsiveness

**Covers:** PERF-08

Rapidly drag scrollbar/scroll wheel through long document.

**Pass:** main window remains interactive; placeholders/lower-res pages are acceptable; no requirement to render every traversed page.

### AT-PERF-07 — Worker crash containment

**Covers:** error handling, architecture

Terminate the only worker in a single-document controlled development test.

**Pass:** GUI detects failure and shows controlled error instead of hanging indefinitely or crashing without explanation.

### AT-PERF-08 — Global cache bound across multiple documents

**Covers:** PERF-05, DOC-05

1. Set a deterministic small global raster-cache budget.
2. Open three PDFs.
3. Visit enough pages in each to exceed the budget if caches were independent/unbounded.
4. Switch repeatedly between tabs.

**Pass:** total raster-cache bytes across all documents remain within the configured global policy bound; opening more tabs does not multiply the cache budget.

### AT-PERF-09 — Inactive documents stop speculative prefetch

**Covers:** DOC-05, PERF-01, PERF-05

1. Open two long PDFs.
2. Make PDF A active and let its visible/nearby rendering settle.
3. Switch to PDF B.
4. Observe scheduling for PDF A.

**Pass:** PDF A does not continue speculative prefetch while inactive; its high-resolution raster cache is aggressively reduced according to policy; PDF B receives active rendering priority.

### AT-PERF-10 — Multi-document responsiveness

**Covers:** DOC-05, PERF-08, PERF-09

1. Open at least three representative PDFs, including `long_text_300p.pdf`.
2. Search/scroll in one document, switch to another and rapidly zoom/scroll.
3. Keep the third document inactive.

**Pass:** active-tab interaction remains responsive; background workers do not cause sustained CPU/memory behavior that materially degrades the active viewer.

### AT-PERF-11 — Worker failure isolation

**Covers:** DOC-05, error handling, architecture

1. Open two PDFs.
2. Terminate the worker belonging to PDF A in a controlled development test.

**Pass:** PDF A enters a controlled failed state; PDF B remains fully usable and its worker/session is unaffected.

---

### AT-PERF-12 — Oversized raster remains bounded

**Covers:** VIEW-06, PERF-05

On `large_page.pdf`, request a zoom/DPR combination whose ideal full-page RGB raster would exceed `MAX_SINGLE_RASTER_BYTES`.

**Pass:** worker does not allocate/send an oversized raster. The viewer selects bounded regional rendering at target density when a region can fit; geometric zoom remains correct and the GUI stays responsive. Resolution is degraded only if an individual minimum region cannot fit its hard limit.

### AT-PERF-13 — Saturated IPC and busy shutdown

**Covers:** PERF-02, architecture A-02, worker shutdown

1. In a controlled test, delay GUI raster adoption and saturate the configured raster channel/backpressure limit.
2. Request document/tab close while worker is rendering or payloads are pending.

**Pass:** Qt event loop remains responsive; no unbounded payload growth; graceful shutdown uses bounded waiting; other document tabs remain usable; forced termination, if required, is controlled.

### AT-PERF-14 — Demand-based regional selection and quality

1. At 100% and 150%, verify that an ordinary page whose ideal raster fits uses one full-page key.
2. At 300%, 400%, 600% and 800%, verify mode selection against the estimated ideal full-page byte requirement.
3. Compare the same small serif/sans text and thin lines against the former capped full-page baseline.

**Pass:** no arbitrary zoom-only threshold controls the decision; a page switches to regional mode exactly when its ideal full-page allocation cannot fit. Definitive visible regions use target density without full-page upscaling and are visibly sharper at 400–800%.

### AT-PERF-15 — Regional determinism, reuse and composition

Exercise slow/fast forward and reverse scroll, a return to a resident region, zoom 400→800→400%, layout switches, DPR 1.25/1.5/2, partial edge regions, mixed sizes, CropBox and rotations 0/90/180/270.

**Pass:** region keys and boundaries are deterministic; a resident return is a cache hit with no new render; stale results are rejected; visible composition has no gaps, white seams, incorrect overlap or coordinate drift. Layout is absent from reusable raster keys.

### AT-PERF-16 — Regional memory, tabs and cleanup

On a long document at 400–800%, perform two equivalent traversals, then repeat with two open documents and a double layout. Switch tabs and close one while regional work is pending.

**Pass:** full-page and regional rasters share the documented global 128 MiB budget and bounded transit slots; the second traversal does not cause sustained growth; inactive-tab regional prefetch stops and its rasters are aggressively trimmed; close/failure releases cache entries and transport credits without affecting the other document.

## 9. Coordinate integrity tests

### AT-COORD-01 — Rotated page annotation

**Covers:** PDF-03

Create deterministic point/rect/quad annotations on pages rotated 0°, 90°, 180° and 270°. Tests must compare canonical unrotated expected coordinates independently of the production mapper.

**Pass:** after save/reopen and display transform, annotations appear at intended content locations with no double rotation.

### AT-COORD-02 — CropBox annotation

**Covers:** PDF-03

1. Create annotations near visible edges on `cropbox_offset.pdf`.
2. Include at least one page combining non-trivial CropBox offset with non-zero rotation.
3. Compare worker DTO geometry to independently calculated expected canonical coordinates.

**Pass:** no systematic offset/double transform after save/reopen; combined rotation+CropBox remains correct.

### AT-COORD-03 — Sidebar target after transform changes

**Covers:** PDF-03, SIDE-04

Create annotation, switch layout, zoom, scroll elsewhere, click sidebar entry.

**Pass:** exact annotation is revealed.

---

## 10. Save tests

### AT-SAVE-01 — Incremental save

**Covers:** DOC-02

On `incremental_save_ok.pdf`:

1. add and confirm an annotation mutation;
2. verify incremental path is selected;
3. enqueue Save as a revision barrier;
4. submit a newer controlled mutation around a delayed Save response;
5. reopen.

**Pass:** saved revision persists; newer mutation is not falsely marked saved; file remains valid; dirty state reflects confirmed/pending revision correctly.

### AT-SAVE-02 — Save As

**Covers:** DOC-03

1. Save to a new path and continue editing.
2. Exercise existing-destination overwrite confirmation.
3. Attempt Save As to a path already open in another tab.

**Pass:** validated new path becomes active only after success; subsequent Ctrl+S targets it; existing destination is never overwritten without confirmation; another open document path is rejected before write; viewer/undo semantic state remains coherent.

### AT-SAVE-03 — Save failure

**Covers:** DOC-02, DOC-03, error handling

Exercise unavailable/read-only destination, externally modified source and controlled replacement failure.

**Pass:** controlled error; original is not silently overwritten; dirty state remains; if a validated temporary candidate is the only copy containing confirmed changes, it is retained/reported as recovery data.

### AT-SAVE-04 — Existing content preservation smoke test

**Covers:** PDF-04

Compare before/after:

- page count and canonical page sizes;
- extracted base text;
- targeted page-content rendering/hash checks for deterministic fixtures;
- untouched external annotation geometry/text/colors/appearance-relevant properties.

**Pass:** materially unchanged aside from intended annotation structures and unavoidable save-container metadata/structure changes.

### AT-SAVE-05 — Safe full-save fallback

**Covers:** DOC-02

Use an internal fixture/state for which incremental save is unavailable.

Test phases separately:

1. candidate write succeeds/fails;
2. validator process opens candidate, checks expected page count/annotation state, then exits;
3. live source handle is closed only after candidate validation;
4. replacement succeeds/fails;
5. final reopen succeeds/fails in controlled injection.

**Pass — success:** final target is replaced only after candidate validation, worker reopens final path, generation/signature refresh, and `saved_revision` is correct.

**Pass — early failure:** original remains untouched; live session remains dirty and usable when possible.

**Pass — late replacement/reopen failure:** validated candidate is retained as recovery data and is not silently deleted; application reports a controlled recoverable state rather than claiming success.

## 11. Adobe Acrobat interoperability gate

Run on Windows with current Adobe Acrobat Desktop.

For each supported type create a clean sample in the application, save, then open in Acrobat.

### AT-ACROBAT-01 — Ink

**Pass if:**

- visible at correct position;
- appears as annotation/comment rather than baked page artwork;
- can be selected/deleted in Acrobat.

### AT-ACROBAT-02 — Highlight

**Pass if:**

- correct text is highlighted;
- multi-line geometry is correct;
- appears in Acrobat comment/annotation system;
- can be selected/deleted in Acrobat.

### AT-ACROBAT-03 — FreeText box

**Pass if:**

- text correct;
- fill/border colors correct within normal viewer tolerance;
- rectangle correct;
- Acrobat recognizes it as editable annotation;
- editing text in Acrobat is possible.

### AT-ACROBAT-04 — FreeText callout

**Pass if:**

- text correct;
- box, line and anchor correct;
- colors correct within normal viewer tolerance;
- Acrobat recognizes it as an editable callout/FreeText annotation rather than unrelated page graphics.

### AT-ACROBAT-05 — Round trip

1. Create Ink, Highlight, Text Box and Callout (the annotations/reports group) in this app and save. Editorial correction round trips are covered separately by AT-ACROBAT-09 and AT-INDESIGN-04.
2. Open in current Acrobat Desktop.
3. Modify a TextBox and Callout in Acrobat; optionally modify another supported annotation if Acrobat permits.
4. Save in Acrobat and reopen in this app.
5. Without changing the untouched external annotations, add another app annotation and Save As.
6. Reopen again in Acrobat.

**Pass:** PDF opens throughout; external changes are preserved/listed; annotations that can be represented losslessly may remain editable, while incompatible external styling becomes read-only rather than being normalized; untouched Acrobat annotations remain materially unchanged after the second app save.

### AT-ACROBAT-06 — Delete Text / Strikethrough recognition

Open an app-created AT-EDIT-01 sample in current Acrobat Desktop.

**Pass:** Acrobat identifies Strikethrough Text with the intended text range; it is a native selectable/deletable comment, not page artwork or a generic note. Its meaning and target survive Acrobat save/reopen. Do not repair/recreate the comment in Acrobat to make the app's sample pass.

### AT-ACROBAT-07 — Insert Text recognition

Open an app-created AT-EDIT-02 sample in current Acrobat Desktop.

**Pass:** Acrobat recognizes the intended Insert Text semantics at the correct character boundary and preserves the complete Unicode plain-text payload after save/reopen. A Text Box/Callout or generic comment is failure.

### AT-ACROBAT-08 — Replace Text recognition

Open an app-created AT-EDIT-03 sample in current Acrobat Desktop.

**Pass:** Acrobat recognizes Replace Text with the correct original range and replacement text, including accents and literal special characters; semantics and payload survive save/reopen. An unrelated visual strike and note are insufficient.

### AT-ACROBAT-09 — Editorial correction round trip back to the app

For all three types, run app → Acrobat → save → app. Check kind, target and plain-text payload; save again from the app without editing the correction. When Acrobat permits it, also modify an Insert/Replace payload there and verify the changed plain text on return.

**Pass:** no correction becomes a generic annotation, loses its target/text or is normalized on app save. An external variant that cannot be mapped losslessly is preserved read-only. The resulting PDF must also retain applicability under AT-INDESIGN-04; passing this test alone does not establish InDesign compatibility.

## 12. Adobe InDesign interoperability gate

This is mandatory for the three editorial corrections. Run on Windows with recorded current Acrobat Desktop and InDesign versions/builds, app build/commit, pinned PyMuPDF version, fixture identity, fonts and PDF export settings. Preserve source/export and result evidence, with exact before/after text and observed comment type/Accept availability. Missing Adobe applications or an unexecuted manual run is NOT RUN/BLOCKED, never PASS.

Adobe documents both the supported Accept operations and the need for the source to remain unchanged after export: [Import PDF Comments](https://helpx.adobe.com/indesign/desktop/collaborate-and-review/share-and-collaborate/import-pdf-comments.html). Those documented capabilities do not validate any particular PyMuPDF encoding.

### Controlled workflow for every case

1. Prepare `editorial_source.indd` with selectable text and recorded exact expected targets.
2. Export `editorial_export.pdf` from that document; preserve an immutable baseline pair.
3. Make no subsequent edits to the InDesign source before import. Use a fresh working copy of that same source/export pair for each case, so previous Accept actions cannot change another case's reference text/layout.
4. Create the correction in this app on the exported PDF and save a distinct annotated PDF. For the encoding spike only, use the app's noninteractive command/service test harness and disposable export path; later repeat with the interactive UI and final production Save/Save As.
5. In the matching unchanged InDesign working copy, choose `File > Import PDF Comments` and import the app-written PDF, without recreating or repairing its comments in Acrobat first.
6. Verify the imported comment's actual type and target, not just its visible appearance.
7. Manually choose `Accept` for the correction.
8. Compare the resulting InDesign text with the exact expected edit and verify that surrounding text/content is intact.

**Failure in any case:** wrong comment type, generic-comment-only import, missing `Accept`, an unmapped/wrong target, incorrect changed range/position, lost characters or content. Recognition in Acrobat or successful PyMuPDF reopening cannot substitute for this gate. A control sample authored in Acrobat may diagnose a fixture problem but cannot count as an app sample passing.

Minimal deterministic source paragraph for the cases below: `È una prova. È una prova.`. Each case starts from its own unchanged baseline. Add Unicode/literal-character and selection-boundary variants from AT-EDIT-01/02/03 with recorded exact expectations; never compare only by visual resemblance.

### AT-INDESIGN-01 — Accept Strikethrough Text

**Covers:** ANN-08, PDF-05/06

In the controlled workflow, mark the first `una ` (including its trailing space) for deletion.

**Pass:** imported type is Strikethrough Text, `Accept` is available, and the resulting paragraph is exactly `È prova. È una prova.`. The second occurrence and all other text remain unchanged.

### AT-INDESIGN-02 — Accept Insert Text

**Covers:** ANN-09, PDF-05/06

In the controlled workflow, insert plain text `buona ` immediately before the second `prova`.

**Pass:** imported type is Insert Text, `Accept` is available, and the result is exactly `È una prova. È una buona prova.`. Repeat with accented Unicode and literal `&`, `<`, `>` payload characters; no character may be dropped or treated as user markup.

### AT-INDESIGN-03 — Accept Replace Text

**Covers:** ANN-10, PDF-05/06

In the controlled workflow, replace the second `prova` with `revisione più chiara`.

**Pass:** imported type is Replace Text, `Accept` is available, and the result is exactly `È una prova. È una revisione più chiara.`. Correct deletion without insertion of the complete replacement is failure. Include the Unicode/plain-text variants of AT-EDIT-03.

### AT-INDESIGN-04 — Editorial round trips retain Accept semantics

**Covers:** ANN-08/09/10, PDF-02/04/05/06

For each of the three correction types, repeat its controlled source/export case through:

- app → Acrobat → save → InDesign;
- app → Acrobat → save → app → save → InDesign, exercising AT-ACROBAT-09 preservation and a changed Insert/Replace payload where supported.

**Pass:** the imported type, available `Accept`, target and exact resulting text remain correct for the recorded payload. No generic-comment downgrade, normalization, lost associated object or lost character is allowed. Start each route from a fresh baseline pair; Acrobat must not silently be used to repair an invalid app encoding. Direct app → InDesign success is required separately by AT-INDESIGN-01/02/03.

The encoding spike must establish native encoding plus AT-ACROBAT-06/07/08/09 and AT-INDESIGN-01/02/03/04 on disposable samples before final interactive correction implementation. Repeat the gates with the interactive tools and again with the production save path before v1 release. No spike is executed by this document update.

## 13. v1 release checklist

Required before v1 completion:

- [ ] All automated required tests green
- [ ] AT-ACROBAT-01 pass
- [ ] AT-ACROBAT-02 pass
- [ ] AT-ACROBAT-03 pass
- [ ] AT-ACROBAT-04 pass
- [ ] No PyMuPDF multithreading present
- [ ] No eager full-document page rasterization
- [ ] Raster cache bounded
- [ ] Long-document scroll tested
- [ ] Search tested during scrolling
- [ ] Rotated/CropBox fixtures tested
- [ ] Dirty close behavior tested
- [ ] Multiple-document tab state isolation tested
- [ ] One independent worker per open PDF verified
- [ ] Global raster-cache bound verified with multiple PDFs open
- [ ] Inactive documents perform no speculative prefetch
- [ ] Single-worker failure leaves other open documents usable
- [ ] Duplicate/open-file writer protection tested
- [ ] External file modification conflict tested
- [ ] Oversized raster degradation and in-flight limits tested
- [ ] Busy/saturated IPC shutdown tested
- [ ] FreeText/Callout overflow prevention tested
- [ ] Annotation revision/save-barrier dirty-state tests green
- [ ] Full-save failure/recovery transaction tested
- [ ] AT-ACROBAT-05 round trip pass
- [ ] AT-CMD-01 covers all seven tools without a UI/PDF bypass
- [ ] AT-EDIT-01/02/03/04 persistence, targeting and logical lifecycle pass
- [ ] AT-ACROBAT-06/07/08 editorial recognition pass
- [ ] AT-ACROBAT-09 editorial return-to-app round trip pass
- [ ] AT-INDESIGN-01/02/03 type and exact Accept results pass
- [ ] AT-INDESIGN-04 round trips pass on unchanged source/export fixtures
- [ ] Final editorial interoperability gates repeated on interactive tools and production Save/Save As
- [ ] No out-of-scope feature introduced


## M24.1b — Native linear text extraction

AT-TEXT-01: match native sort=False text per physical page; replace line breaks
with spaces, preserve internal spacing, Unicode and hyphens, exclude comments.
AT-TEXT-02: reuse existing multimodal localization; ambiguous text is rejected.
AT-TEXT-03: export exactly pages/page/text with no extra fields or CR; M24.1d permits only confirmed paragraph LF.
AT-TEXT-04: retain empty pages and their physical numbering; no batch duplicates.
AT-TEXT-05: bounded IPC/private files, stale identity/revision rejection,
and background atomic JSON writing. The former export dialog tests for tab
binding, Save As and close were retired with the dialog in M31.2.
AT-TEXT-06: targeted shared multimodal/selection regressions. When available,
check all 44 pages of the owner's proof, including order on page 25 and
expressive characters/spaces on pages 21–24. Manual Adobe gates remain NOT RUN.

### AT-TEXT-07 — M24 deterministic line-end dehyphenation

Test letters around an ASCII hyphen/line break with optional adjacent spaces
or tabs, Unicode letters, CRLF and successive joins. Preserve inline compounds,
numeric/operator/symbol boundaries and other spacing. Characterize genuine
compounds split at a line end as inherently ambiguous under this rule.
On the local school proof audit all 55 changes and the C++ listings; localize
analizzare/riguardano/chiamante with the existing multimodal matcher. Compare
all 44 novel pages with M24.1b, including expressive pages 21–24 and page 25.

### AT-TEXT-08 — Conservative paragraph LF (M24.1d)

Verify local justified/left/uncertain classification, short final lines only
in justified prose, first-line indents, additional leading, conservative word
fit in ragged text, sparse samples, tabulated/expressive layouts, same-baseline
fragments, title/dialogue typography and exact native mapping fallback.
For justified text, test one-word/syllable endings, small significant deficits,
adaptive noise tolerance and unchanged full-line page continuation. Isolate
other font sizes/indented quotations and protect line-end dehyphenation. When
available check the six reported prova.pdf anchors and compare per-page counts
without treating counts as semantic ground truth.
Check page continuation versus final paragraph LF, protection of a genuine
boundary from dehyphenation and unchanged minimal JSON. Controlled PDFs must
exercise indent/gap/title/dialogue/end-page cases. Real proof checks preserve
native character order, all 55 school joins, novel page 25, and expressive
pages 21–24. Report missed/ambiguous boundaries separately from correct ones.

AT-TEXT-08 boundary-space regression: ordinary `word \nnext`, `word\nnext`
and `word  \nnext` yield one separator; same-line double spaces remain exact.
Protect paragraph LF and alphabetic dehyphenation, expressive indentation/tabs,
long-dash boundaries, unsafe native-layout binding and same-baseline/backwards
fragments. Compare fresh prova.pdf output with prior JSON/batches, preserving
paragraph IDs and the four multipage targets; independently check every source
offset. Recheck all 55 school joins and exact expressive novel pages 21–24.

### AT-TEXT-09 — M24.2 offline paragraph reconstruction and batching

Consume unchanged M24.1d pages/page/text JSON. Verify paragraph IDs and source
order, two/three-page continuations, explicit terminal/initial LF, blank pages,
isolated titles and repeated empty paragraphs. Preserve boundary spaces/tabs
and Unicode exactly; distinguish synthetic ASCII join spaces from source text.
Assert half-open offsets against original page and reconstructed text, including
non-BMP characters. Account for every non-LF source character exactly once,
including omitted whitespace-only paragraphs; detect damaged/reordered mappings.
Reject missing/reordered/duplicate physical pages instead of guessing joins.

Verify greedy consecutive packing at/below/above the configurable threshold,
default 12,000 content characters, and oversized standalone paragraphs. Flattened
batches must reproduce all paragraph IDs in order without splits or overlaps.
Preview JSON contains only batches/id/paragraphs/id/text. The offline CLI must
preserve its input, prevent output/report aliases of that input, and report
paragraph/batch counts, batch characters, multipage/oversized paragraphs and
source coverage anomalies. Run against tmp/prova_m24d_refined.text.json when
available. No API/model/prompt/annotation/GUI or multimodal changes; only targeted
tests and git diff --check, without full suite or build for this milestone.

## M25.1 — DocumentIR offline contract

AT-IR-01: immutable domain DTOs for physical pages, independent logical order,
paragraph/heading/section/list/item/unclassified blocks, runs and fact origins.
Unknown attributes differ from explicit false/absence. Validate IDs, graph
references/cycles, source/run ranges and unresolved native provenance. Domain
imports must not load Qt, PyMuPDF or DOCX. Metadata is optional and factual.

AT-IR-02: synthetic footnote with multiple paragraphs, endnotes scoped to two
sections with repeated label 1, document endnote, confirmed/uncertain/unresolved
references, unknown blocks and native placements independent of editorial kind.
Check diagnostic serialization; do not claim automatic recognition or DOCX.

AT-IR-03: adapt corrected prova M24 JSON to 105 unchanged paragraphs, preserving
all characters, IDs, portions, synthetic separators and four multipage targets.
Reuse objects, audit original offsets, create no notes/headings. Body review
projection must match previous M24 batches exactly: 33/31/20/21 paragraphs,
11478/11657/11871/9185 characters. Reuse the existing greedy implementation.

AT-IR-04: schema-versioned deterministic Unicode JSON and offline CLI; stable
IDs under repeat runs/batch thresholds, input field order and JSON whitespace.
Protect input/output aliases, explicitly omit unknown native links/geometry and
unrecorded transformations. No API/build/full suite; targeted local checks only.

## M25.2a — Native note candidate diagnostics

AT-NOTE-01: controlled PDFs for one/two footnotes, multiline/multiparagraph
content, midpage notes without separators, columns in reversed native order,
numeric/letter/Roman/symbol labels and no-note/page-number/caption controls.
Never reconstruct reading order geometrically or use a fixed bottom band.

AT-NOTE-02: native superscript and Unicode superscript references; separate
insertion boundary and exact visible-label Unicode range; repeated references,
same labels with independent IDs, ambiguous links and notes without references.
Do not link mathematical exponents merely because their label matches a note.

AT-NOTE-03: chapter/document endnote sections with progressive/restarted
numbering and chapter scope hypotheses; repeated unscoped labels stay ambiguous.
A notes title alone is ambiguous; bibliographic/list/footer conflicts are recorded.

AT-NOTE-04: deterministic versioned offline JSON with source text, physical
pages, font/baseline facts, canonical placements, evidence and separate note/link
states. Test exact binding and adapter mismatch fallback, partial geometry,
0/90/180/270 rotation plus CropBox, source and alias protection, domain imports.

AT-NOTE-05: preserve native PDF objects, rotations, clean state, annotations and
M24 results before/after evidence collection. Run local AT-TEXT-03/04/07/08/09
and AT-IR-01..04 regressions. Inspect available real PDFs without repository
copies; report false positives and lack of real positive ground truth separately
from synthetic success. No full suite/build/API/commit/push for this milestone.

### M25.2a.1 — Note content reconstruction

AT-NCONT-01: author initials, internal article/list numbering and wrapped legal
numbers stay in the current note only with contextual/typographic support;
authentic consecutive raised or independently marked notes remain distinct.
AT-NCONT-02: paragraph/list boundaries without extra leading, native block
changes and page breaks preserve ordered text and exact source ranges.
AT-NCONT-03: one/two/three-page segments, continuation before a new note,
top-page body, small body quotations, unresolved native mapping and multiple
possible owners. Never assign one native line to two notes or guess ownership.
AT-NCONT-04: independent content integrity, page-independent logical IDs,
version-2 diagnostics and explicit version-1 projection; no anomaly is not proof
of completeness. Preserve source text, geometry and existing link semantics.
AT-NCONT-05: unchanged sealed real GT, full 264-page before/after comparison,
20 annotated notes and predetermined additional pages. Recover notes 53/56/74
without false mergers; inspect every removed start/new physical attachment.
Keep the 29 original fixtures and run only necessary local regressions.

### M25.2a.2 — Editorial identification and links

AT-NLINK-01: raised markers after years and legal identifiers require typography,
prose/date/legal cues and a supported target. Genuine powers, ordinary numbers,
orphan superscripts and matching labels alone must not gain recognizable links.
AT-NLINK-02: bibliographic footnotes can be recognized from independent editorial
evidence; autonomous bibliographies/lists remain distinct. Repeated chapters,
late native headings, duplicate destinations and multiple references preserve
scope hypotheses, ambiguity and non-one-to-one association.
AT-NLINK-03: short contexts borrow only adjacent compatible unowned native lines;
disconnected contexts remain uncertain. Note/link states never use integrity as
promotion evidence. Preserve schema 2 and exact marker ranges/insertion offsets.
AT-NLINK-04: original 18-page GT is development regression: preserve 20 complete
notes, zero false starts/wrong links and existing authentic markers. Compare
before/after separately from preselected, independently annotated local sources;
freeze rules before final reserved cases and report raw/recognizable false
positives separately. Preserve all 45 prior fixtures, content/segments/integrity,
exclusive line ownership and M24/IR regressions. Targeted tests and diff check
only; no full suite/build/release or M25.2b. Consolidation requires a separate
explicit user task and preserves the diagnostic-only scope.

### M25.2b.1 — Non-destructive native projection

AT-NPROJ-01: original source/DTOs preserved, residual explicitly unclassified,
note segments and semantic reference markers retain native page/range identity.
References stay residual without contributing another textual copy.
AT-NPROJ-02: admission requires supported editorial start, recognizable unique
links, bounded/delimited content, labels/backlinks/positions and valid provenance.
Recognizable plus bounded alone is insufficient; partial/unresolved candidates
remain residual. No page-specific exception for the known false start on p172.
AT-NPROJ-03: complete ordered exclusive Unicode [start,end) partition per page;
exact reconstruction, length conservation, U+FFFD/combining/astral characters,
spaces and LF/CRLF conserved. Noncontinuous/multipage fragments retain segments.
AT-NPROJ-04: reject all overlapping/disputed owners independently of candidate
order, including ambiguous claimants and reference-marker/continuation claims.
Detect invalid provenance, holes, overlaps, unknown owners and inconsistent
segments without silent repair; duplicate identities are explicit input errors.
AT-NPROJ-05: separate deterministic projection schema 1, source text stored once,
range-based views with decisions/reasons/conflicts/coverage. Repeated runs and
candidate permutations agree. Preserve old note diagnostic schemas 1 and 2.
AT-NPROJ-06: synthetic simple/multiple/multiparagraph/two-/three-page notes,
continuation before new note, multiple references, ambiguous/partial/orphan
notes, invalid provenance/overlaps, no-note pages and reordered candidates.
Recheck existing 63 fixtures and sealed real GT: notes 53/56/74, p172 false start,
figures/unresolved notes and negative pages, exact coverage/source preservation.
Run only targeted M24/IR/note regressions and git diff --check. No full suite,
build/release/commit/merge/push, app activation, ledger or M25.2b.2/.3.

### M25.2b.2a — Optional M24 normalization provenance

AT-NLEDGER-01: record actual M24 transformations in one algorithm with tracing
disabled by default. Baseline/disabled/enabled page text, paragraph IDs/order,
portions, synthetic offsets, omitted whitespace, batches and IR diagnostics
must agree exactly. No note exclusions or changes to AI inputs.
AT-NLEDGER-02: compact named-unit Unicode ranges and explicit copy/replace/
delete/insert/exclude operations support general cardinalities and composition.
Deleted input has empty output; synthetic characters have no invented native
character and retain insertion context. Structural exclusions are separate.
AT-NLEDGER-03: exact source/page/block/line binding where available, unresolved
provenance otherwise, including normalized-JSON input. Repeated text must not
bind to a different occurrence. Preserve combining, astral and U+FFFD code points.
AT-NLEDGER-04: deterministic validation of all ranges, stage input/output coverage,
native bindings, order, composition and expected ordinary M24 outputs. Detect
corrupt inputs/operations/anchors and missing deletions or insertions explicitly.
Native sources may exceed processed units; unprocessed PDF content is not a
normalization deletion. Test discontinuous inputs and general interval relations.
AT-NLEDGER-05: baseline on local fixtures/proofs, especially available prova.pdf:
105 paragraphs, four multipage and batch sizes 33/31/20/21 only for that source.
Compose native provenance to actual multipage M24.2 paragraphs; batches share
paragraphs/ledger identities. Recheck M25.2b.1 and DocumentIR contracts unchanged.
AT-NLEDGER-06: no per-character graph, retained intermediate text copies, automatic
JSON dump or new dependency. Measure disabled/enabled time and Python memory;
optional diagnostic is explicit/versioned/content-free. Targeted tests/diff check
only; no full suite/build/release/commit/merge/push, note separation, IR note
population, M25.2b.2b or M25.2b.3.

### M25.2b.2b — Explicit native note separation before M24

AT-NSEP-01: preserve the pre-change ordinary baseline, native contract and
M25.2b.1 policy. Explicit domain adapter only; ordinary page/paragraph text,
offsets, IDs, batches and DocumentIR diagnostics agree exactly with baseline.
AT-NSEP-02: select whole native ownership intervals before the single existing
normalizer, once per page with transferred original context. Separate admitted
notes, retain rejected candidates and native semantic reference markers. No
normalized substring deletion, Unicode repair or note-recognition change.
AT-NSEP-03: explicit internal/page-edge exclusion boundaries, native/synthetic
separator accounting, no empty paragraphs or accidental word/hyphenation fusion.
Test supported two-/three-page body carry, multipage notes/leading continuation,
new notes, intervening pages, note-only pages and conservative uncertain splits.
AT-NSEP-04: complete ledger replay/source coverage and native provenance prove
zero admitted-note contribution to body, rejected-candidate input preservation,
unique ownership and valid actual paragraphs/batches. Detect incompatible native
contracts, missing mappings, overlaps and corrupt results without silent fallback.
AT-NSEP-05: retain reference native text/range/target/link ambiguity; map exact
normalized positions through composed interval relations only. Deterministic
versioned offline diagnostic without a full native geometry dump; measure
standard and experimental resource costs separately.
AT-NSEP-06: at least 20 synthetic integration cases plus pertinent prior tests.
Full 264-page development regression preserves 171/140/31, native 596447,
note 40595 and residual 555852; check GT20, notes 53/56/74/150 and false a p172.
Recheck historical/essays/technical, retaining essays 58/59. Ordinary prova.pdf
remains 105 paragraphs, four multipage, batches 33/31/20/21. These are reused
development/regression sources, not a new blind accuracy test. Preserve source
PDF/GT hashes. Targeted tests and diff check only; no app activation, IR notes,
M25.2b.3, full suite, build, release, commit, merge or push.

### M25.2b.3 — Explicit editorial DocumentIR

AT-NIR-01: capture pre-change ordinary IR/batches, keep core DTOs/schema/serializers
unchanged, and bind explicit projected integration to one extraction identity,
native contract, page hashes and completed result/ledger fingerprint. Reject
mixed results, unexpected revision, invalid ranges or post-binding mutation.
AT-NIR-02: share actual B2b body Paragraph objects/attributes/order/portions,
preserve composed native provenance, synthetic context and boundary uncertainty.
No extraction, recognition, normalization, paragraph reconstruction or text search
inside the adapter; projected block IDs must not imply stable ordinary IDs.
AT-NIR-03: one semantic object per admitted logical note, ordered native segments,
existing paragraph/list subdivisions and original visible labels. Reading views
are explicitly derived from M25 original_text and use no normalized-page portions.
Keep note blocks outside body reading order; excluded candidates remain diagnostics
and source residual, never duplicated semantic notes.
AT-NIR-04: semantic references preserve original text/native ranges, exact B2b
positions, belonging portions, targets and uncertainty. Usable links require
unique admitted destinations and reciprocal reliable evidence; automatic links
remain UNCERTAIN, never human-confirmed. Preserve unpositioned references without
invented core offsets, excluded destinations and ambiguous competing candidates.
AT-NIR-05: validate enriched IDs/order/graph/provenance, exact body and note content,
all admitted/excluded candidates, bidirectional links and native reversibility
in addition to B1/B2b validators. Separate versioned compact offline serializer,
determinism and alias/source preservation; no graph/glyph geometry dump.
AT-NIR-06: 20+ synthetic scenarios plus pertinent prior regressions and all five
real PDFs. Preserve development 264 pages/171 candidates/140 notes/31 exclusions,
40595 note characters, GT20 and 53/56/74/150; false a p172 remains excluded.
Essays 58/59 remain excluded and technical has no semantic notes/usable links.
Ordinary prova remains 105/four multipage/batches 33/31/20/21. Freeze a paragraph
sample before visual comparison; report correct/excessive/fused/undecidable
cases without changing B2b boundaries. Measure preparation/reconstruction/IR/
diagnostic time and memory separately. No app activation, DOCX, full suite,
build, release, commit, merge or push.

### M25.2b.4a — Editorial note delimitation reliability

AT-NBOUND-01: seal reproducible pre-change detector/B1/B2b/B3 and ordinary
baselines; diagnose native start/end/ownership/continuation causes separately.
Manual new GT for development note 20/p15 and historical note 27/p24 must retain
exact native ranges and references; existing GT files remain byte-identical.
AT-NBOUND-02: contextual bibliographic initials/page/Roman citations can remain
content with convergent typography/geometry/text evidence, never solely a prefix
or punctuation cue. Independent raised/body-supported markers win. Preserve
exclusive native order, recognized paragraphs/lists and physical continuations.
AT-NBOUND-03: a weak competing candidate or compatible orphan tail cannot certify
editorial completeness. Expose possible_editorial_tail_unresolved and reject it
in B1 even with bounded formal integrity. Recover supported tails; leave uncertain
content residual without automatically promoting competitors.
AT-NBOUND-04: propagate native content/identity/segments/backlinks through B1,
B2b ledger and B3 without downstream corpus-specific fixes. Check reversibility,
full character accounting and no note/body native overlap. Ordinary M24/IR and
caption/paragraph boundary policies remain unchanged.
AT-NBOUND-05: 16+ synthetic boundary scenarios, positive and negative ownership,
real consecutive/short starts, bibliographic/multiparagraph/list/multipage notes,
indent changes, small body controls, conflicts, repeated labels and uncertainty.
Run pertinent previous note/B1/B2a/B2b/B3 regressions and diff checks only.
AT-NBOUND-06: freeze separate development and final real controls before scoring;
report before/after completion, false starts/orphans, admission/uncertainty,
links, ranges and body differences. Preserve development GT20 and 53/56/74/150,
false a p172, essays 58/59 uncertainty and technical negatives. Prior 140/31 counts
are observations, not invariants of the refined policy. No general accuracy claim,
full suite/build/release/commit/merge/push, app activation, DOCX or M25.2b.4b.

## M26.1 — Selective note geometry

**AT-SEL-01 — Acquisition contract.** Cover plain prose, empty/text-free pages,
superscripts, section headings, multipage and contested continuations, and dense
candidate pages. Preserve the ordered native source and compare diagnostics with
full acquisition. Verify RAWDICT is skipped on pages with no requested geometry
and that unrequested lines differ from acquired lines with unavailable slots.

**AT-SEL-02 — Conservative fallback.** Force native-text or inventory disagreement
and a final placement outside the preliminary selection. Verify that fallback
returns the complete reference result without retaining mixed evidence.

**AT-SEL-03 — Editorial parity.** Compare the five sealed audit PDFs and, when
available, two previously unused textual PDFs. Match candidates, logical notes,
segments, links, source ranges, certainty and negative evidence, quads on requested
lines, B1 decisions and B2b paragraphs and ledger. Verify notes 20 and 27,
multipage cases and previous negative controls against unchanged ground truth.
Record discrepancies without corpus-specific rule changes.

**AT-SEL-04 — Resource measurements and scope.** Compare recognition time, phase
times, peak working set, RAWDICT pages, requested offsets and directly timed
end-to-end B1/B2b including the ledger. Relate measurements to audit C/D.
Run targeted regressions and whitespace checks. M26.1 is offline and introduces
no application review mode. Later acceptance gates are scoped to their own
milestones in the roadmap.

## M26.2a — Editorial handling of uncertain notes

**AT-UNC-01 — Independent decisions.** Verify complete linked and complete
unlinked notes, incomplete notes with a supported prefix, and unowned residual
uncertainty. Cover absent and ambiguous links, repeated numbering, false
markers, typography, autonomous bibliographies and contested ranges.

**AT-UNC-02 — Native accounting.** Validate whole native ranges, exclusivity,
reversibility, residual retention and source identities through B1/B2b and the
ledger. Check usable links separately from mapped but unresolved markers.
Use the existing detector, and compare both acquisition modes.

**AT-UNC-03 — Editorial corpus.** Seal the M26.1 baseline and manual native ranges
for the nine known incomplete notes and essays 58/59. Preserve previous
ground truth, verify cases 20/27 and multipage notes, compare all seven source
PDFs and inspect each newly separated interval visually. Report retained
uncertainty and any false attribution against the visual evidence.

**AT-UNC-04 — Targeted regression and cost.** Run pertinent note, projection,
ledger and geometry tests. Measure end-to-end at least on development,
historical, essays and a negative control. Check the working-tree diff.

## M26.2b — Editorial paragraph reconstruction and reading order

**AT-LAYOUTTEXT-01 — Boundaries and continuity.** Use exact native rows to
check indented paragraph starts, true wraps, an autonomous block, a reopened
gap after a separated note, retained folios, a blank page barrier and a
discretionary cross-page hyphen. Test against unnecessary joins and splits.

**AT-LAYOUTTEXT-02 — Reading order and provenance.** Move a supported late
heading and an intervening folio with exact source binding. Preserve ordering
for unresolved parallel tracks. Validate the copy-only ledger permutation,
paragraph source coverage, synthetic separators and reference mappings.
Keep old M24/M25 and M26.2a entry points and note ownership unchanged.

**AT-LAYOUTTEXT-03 — Editorial comparison.** Seal manual native boundaries
and order pairs before implementation. Recheck the diagnosed cases and
reserved controls on the seven PDFs, inspect changed areas visually and report
local errors and limits separately from coverage and digests.

**AT-LAYOUTTEXT-04 — Operational scope.** Verify full versus selective equality,
preserve note and uncertain interval identities, and measure end-to-end cost on
development, historical, essays and a negative control. Run targeted tests
and whitespace checks.

## M26.3 — Essential editorial classification

**AT-ROLE-01 — Role evidence.** Test headings, numbered and unnumbered
captions, ordinary narrative, distinct folios, unknown cases and recurring
headers. Include alternating placement and Roman page numbers.

**AT-ROLE-02 — Source identity.** Concatenate each paragraph's views to
recover its exact text. Verify identical provenance and ledger, plus
exclusive complete and partial note intervals. Preserve offset order and
roles independently of full or selective acquisition.

**AT-ROLE-03 — Editorial evaluation.** Seal labels before code changes.
Report a confusion matrix on the real corpus, with coverage and misclassified
prose reported separately. Include known layout issues and reserved controls.

**AT-ROLE-04 — Cost and compatibility.** Measure role cost and end-to-end
time on the four required PDFs. Use targeted regressions and diff checks,
preserving the default M24/M25 and M26.2b output contracts.

## M26.4 — Minimal editorial JSON and batches

**AT-BATCH-01 — Payload and policy.** Check exact compact UTF-8 schema, optional
fields, physical page order and mixed-role slices. Keep unknown content and
normalized uncertain residuals. Verify excluded text in the local views.

**AT-BATCH-02 — Note relevance and limits.** Check verified references, repeated
and unlinked notes, partial ownership, heading adjacency, exceptional note/body
splits, Unicode clusters and the exact serialized byte ceiling.

**AT-BATCH-03 — Provenance.** Replay body and note spans through the existing
ledger. Verify fragments, repeated text, multipage content, synthetic joins,
prior hyphenation decisions, unchanged source data and deterministic IDs.

**AT-BATCH-04 — Corpus and cost.** Compare selective and full extraction on the
seven sealed sources. Verify the essays 58/59 notes, 4a recovered notes and
validated multipage notes. Measure payload sizes, metadata, exclusions, note
duplication and packing time. Run the relevant regressions and whitespace check.

## M26.4a — Editorial refinement and complete batch references

**AT-COHESION-01 — Editorial boundaries.** Compare the essays batch 7 source
pages and sealed control pages. Keep confirmed tails, separate the supported
section transition and recognize the image-page folio without joining prose
across it. Retain titles, captions and uncertain residuals.

**AT-COHESION-02 — Local references.** Require refs to resolve in every payload.
Exercise residual space, soft overage, exact UTF-8 byte limit, multiple notes,
repeated notes, indivisible Unicode spans and unrepresentable inputs.

**AT-COHESION-03 — Coverage and cost.** Replay the seven PDFs in both modes
and the reduced budget cases. Verify roles, manifests, ledger, exclusive note
ownership, both partial and fragment flags, and compare dimensions and cost
with the M26.4 baseline. Run targeted regressions only.

## M26.4b — Final text normalization

**AT-NORMREAD-01 — Whitespace and hyphens.** Compare the development and
historical examples against native sources and M24. Trace edge deletes and
line-join contractions, discretionary and ASCII wraps, unchanged compound
hyphens, punctuation and intentional spacing. Cover a multipage note.

**AT-NORMREAD-02 — Unicode and provenance.** Keep combining sequences and
unresolved U+FFFD. Record local offsets and replay sent spans in the extended
ledger, including copied, deleted and synthetic passages. Preserve editorial
ownership, markers and uncertain residuals.

**AT-NORMREAD-03 — Corpus parity and regressions.** Compare both acquisition
modes and the seven-PDF census with M26.4a and M24. Preserve the reconstruction
and old routes, note counts and batch autonomy, and measure cost and sizes.

## M26.5 — Deterministic correction localization

**AT-LOC-01 — Binding and search.** Reject stale PDF, extraction and batch
bindings and malformed fields. Test immediate context, repeated quotes,
canonical equivalence and grapheme boundaries in the exact sent item.

**AT-LOC-02 — Ledger and geometry.** Verify normalized and partial-note
provenance, synthetic spaces, missing glyphs, rotated pages and Caret edges.
Keep extraction artifacts and unsupported multipage operations explicit.

**AT-LOC-03 — Offline validation.** Freeze simulated proposals on the seven
sources, compare complete and selective geometry, inspect diagnostic
overlays, and measure validation, search, ledger and geometry costs and
cache reuse. Verify repeated-note target keys and conflicts. Run only
pertinent regressions.

## M26.6a — Simulated textual application

**AT-TEXTAPP-01 — Bound worker pipeline.** Replay the 22 M26.5 proposals
through the Qt bridge and dedicated PDF worker. Compare the sent payload
hashes and localized pages. Preserve the 14 applicable, two unsupported
multipage and six rejected outcomes. Keep PyMuPDF out of the GUI process.

**AT-TEXTAPP-02 — Native lifecycle.** Cover all four actions, multiline
ranges, note targeting, precise Caret, reasons, author and linked objects.
Verify dirty state, undo/redo, group deletion, normal Save As and reopen.
Compare the source and saved page contents and check for orphan objects.

**AT-TEXTAPP-03 — Session safety.** Exercise duplicates across batches,
incompatible corrections, a compatible comment, changes to the target page,
tab isolation, cancellation, and rollback after a native group failure.
Successful annotation-only changes preserve eligibility of later proposals.

**AT-TEXTAPP-04 — Visual and Adobe gates.** Render the saved PDFs and inspect
the annotation placements. Record Acrobat and InDesign results separately.
The InDesign check uses each unchanged source and its matching export and
requires exact text after `Accept` for each native correction type.

## M26.6b — Production textual application

**AT-TEXTPROD-01 — Profile and provider contract.** Launch the textual profile
with a fake transport. Verify the approved prompt, nonblank editorial context,
exact M26.4b JSON, absence of files and local diagnostics in the request, and
local batch binding. Exercise empty, mixed-validity, malformed and incomplete
replies. Repeat the multimodal launch and cost checks.

**AT-TEXTPROD-02 — Physical selection and native lifecycle.** Check one page,
an interval and the entire document. Verify whole multipage readings, inclusion
of linked outside notes and rejection of targets outside the selection. Cover
all four actions, Unicode and significant replacement spaces, and Save As and
reopen. Inspect native types, linked reasons and source page contents.

**AT-TEXTPROD-03 — Scheduling, limits and outcomes.** Exercise rate limits,
timeout retry, cancellation, document switching, duplicate and conflicting
replies, partial success and explicit limits. Verify planning and usage-based
costs separately. Confirm planning finishes before the first native change.

**AT-TEXTPROD-04 — Real model and Adobe gates.** Run user-authorized reviews on
narrative and note-bearing samples. Record response shape, editorial quality,
localization, elapsed time and usage separately. Repeat the applicable Acrobat
and InDesign checks from AT-TEXTAPP-04 on production-route annotations before
claiming interoperability.

## M27.1 — Offline Unicode audit

**AT-UNICODE-01 — Corpus and native identity.** Count native U+FFFD, private-use
codes and already recognized ligatures. Resolve the PDF resource and object,
encoded bytes, CID and GID independently of the span font name. Include a
fixture where encoded code and GID differ.

**AT-UNICODE-02 — Deterministic evidence.** Account for unique, ambiguous and
unresolved results. Cover extended and contextual GSUB rules, an ambiguous
many-to-one substitution, missing data, and an explicit native mapping.
Compare representative original glyphs visually and preserve actual source
errors and private-use characters.

**AT-UNICODE-03 — Provenance and geometry.** Demonstrate that the ledger can
attribute an entire expanded sequence to one native glyph. Record the
changes still required to reject partial glyph ranges and replay the original
geometry in production.

**AT-UNICODE-04 — Selective cost and isolation.** Measure detection, binding,
font parsing, candidate construction, projection and cache behavior on
Development, Testoa and a clean PDF. The audit never changes the production
review route or the PDFs under analysis.

## M27.2 — Textual Unicode recovery

**AT-UNICODE-05 — Verified projection.** Compare all eight PDFs to the
M27.1 oracle, including complete versus selective acquisition. Recover
15 Testoa and 1,141 Development replacements, expand the 22 standard
ligatures and conserve all six explicitly mapped PUA. Confirm byte
equality on PDFs without changes, and preserve “quel tipi” in Testoa.

**AT-UNICODE-06 — Conservative fallback.** Exercise extended ligatures,
script and context matching, same GID in distinct resources, remapped
CIDToGIDMap, ambiguous and unsupported rules, malformed fonts and bounded
decompression. Leave unproved conversions unresolved.

**AT-UNICODE-07 — Whole-glyph localization and native application.** Replay
simulated proposals through the production route and verify provenance,
valid target boundaries, one quad per glyph, whole-cluster mark geometry,
round-trip saved annotations and undo/redo. Require explicit rejection of
unrepresentable partial glyph/mark edits and unresolved Unicode. Perform
Adobe gates separately.

**AT-UNICODE-08 — Selective costs.** Measure detection, binding, font parsing,
cache behavior, projection, complete preparation and peak working set
on both anomalous and clean PDFs, separating offline prototype costs.

**AT-UNICODE-09 — Opt-in local proposal diagnostics.** Verify absent by
default, exact job/batch/slot matching, rejected and malformed proposals,
no credential or HTTP-envelope data, bounded atomic persistence and
access through the existing archive.

## M27.3 — Textual application conflicts

**AT-TEXTAPP-05 — Proven neighboring rows.** Replay all 31 archived Testoa
proposals and the two isolated targets. Confirm the cause in the native
authorization step, preserve real conflicts and the previous-snapshot
fallback, and verify the saved native groups, reasons and page streams.

## M33.1 — Tipografia e cornice

**AT-M33.1-01 — Barra superiore e superficie.** Verificare allineamento di
icona e wordmark, area vuota uniforme, chiarezza del viewer con PDF aperto e
funzionamento di menu, schede e controlli finestra. Collaudo manuale
dell’interfaccia **PASS**, confermato dall’utente. Il report distingue le
singole verifiche automatiche e le prove native documentate.

**AT-M33.1-02 — Conferma di chiusura in italiano.** Verificare «Salva»,
«Non salvare» e «Annulla». Invio seleziona Salva, Esc annulla e Non salvare
chiude senza scrivere le modifiche. **PASS** con Qt offscreen e backend
Windows. Vedere anche AT-DOC-04 e `M33_1_REPORT.md`.

## M33.2 — Icone degli strumenti

**AT-M33.2-01 — Glifi e stati.** Verificare le icone di strumenti, proprietà
e selezione del testo, il colore corrente, la trasparenza, gli stati attivo
e disabilitato e l’apertura dei selettori. Verificare la leggibilità al
100%, 125% e 150%. Collaudo manuale delle nuove icone **PASS**, confermato
dall’utente. Vedere `M33_2_REPORT.md` per le verifiche Qt e le catture.

## M28.1 — Interface polish

**AT-UI-POLISH-01 — Review descriptions.** Toggle both profiles and return
to the default. Check their purpose, submitted material and context, local
PDF and selected-page guarantees for textual review, annotations and cost.
Check that text and controls fit at the minimum and wider supported sizes.

**AT-UI-POLISH-02 — Local cursors.** From the startup screen, visit frame
edges and corners, open a PDF and a Sticky Note, use its reader and close it.
Check tool and pan cursors, release outside and inside the viewer, and close
the PDF. The ordinary pointer and text caret remain appropriate to their own
widgets. Test system window resizing on Windows separately from Qt tests.

**AT-UI-POLISH-03 — Dock separator.** Check the painted line, hover and
native drag throughout the same reserved gutter. Check adjacent widgets,
release inside and outside the gutter, change window width, then hide and
restore the dock. Repeat at a scaled DPI and verify the preserved dock width.

## M28.2 — Annotation interaction

**AT-UI-POLISH-04 — Resize corners.** At the border, within the outer
tolerance and just outside it, verify that the cursor and the drag agree.
Cover the four Text Box and Callout corners at varied zoom, rotation and
Qt scaling (100% and 150%). Check imported resizable FreeText and preserve
the opposite corner, anchor, movement, save/reopen and undo/redo.

**AT-SIDE-05 — Bidirectional selection and expansion.** Click app and
native annotations, including AI corrections with reasons and native
groups. Check one highlighted and expanded logical row, automatic sidebar
scroll without reverse navigation, stable repeated clicks, manual toggling
and delayed expansion after reopening a hidden dock. Check page/tab
changes, deletion, undo/redo and deselection.

## M29.1 — Feature freeze regressions

Run the complete automated suite with
`& .\.venv\Scripts\python.exe -m tests.run_suite` in PowerShell. The GUI and
worker-facing tests run in an engine-free pytest process. Tests that import
PyMuPDF into pytest run in another process. The union of collected node IDs
must match ordinary pytest discovery with no omissions or duplicates. Keep
the historical custom Callout appearance spike skipped.

**Full suite — PASS.** The user ran `tests.run_suite` after the isolation
fix and confirmed that every test passed except the expected historical
Callout spike skip.

Real editorial inputs are optional for ordinary runs. Configure
`FUPDF_TEST_CORPUS` with the files listed in [Contributing](CONTRIBUTING.md#corpus-editoriale-facoltativo).
Use `FUPDF_TEST_CORPUS_STRICT=1` when acceptance requires every corpus case.

The isolation guard reports the first PDF engine import stack and stops
the contaminated group after the current item's teardown. Check collection,
fixture setup and teardown, and indirect imports during a test. Verify that
the next item never runs and that a PDF import in a child process is allowed.

Repeat AT-TEXT-07 on the school proof and verify the M24 export's native
token sequence and protected expressive spacing on the novel
(AT-TEXT-07/08). Exercise the approved textual review notice and native save
flow with a simulated response (AT-UI-POLISH-01 and AT-TEXTPROD-01/02).

## M30.1 — Windows x64 release candidate v0.19.0

- **AT-RC-01 — Version and package integrity.** Check the executable's x64
  architecture, file and product versions, both ZIPs, hashes, source receipt,
  bundled license texts, and the absence of private or diagnostic artifacts.
- **AT-RC-02 — Portable runtime and isolation.** Launch the extracted binary
  from a directory outside the checkout. Render a synthetic PDF and verify the
  native dependencies' provenance and the PDF worker's process isolation.
- **AT-RC-03 — Native annotations.** Create a native annotation, save and
  reopen the PDF. Verify its native subtype and unchanged page text.
- **AT-RC-04 — Review profiles.** Open the packaged review dialog and select
  both profiles. Verify both embedded prompt resources. Keep OpenAI requests
  outside the candidate test.

The user confirmed that the Windows x64 candidate passed their manual
smoke test. See `M30_1_REPORT.md` for the detailed results and the accepted
AT-RC-03 limitation for the attachment fixture with an explicit `/PageMode`.
M29.2 is deferred and the full suite was not rerun. Clean Windows 11
qualification, additional DPI checks and manual Acrobat and InDesign
interoperability checks remain unperformed for this build.

## M23.2 — Highlight colors

### AT-HLC-01 — Creation palette

Select PDF text using the current interaction. Choose each of the five presets
beside Highlight, create, repeat, and switch document tabs. The chosen preset
is visibly checked, persists for the document session, and leaves the confirmed
text target unchanged. The native annotation is Highlight with the chosen RGB.

### AT-HLC-02 — Native recoloring and history

Select an app-created and an imported Highlight. Recolor with the same palette;
the overlay updates immediately. Undo/redo restores the exact native states.
Preserve QuadPoints, Rect, author, Unicode content, opacity, dates, popup/reply
relationships and unknown native keys. Change only /C and the new /AP; never
mutate shared original appearance streams. Other subtypes and locked/unsafe
profiles reject the color command in both service and worker.

### AT-HLC-03 — Persistence and preservation

Exercise production Save and Save As, reopen and compare native color,
geometry, metadata and unrelated Ink/Line/editorial annotations. History must
remain correct across the Save As generation barrier. Cover rotated CropBox
pages, missing/shared appearances and original custom RGB colors. Selecting a
custom color displays its swatch without selecting or applying a preset.

### AT-HLC-04 — Manual Acrobat round-trip

In Acrobat, create colored Highlights with opacity, author and comment text;
include a custom color and a multiline range. Open in fuPDF, recolor, undo/redo,
Save and Save As. Reopen both results in Acrobat: verify editable native
Highlight, exact quads, opacity, author, content and other comments. Save from
Acrobat and reopen in fuPDF. This is a separate manual gate: synthetic fixtures
and PyMuPDF reopening do not establish Acrobat interoperability. NOT RUN until
manual evidence is recorded.

## M31.1 — Multimodal localization

- **AT-MM-01 — Archived replay.** Reproduce the 40 applications and six
  discards with the original matcher, then apply all 46 unchanged proposals
  offline. Recover the six replacements and the text anchor for one comment.
  Verify distinct targets for the two repeated typos, unchanged geometry for
  the 34 prior text matches and correct fallback for the other five comments.
  **PASS**, including independent verification of the final PDF.
- **AT-MM-02 — Native persistence and bounded joins.** Reopen after Save As
  and verify native geometry, replacement text, reasons and original page
  content. Exercise synthetic columns, graphic boxes, split ligatures and
  duplicated answer labels. **PASS**. The slight overlap of rationale icons
  on printed page 257 is a non-blocking visual defect.

## M31.2 — Retire desktop structured text export

- **AT-EXPORT-01 — File menu and review entry.** Start the desktop window
  with and without an open PDF. Verify that File presents Open, Save, Save As
  and AI Review with the expected availability and that AI Review opens its
  dialog. Check that the former export action and shortcut are absent.
  **PASS**, with source startup and offscreen Qt menu checks.
- **AT-EXPORT-02 — Internal extraction and offline review.** Keep M24
  extraction and diagnostic JSON tests. Exercise both review profiles with
  simulated replies through native application and Save As. Keep PyMuPDF out
  of the Qt and engine-free pytest processes. **PASS** for the targeted
  automated cases. Five opt-in corpus cases were skipped.

## M32.1 — Native PDF derivation

- **AT-DERIVE-01 — Page contract and content.** Split at one or more valid
  breakpoints. Extract consecutive, nonconsecutive, single or all pages in
  source order without duplicates. Verify rotated and cropped geometry,
  Unicode text, embedded fonts, images, vector content and rendering.
- **AT-DERIVE-02 — Native annotations and navigation.** Verify all seven
  tools, including grouped corrections, replies, popups and appearance.
  Keep retained-page links, external links, pertinent bookmarks and
  hierarchy, page labels and metadata. Reopen in fuPDF, edit and save a
  retained annotation.
- **AT-DERIVE-03 — Live binding and transaction.** Include unsaved edits,
  keep source bytes, path and session history intact, reject stale identity
  or revision and keep PyMuPDF out of Qt. Exercise invalid destinations,
  explicit overwrite, cancellation, write failure and rollback.
- **AT-DERIVE-04 — Local editorial sample.** When available, derive three
  PDFs plus a nonconsecutive extract from the M31.1 proof. Compare native
  text, geometry and rendering and account for every relevant correction
  and its rationale. Keep the material local. **PASS** on the reconstructed
  M31.1 proof. The independent recheck confirmed 46 interventions in the three
  split files and 20 in the extract, including their rationales.

## M32.2 — Desktop split and extraction

- **AT-DERIVE-05 — Access and visual grid.** Open from File on a ready PDF.
  Resize the dialog and scroll a long document. Verify progressive small
  rasters, current annotations, physical and logical labels, cache eviction,
  cancellation on close and legible controls at 100% and 150% scaling.
- **AT-DERIVE-06 — Selection and naming.** Exercise graphical and numeric
  split, group breaks across rows, and extraction with single click, Ctrl,
  Shift, select all, clear and ranges. Reject invalid input and display the
  exact intervals and output names before committing.
- **AT-DERIVE-07 — Production path and session binding.** Perform a split
  and an extract through the UI. Include unsaved annotations, verify source
  bytes, path and history, reject stale configuration, and keep the PDF
  engine out of the Qt process.
- **AT-DERIVE-08 — Transaction feedback.** Exercise source and open-tab
  protection, destination reservation, overwrite approval, external changes,
  cancellation and supported diagnostics. Show the result and offer to open
  its folder.

## M32.2a — Manual testing follow-up

- **AT-DERIVE-09 — Empty form dictionary.** Split and extract the local
  editorial PDF with an empty /AcroForm. Preserve the dictionary, default
  appearance, resources and annotations. Under M35.1, a widget outside
  /Fields may be converted when its visual appearance can be verified.
  Reject an XFA form with content the engine cannot verify.
- **AT-DERIVE-10 — Error visibility and retry.** Verify a visible alert,
  retained selection and destination, retry, and no success report for
  unsupported structures, write or validation errors and destination
  conflicts.
- **AT-DERIVE-11 — Thumbnail scrolling.** Verify 60 logical pixels per
  wheel notch at 100% and 150%, native pixel deltas, accumulation of fine
  wheel deltas and progressive raster loading after scrolling.

## M32 — Integrated acceptance (M32.3 folded in)

- **AT-DERIVE-01–11 — PASS.** The M32.1, M32.2 and M32.2a reports record
  the existing engine, IPC, desktop and local editorial sample checks.
- **Manual Windows testing of M32.2 and M32.2a — PASS, user-confirmed.**
  The user confirmed split, extract and thumbnail scrolling. The two
  automated DPI configurations are recorded separately in the reports.
- **Adobe Acrobat and InDesign on M32 derivative PDFs — NOT RUN.**
  The M32.1 and M32.2a reports record the policy before M35.1.

## M35.1 — Permissive PDF derivation

- **AT-DERIVE-12 — Accessory structures.** Split and extract nonconsecutive
  pages from real Enfocus and tagged PDFs and a combined synthetic fixture.
  Verify that accessory references to excluded page content are removed,
  while shared page resources, print profiles and optional-content
  configurations survive. Compare native text, geometry and rendering.
- **AT-DERIVE-13 — Forms, signatures and native relationships.** Verify
  static field values and appearance, removal of certification, native
  annotations and their rationales, and safe detachment of ordinary
  replies. Reject unsafe widget conversion, broken editorial groups,
  mismatched candidates and excluded references in required content.
- **AT-DERIVE-14 — Desktop notice and diagnostic.** Verify the notice in
  the page selection dialog and exercise the real worker transaction.
  Diagnostics record structure categories and actions without page text.
- **Manual M35.1 acceptance — PASS, user-confirmed.** The Adobe Acrobat
  and InDesign gates for derived PDFs remain NOT RUN. See
  [M35.1 report](M35_1_REPORT.md).
- **Suite completa in modalità strict — PASS**, confermata dall’utente
  prima della candidata v0.20.1. Conteggi e durata non sono stati comunicati.
  Vedere [M35.2](M35_2_REPORT.md).

## M33.3 — Schermata iniziale

- **AT-M33.3-01 — Apertura e ritorno alla schermata iniziale.** Verificare
  pulsante, Ctrl+O, trascinamento, annullamento, errori di apertura,
  versione dalla configurazione e ritorno dopo la chiusura dell'ultima
  scheda. **PASS** nei test mirati, con trascinamento Qt sintetico; **PASS**
  per il collaudo manuale Windows confermato dall'utente. I dettagli e le
  scale 100%, 125% e 150% sono in `M33_3_REPORT.md`.

## M34.1 e M34.1a — Regressione della fixture

- Suite completa comunicata dall'utente: **1701 passati, 1 fallito, 1 skip
  storico previsto**. Il fallimento di AT-PERF-10 riguardava la fixture
  del test sul polling, che non inizializzava `session.deriving`.
- Dopo la correzione della sola fixture, verifica mirata **31 passati**.
  La suite completa non è stata ripetuta. Vedere `M34_1_REPORT.md`.

## M34.2 — Candidata v0.20.0 per Windows x64

Riprendere AT-RC-01–04 sulla candidata effettivamente compilata. Usare
PDF sintetici, una directory di lavoro esterna al checkout e un ambiente
sanificato. Registrare in `M34_2_REPORT.md` gli esiti e le prove residue.

- **AT-M34.2-01 — Integrità e risorse.** Verificare PE x64 Windowed,
  FileVersion, ProductVersion, configurazione, font, licenze, grafica,
  dipendenze, prompt, ZIP, inventario e assenza di materiale privato.
- **AT-M34.2-02 — Avvio e isolamento.** Verificare schermata iniziale e
  versione, apertura tramite interfaccia e argomento, rendering,
  navigazione, worker, chiusura dell'ultima scheda e conferme in italiano.
- **AT-M34.2-03 — Annotazioni e derivazione.** Creare, modificare,
  salvare e riaprire un'annotazione nativa. Dividere ed estrarre pagine
  annotate e verificare pagine, contenuto e annotazioni mantenute.
- **AT-M34.2-04 — Revisione.** Selezionare entrambi i profili dall'EXE e
  verificare i prompt nel bundle senza avviare job o richieste a pagamento.

**Esito locale.** AT-M34.2-01, AT-M34.2-03 e AT-M34.2-04 PASS.
AT-M34.2-02 PASS per avvio, due percorsi da argomento, rendering,
navigazione, conferme di chiusura e sovrascrittura di fuPDF, worker e
ritorno alla schermata iniziale.
L'apertura da interfaccia è stata completata con il selettore Qt
di ripiego. La conferma di sovrascrittura dei derivati è stata
verificata con annullamento e hash invariati. Completamento delle
azioni nei selettori nativi, drop da Esplora file, scrittura su
destinazioni esistenti, Windows pulito e prove Adobe restano NOT RUN
sulla candidata. Vedere `M34_2_REPORT.md`.

**Collaudo manuale della candidata v0.20.0 — PASS**, confermato
dall'utente. Windows 11 pulito e interoperabilità dei derivati con Adobe
Acrobat Desktop e InDesign restano **NOT RUN**.

## M34.3 — Pubblicazione stabile e installazione

- **Integrità e pubblicazione — PASS.** ZIP binario identico a M34.2,
  equivalenza dei sorgenti salvo documentazione, tag definitivo, quattro
  download pubblici con SHA-256 verificati e v0.20.0 come ultima release stabile.
- **Installazione Windows locale — PASS.** Verificati backup v0.19.0,
  avvio, versione visibile, collegamento, apertura da Esplora file e
  associazione PDF predefinita preservata. Vedere `M34_3_REPORT.md`.

## M35.4 — Candidata locale Windows x64 v0.20.1

- **AT-M35.4-01 — Verifiche statiche.** Controllare PE x64 Windowed,
  FileVersion e ProductVersion, risorse, font, prompt, licenze, dipendenze
  native, riservatezza, integrità degli ZIP e provenienza dal commit.
  Verificare che build precedenti e installazione stabile siano integre.
- **AT-M35.4-02 — Collaudo funzionale della candidata — PASS**,
  confermato dall’utente sulla candidata esatta.

## M35.5 — Pubblicazione e installazione stabile

- **AT-M35.5-01 PASS** — Release pubblica, tag, sorgenti e SHA-256 dei
  cinque download verificati.
- **AT-M35.5-02 PASS per le verifiche statiche** — Installazione, backup,
  collegamento e valori di integrazione disponibili verificati. Il
  collaudo runtime dello stabile resta a carico dell’utente.
  Vedere [M35.5](M35_5_REPORT.md).
