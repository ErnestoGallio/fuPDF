# Personal PDF Annotator — Architecture

**Status:** normative architecture for v1  
**Version:** 0.5\
**Date:** 2026-09-01

## 1. Architectural objective

Keep the GUI responsive while each open PDF is isolated in its own dedicated PyMuPDF worker process.

The architecture deliberately avoids threads for PyMuPDF because the current PyMuPDF documentation states that multithreaded use is unsupported and may cause incorrect behavior or crashes.

The GUI owns multiple independent document sessions. Each session has one persistent worker process for the lifetime of that open document.

```text
┌──────────────────────────── GUI PROCESS ────────────────────────────┐
│ PySide6                                                             │
│                                                                    │
│ MainWindow / document tabs                                         │
│   ├─ DocumentSession A ─ viewer/search/sidebar/undo state           │
│   ├─ DocumentSession B ─ viewer/search/sidebar/undo state           │
│   └─ DocumentSession C ─ viewer/search/sidebar/undo state           │
│                                                                    │
│ DocumentManager                                                    │
│ Global bounded raster-cache controller                             │
│ Per-document IPC clients                                           │
└───────────────┬────────────────┬────────────────┬───────────────────┘
                │                │                │ explicit messages
                ▼                ▼                ▼
        ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
        │ PDF WORKER A │  │ PDF WORKER B │  │ PDF WORKER C │
        │ PyMuPDF Doc A│  │ PyMuPDF Doc B│  │ PyMuPDF Doc C│
        │ sole owner   │  │ sole owner   │  │ sole owner   │
        │ bounded      │  │ bounded      │  │ bounded      │
        │ internal     │  │ internal     │  │ internal     │
        │ caches       │  │ caches       │  │ caches       │
        └──────────────┘  └──────────────┘  └──────────────┘
```

Each worker is the sole owner of its document's `Document`, `Page`, `Annot`, `DisplayList` and `TextPage` objects and performs open/close, metadata, rendering, text/search, annotation CRUD and save operations for that document only.

No PyMuPDF object crosses a process boundary.

---

## 2. Why a process, not QThread/QThreadPool

Do **not** implement rendering by putting PyMuPDF calls into `QThread`, `QRunnable`, `QThreadPool`, Python `threading`, `concurrent.futures.ThreadPoolExecutor`, or equivalent.

PyMuPDF's current documentation explicitly states that it does not support multithreaded use. The correct concurrency boundary is process isolation.

This rule is architectural and must not be relaxed as a local optimization.

Official references:

- https://pymupdf.readthedocs.io/en/latest/recipes-multiprocessing.html
- https://pymupdf.readthedocs.io/en/latest/faq/index.html

---

## 3. Proposed repository structure

```text
pdf-annotator/
│
├─ AGENTS.md
├─ PROJECT_SPEC.md
├─ ARCHITECTURE.md
├─ ACCEPTANCE_TESTS.md
├─ ROADMAP.md
├─ pyproject.toml
├─ README.md
│
├─ src/pdf_annotator/
│  ├─ __init__.py
│  ├─ main.py
│  │
│  ├─ app/
│  │  ├─ main_window.py
│  │  ├─ actions.py
│  │  ├─ app_state.py
│  │  ├─ document_manager.py
│  │  └─ document_session.py
│  │
│  ├─ ui/
│  │  ├─ annotation_toolbar.py
│  │  ├─ comments_sidebar.py
│  │  ├─ search_bar.py
│  │  ├─ status_bar.py
│  │  └─ color_palette.py
│  │
│  ├─ viewer/
│  │  ├─ pdf_view.py
│  │  ├─ page_item.py
│  │  ├─ layout_engine.py
│  │  ├─ viewport_tracker.py
│  │  ├─ coordinate_mapper.py
│  │  ├─ render_scheduler.py
│  │  └─ raster_cache.py
│  │
│  ├─ annotations/
│  │  ├─ models.py
│  │  ├─ overlay_layer.py
│  │  ├─ selection_controller.py
│  │  ├─ pen_tool.py
│  │  ├─ highlight_tool.py
│  │  ├─ freetext_tool.py
│  │  └─ callout_tool.py
│  │
│  ├─ search/
│  │  ├─ models.py
│  │  └─ controller.py
│  │
│  ├─ commands/
│  │  ├─ base.py
│  │  └─ annotation_commands.py
│  │
│  ├─ worker/
│  │  ├─ process.py
│  │  ├─ protocol.py
│  │  ├─ document_service.py
│  │  ├─ render_service.py
│  │  ├─ text_service.py
│  │  ├─ annotation_service.py
│  │  └─ save_service.py
│  │
│  └─ util/
│     ├─ logging.py
│     └─ paths.py
│
└─ tests/
   ├─ unit/
   ├─ integration/
   ├─ fixtures/
   └─ manual/
```

This structure is a target, not permission to create every file immediately. Milestones should add modules only as they become necessary.

---

## 4. Core design rules

### A-01 — One owner per open document

Every user-open PDF has exactly one persistent dedicated worker process, and only that worker may own the live session's writable `pymupdf.Document`.

A one-shot validator process is the sole exception: during full-save fallback it may open the **temporary candidate file** read-only for validation, then it terminates. It is not a second live session owner and must never mutate the session document.

The GUI owns a `DocumentSession` per tab and stores only serializable/session models:

- stable document/session id;
- canonical path and lightweight file signature/identity;
- document generation;
- confirmed/saved revision and pending mutation state;
- page count and canonical page geometry;
- viewer state (scroll position, zoom, layout, sidebar state);
- dirty state and undo/redo state;
- search state;
- annotation DTOs;
- search result DTOs;
- rendered image buffers converted to Qt images.

Closing a tab closes only its worker and releases only that session's resources.

### A-02 — Explicit IPC protocol

GUI ↔ worker communication must use typed/validated message structures, not arbitrary dictionaries scattered throughout the code.

Each request includes at least:

- request id;
- document id/generation;
- operation type;
- operation payload;
- mutation sequence/revision metadata when applicable.

Each response includes at least:

- request id;
- success/error;
- response payload;
- document id/generation;
- confirmed/saved revision where relevant.

Avoid sending live Python exceptions across IPC. Serialize an error code + concise technical message.

**No IPC operation may block the Qt GUI thread.** GUI-side send/receive/join handling must be event-driven, polled by bounded timers, or delegated to non-PyMuPDF transport helpers. Queues/channels and individual raster payloads require explicit size/count limits. A saturated channel must apply backpressure/drop stale render work rather than freeze the event loop.

### A-03 — Document identity and generations

Every open tab has a stable `document_id` / session id. Requests and responses are routed by this id.

At open, `DocumentManager` canonicalizes the path (absolute/resolved + case-normalized on Windows) and records a lightweight file signature such as size + high-resolution mtime + available file identity metadata. Only one writable session may target the same canonical/identified file.

Within a document session, reopening/reloading/replacing the underlying file increments `document_generation`. Zoom/search/render operations may use narrower generation counters where useful.

Every confirmed annotation mutation increments a monotonic `document_revision`; `saved_revision` records the revision durably saved. Pending mutations are tracked separately.

Any response for a closed document id, stale generation, stale render/search generation, or superseded request is ignored.

### A-04 — No heavy GUI work

The GUI process may perform lightweight geometry/layout calculations and Qt painting.

It must not:

- parse complete PDFs;
- render PDF pages;
- run full-document search;
- synchronously rewrite large PDF files.

### A-05 — Bounded resources

All caches, queues and raster transfers must have explicit bounds or eviction/backpressure rules.

The global raster-cache budget is distinct from total working-set memory. Account separately for resident scene/cache rasters, in-flight raster bytes and worker-side caches. Define a maximum single-raster allocation. If the ideal full-page raster does not fit, use bounded regional rendering at target density; degrade only if an individual minimum region still cannot fit its own hard limit.

### A-06 — Shared annotation/correction command and service boundary

Every tool and every permitted mutation follows this logical path:

```text
UI
  → structured annotation/edit command
  → annotation service
  → document worker
  → PyMuPDF/PDF
```

The command domain has no dependency on Qt widgets, input events or the source that submitted it. The annotation service is one logical application service: its submission boundary validates/dispatches DTOs over the existing nonblocking IPC, and its authoritative PDF implementation runs inside the owning document worker. It is not another process and does not move PyMuPDF into the GUI. Worker-side validation, mutation ordering and revision acknowledgement remain authoritative.

Conceptual creation commands are `CreateInk`, `CreateHighlight`, `CreateTextBox`, `CreateCallout`, `CreateDeleteText`, `CreateInsertText` and `CreateReplaceText`. Concrete class names are implementation details. Permitted update/delete and later undo/redo operations use the same command/service boundary. No tool may write PDF dictionaries, call a PDF API or bypass the service from a GUI event handler.

Commands carry document id/generation, request/mutation identity, tool-specific plain data and the revision/selection preconditions needed to reject stale work. Use existing IPC, canonical geometry and per-document serialization; do not introduce a second mutation queue or dirty-state model. The UI collects intent and previews confirmed geometry; the service/worker maps that intent to the native PDF representation and returns confirmed DTOs/revisions.

For text operations, a target is selection-derived data, not just a selected string:

- page index and document/generation identity;
- for Highlight/Delete/Replace, the confirmed text range and ordered quads in canonical unrotated page coordinates;
- for Insert, the confirmed text insertion boundary plus its canonical geometry, sufficient to distinguish before/after adjacent characters;
- selection/request identity and, where useful, original text as a consistency check.

The exact range/caret DTO representation is chosen with the selection implementation; it must reject an ambiguous or stale target rather than search for an arbitrary equal string elsewhere. This does not require full-document semantic extraction or an AI document model. Insert/replacement payloads remain Unicode plain text, independent of search normalization.

The same domain could later receive commands from UI interaction, local automation or an AI agent. v1 implements only the requested UI and test callers: no automation API, LLM integration, agent, semantic model or InDesign scripting. Test injection of a DTO is not permission to expose an automation feature.

This boundary is introduced in the future command/service milestone before interactive annotation tools. Completed M0 disposable probes and the M1/M2 lifecycle/viewer remain historical foundations; this extension does not require retroactive changes to their scope or code.

## 5. Worker execution model

Use **one persistent worker process per open PDF document** in v1.

Reasons:

- PyMuPDF correctness and isolation without multithreading;
- each writable document has one authoritative owner;
- independent PDFs cannot corrupt or leak state into one another;
- a slow operation in one document does not execute inside another document's worker;
- switching tabs does not require reopening the PDF.

The GUI `DocumentManager` creates a worker when a document is opened and terminates that worker when its tab is closed. A worker owns exactly one live session document. For offline review preparation (M21.2), the same worker thread may capture that state into a private immutable temporary file. A bounded extract operation may open one disposable PDF instance backed by the snapshot file, change its in-memory page tree and write to a separate extract file. The disposable instance closes before the operation returns. The source and snapshot files and the live session are preserved. No PDF objects or bytes cross GUI IPC, and no additional PDF process is started.

M21.3 adds the post-v1 analysis service. One `ReviewScheduler` per application
owns the background job loop and two staging slots. A slot materializes at most
one extract (20 MiB PDF), verifies its hash, closes the reader and releases the
file. Request serialization and the single HTTPS POST run outside Qt and the
PDF process. Responses remain tied to the snapshot and attempt that sent them.
Save pauses review IPC admission and lets the targeted review consumer claim
pending file handles before the barrier. Subsequent operations use the current
worker generation with the historical snapshot ID.

The ledger in `%LOCALAPPDATA%\fuPDF\review-jobs` stores the manifest, batch
lineage, individual attempts and validated results in atomic JSON files. The
published result for a batch is its coverage commit. The ledger can rebuild
the M20 aggregate and its separate provenance report after an interrupted
publication. Recovery by resending is explicit and uses the retained snapshot.

M21.4 starts application after closing the analysis cycle and publishing its
report. The PDF worker localizes on a disposable snapshot instance and returns
only a sealed target proof. It compares the live page's content and geometry,
reconfirms the text range or caret, and authorizes one exact command for the
current generation. The Qt bridge submits that command through
`DocumentManager` and `AnnotationService`. A subsequent Save As invalidates
the old authorization and the bridge requests a fresh confirmation after Save.

The application ledger writes mutation intent before submission and records
the adopted result separately from analysis. Proposal identity derives from
job, batch and original proposal index and is carried as the native `/NM`.
Reconciliation requires a verified native group in the same session. An absent
or unverifiable group leaves an uncertain intent and prevents automatic replay.

Each worker executes short jobs from its own priority-aware queue.

### M24.1b linear text extraction

The document worker extracts one page at a time with content-only base_textpage,
locally binds its TextPage to the page for get_text("text", sort=False), and
replaces line breaks with spaces without compressing other spacing. No RAWDICT,
paragraph reconstruction or geometric ordering is used by M24. Export only
pages with physical page/text; retain empty pages. Identity/revision checks,
private-file size/hash verification, bounded IPC and atomic asynchronous
streaming remain internal. Limits fail the export instead of dropping text.
Since M31.2 the diagnostic JSON service is called from internal tooling and
tests. The desktop window has no export action, dialog or controller for it.
The obsolete paragraph DTOs, extraction IDs and text batch subsystem are
removed. Future M24.2 can consume PageText through StructuredTextWorker.page;
no new batching interface is needed. Existing multimodal localization,
snapshot/live reconfirmation and A-06 remain unchanged.

M24.1c uses domain.structured_text.normalize_page_text only from the M24
worker adapter: alphabetic line-end hyphens are joined before existing line
flattening. Native flags, base_textpage and multimodal matching stay unchanged.

M24.1d adds transient paragraph_evidence mapping from the same TextPage's
DICT/WORDS in sort=False order. It requires exact equality of native text and
concatenated layout lines before using any newline offset; otherwise it falls
back to M24.1c. The pure paragraph_breaks classifier samples native blocks or
at most 17 adjacent compatible native lines, without introducing segments or
reordering anything. It estimates justified/left/uncertain alignment and
returns only a set of native LF positions. normalize_page_text protects these
boundaries from dehyphenation, trims only boundary-adjacent indentation/spaces
and retains a terminal LF only with evidence. No layout enters DTOs/JSON.
For justified endings, reference right margin is the median of the established
full-line cohort; tolerance is max(0.1 font sizes, 3 * 1.4826 * right-edge MAD).
The ordinary-line sample/alignment classification thresholds are unchanged.
No word count, line-width percentage or next-line indent is required for such
an ending. Its margin needs nearby compatible native support; same-baseline
fragments, unrelated typography and trailing hyphens do not authorize this
criterion. A blank next row does not suppress an independently proven ending.
Tabulated/expressively spaced text is excluded conservatively. A native page
end is not a paragraph boundary.

M24.1d boundary-space correction reuses that exact native-layout binding.
text_break_offsets returns the unchanged paragraph classification plus guarded
normalization boundaries (unreliable blocks/lines, same-baseline or backwards
fragments). A mapping mismatch guards every LF. normalize_page_text processes
original newline offsets, preserves M24.1c joins and confirmed LF trimming, and
replaces trailing ASCII spaces plus an ordinary line break with one space.
Native-line interiors, intentional indentation/tabs, wide expressive runs and
dash-edge spacing are preserved. M24.2 does not remove any source characters.

### M24.2 offline text batching

domain.text_batching consumes the unchanged minimal JSON using PageText and
rejects missing, duplicate or reordered physical pages. It neither imports the
PDF engine nor changes extraction, IPC or multimodal review. Reconstruction
returns immutable paragraphs and internal mapping in memory. Batches reference
the same paragraph objects; no parallel persistent paragraph-text store exists.
The earlier removal of paragraph/batch DTOs concerned the extraction subsystem;
this new consumer is independent of it.

Only LF closes a paragraph. Empty pages do not close pending text. A join adds
one ASCII space iff neither source edge is whitespace; original edge whitespace
is preserved, even when present on both sides. There are no lexical or layout
heuristics. SourceRange offsets index the original page string, Portion offsets
index the reconstructed paragraph string: both are Unicode character [start,
end), never UTF-8 bytes or UTF-16 units. Paragraph.separators records synthetic
space positions with no source range. Physical pages derive from portions.
Whitespace-only paragraphs retain omitted source ranges internally; LF remains
the explicit source delimiter. IDs start at 1 after empty paragraphs are omitted.

The greedy packer counts paragraph content including synthetic spaces, with no
JSON overhead or additional inter-paragraph separator. It never splits a
paragraph; each oversized paragraph stands alone. The 12,000-character default
is configurable. experiments.m24_text_batches reads a local JSON, audits exact
ordered source coverage, and writes a minimal batches preview plus an optional
content-free report. Mapping is intentionally excluded from that preview.

### M25.1 DocumentIR

domain.document_ir is an immutable typed contract with no Qt/PDF engine/API/DOCX
imports. DocumentIR has physical pages, a block table, independent body reading
order, notes/references and optional verified metadata facts. Paragraph content
is the existing M24 Paragraph object (including portions and synthetic offsets),
not a second text store. Structural child IDs express sections/lists; note
paragraph IDs are ordered by Note.content and excluded from the body order.
Note kind and document/section scope do not encode physical placement. Repeated
visible labels are permitted; document/block/note/reference IDs are unique.

Attributes reference Unicode [start,end) runs in block content, so they do not
copy text. Missing attributes are unknown. Evidence is explicit (source fact),
deterministic (a reproducible derivation) or unresolved, never an invented score.
Explicit false/None differs from unresolved. Note links are confirmed, uncertain
(optionally naming a candidate) or unresolved (no target). Structural references,
ranges, cycles and contradictory links are validated.

Normalized portions index M24 page strings; they never imply native glyph
correspondence. Provenance separately holds native page/character references,
canonical unrotated PdfQuad values and native-link state. Native character
offsets require a named text-source contract. A future transformation ledger
can reference native inputs and block-result ranges; None means unrecorded,
while an empty tuple means recorded with no transformations. M24 currently
supplies neither native links nor transformations to this default IR adapter:
an optional external M24 ledger does not populate IR provenance automatically.
No reverse inference is permitted.

domain.document_ir_m24 audits and reuses the M24 reconstruction, preserving
paragraph IDs. It prefixes IR IDs with caller-supplied document identity; IDs
never depend on batch thresholds. The CLI fallback SHA identifies the canonical
normalized extraction, not PDF file identity. Diagnostic schema_version=1 is
internal and deterministic. The body review projection calls existing
build_batches and excludes note content until M25.3; unsupported textual kinds
raise an error rather than disappearing silently. No M24 or multimodal changes.

### M25.2a native note diagnostics

domain.note_evidence holds immutable native lines/spans, placements and diagnostic
candidates; domain.note_detection combines evidence without PDF/Qt imports or
DocumentIR mutation. worker.note_evidence reuses base_textpage/EXTRACTION_FLAGS,
canonical page bounds and character_quad on the PDF owner's main thread. A
separate content-only TextPage with TEXT_COLLECT_VECTORS supplies thin stroked
separator hypotheses without get_drawings(), annotation appearances or temporary
page rotation changes. Its block numbers never replace native text block IDs.

Native offsets index content-only extractText(sort=False), Unicode [start,end),
before M24 normalization. Require equality against RAWDICT lines joined by LF;
on mismatch all native offsets on that page are unavailable. Per-line layout
offsets, geometry completeness and the mapping warning remain separate. Expanded
multi-code-point glyphs do not imply exact individual character geometry.
Reference insertion boundaries and full visible-marker ranges are distinct.

experiments.m25_note_detection owns one read-only PDF in a standalone offline
process, outside the desktop app; it introduces no worker pool, IPC or new app
operation. It rejects protected PDFs and input/output aliases. Diagnostics keep
native line/candidate order; geometry tests adjacency and lanes without sorting
reading order. Chapter and paragraph boundaries remain diagnostic hypotheses.
M24 extraction/paragraphs/batches and DocumentIR serialization remain unchanged.

M25.2a.1 adds pure domain.note_content, called by the existing detector while
grouping lines and before reference filtering/linking. Raised editorial markers
or independent body markers take precedence over internal numbering. Author
initials, quoted/list numbering and wrapped legal identifiers need contextual
and typographic support before they become content continuations.
Next-page segments require an unfinished final tail, an editorial start cue,
compatible font/size/lane, an isolated small-text foot area and exclusive native
line ownership. Initial page body text and new unowned labels are not continuations.
Ambiguous ownership is recorded separately without assigning the text.

NoteCandidate.content remains a flat ordered tuple of native placements, while
segments partitions those placements by physical page with explicit provenance.
No separate persistent text store is introduced. logical_id follows note-start
order and does not encode page number; its stability is for an immutable extraction,
not persistent identity across inserted/deleted notes. id retains the legacy
source locator for existing diagnostics and links. Schema 2 is the explicit default;
the CLI --schema-version 1 projects the prior field shape. Content-integrity
states bounded/potentially_partial/undetermined never change note/link certainty.
This is not M24 separation, DocumentIR population or a Unicode repair.

M25.2a.2 adds pure domain.note_links after reconstruction and filtering of
references owned by notes. It refines evidence/status only, then links all
plausible targets without consuming notes one-to-one. Competing targets remain
ambiguous. Endnotes retain native-order/scope constraints; same-page footnotes
use above-note and overlapping-lane evidence. A mismatching inferred chapter
scope is diagnostic, not a veto, because headings can occur late in the native
stream. No geometry sorting is introduced. Borrowed context identifies at most
two adjacent unowned native lines; no paragraph or content reconstruction changes.

### M25.2b.1 reversible note ownership projection

domain.note_projection reuses PageEvidence, Placement, NoteSegment and
NoteDiagnostics in memory. NoteProjection.original/evidence retain the original
objects; decisions retain each NoteCandidate. Ordered OwnedInterval values
partition each native page into unclassified residual and note-owned fragments.
NativeInterval offsets are Unicode code points [start,end), local to the physical
page, before all M24 normalization. Segment identity is (note id, segment index)
within an immutable extraction; logical_id remains the recognizer's identity.
Only whole verified native line ranges are owned by notes. Inter-line separators,
LF/CRLF and gaps remain residual; spaces inside a line follow its owner.

Admission evaluates native binding, explicit delimitation, physical segment
coherence, editorial cues, link labels/backlinks/positions and negative evidence.
All plausible overlapping claims, including rejected candidates and unresolved
continuation claims, block ownership. Reference-marker claims also block note
ownership. Multiple trustworthy references to one note are permitted; no first
candidate wins. Canonical decisions/conflicts/JSON order use source locators/IDs,
never geometry sorting or candidate input order.

validate_projection verifies exclusive full coverage, native order, admitted
owners/segments and preserved semantic references; reconstruct_native reassembles
from positioned residual/note slices. Structural errors raise ValueError; unsafe
candidate mappings remain unresolved with reasons. Projection JSON schema 1
stores native source text once, original line geometry/provenance and structured
locators, decisions, conflicts and per-page coverage/hash statistics. It does
not change the M25.2a diagnostic schemas 1/2 or the DocumentIR contract.

experiments.m25_note_projection is a standalone offline caller. Both note CLIs
reuse experiments.m25_note_detection.read_evidence and the existing worker
adapter, owning one read-only PDF on the main thread. There is no second PDF
extractor, app/worker operation, normalization pipeline or automatic activation.
Future native-to-M24 mappings must be recorded at normalization time with
explicit source/result contracts, removals/synthetic positions and one-to-many/
many-to-one ranges. No reverse inference from current M24 output is permitted;
the ledger and paragraph-provenance integration remain future work.

### M25.2b.2a external M24 normalization ledger

domain.normalization_ledger defines named units, source-local native ranges,
explicit stage inputs/outputs and compact interval operations. Units distinguish
native roots, unresolved inputs, intermediate buffers and actual M24 paragraphs.
copy relations preserve exact offsets; replace relations allow non-bijective
inputs/outputs. delete records an empty output boundary; insert has no textual
input and has explicit contextual boundaries. exclude distinguishes LF delimiters
and omitted whitespace paragraphs from normalization deletions.

domain.normalization_trace records decisions made by the existing normalizer
and paragraph reconstructor; it implements no normalization rules. Optional
trace/ledger keyword arguments default to None. PageText, Reconstruction,
Paragraph, Portion and TextBatch keep their contracts. Batches still reference
the same Paragraph objects; ledger.paragraph_units maps their IDs externally.
Line-joining, paragraph-edge cleanup, blank-page reduction, cross-page joining
and paragraph selection are explicit composable stages. Only roots retain input
text references; intermediate units retain length and UTF-8 hash. Formal replay
is explicit and releases intermediate buffers after their last consumer.

worker.structured_text uses the same content-only TextPage and classifier.
When enabled, text_break_offsets also collects block/line/range facts from its
existing DICT traversal, retaining them only on exact native text binding.
Explicit equality with TextPage.extractText(sort=False) establishes the shared
M25 native source contract; mismatch produces unresolved native provenance.
Layout mismatch preserves known page offsets but reports unknown block/line.
No geometry sorting, substring search or approximate alignment is introduced.

validate_ledger checks stage-local ordered input/output coverage, roots and native
bindings, deletion/insertion/exclusion semantics, hashes, DAG composition and
caller-supplied ordinary M24 outputs. native_origins composes copy offsets and
general interval relations; synthetic output has no invented native character.
Optional ledger_diagnostic returns only a small version-1 content-free summary.
No app/IPC activation, note exclusion, IR mutation or AI/multimodal changes.

### M25.2b.2b explicit projected reconstruction

domain.projected_reconstruction accepts NoteProjection plus NativeM24Context
for consecutive physical pages starting at 1. Context contains the authoritative
native source/line binding and original M24 paragraph/protected LF offsets.
worker.structured_text can capture this context only when explicitly requested;
the existing DICT traversal and content-only TextPage establish exact equality
with the M25 native contract. No approximate alignment or fallback is allowed
in this route. Ordinary callers supply neither capture nor ledger.

ProjectedReconstruction is a separate result with original projection, PageText
outputs, existing Reconstruction/TextBatch objects, ledger, per-page accounting,
boundary decisions, composed paragraph provenance and reference mappings.
domain.projected_boundaries plans exclusion zones in native order. Non-whitespace
residual lines and valid lines of rejected candidates bound each zone. Internal
exclusions are hard boundaries. Page-edge carry requires an unfinished,
unconfirmed and unprotected original boundary, sufficiently long adjacent
residual lines, compatible font/size/lane and an unindented lowercase incoming
line. Otherwise close conservatively and record uncertainty. Note-only pages
do not bridge distant body fragments. This is not a general reading-order or
paragraph recognizer; authentic continuations may be split.

The selection stage copies native residual ranges, excludes note-owned ranges
to named note sinks, and excludes unused external whitespace to a separate
separator sink. Reuse one real residual LF as the structural delimiter; insert
one with contextual anchors only when no native LF exists. CR in CRLF remains
accounted separately. Leading exclusions create no artificial empty paragraph.
Transfer original M24 boundary offsets through copy relations, add confirmed
structural delimiters, then call normalize_page_text once per selected page.
The existing reconstruct_paragraphs/build_batches complete the route. There is
no normalized-string deletion and no fragment-local alternative normalizer.

PageNormalizationTrace accepts verified intermediate units as well as roots.
NativeOriginResolver indexes a completed caller-owned ledger for repeated
interval composition; no global cache or permanent identity is introduced.
validate_projected checks projection policy/reversibility, source binding, full
selection accounting including rejected-candidate input, ledger replay, actual
page/paragraph outputs, note/body native disjointness, provenance and batch/reference
consistency. Exact reference mapping intersects native ranges with affine
composed contributions; an ambiguous/transformed mapping keeps native evidence
and an unresolved normalized position. Original link status is independent.

experiments.m25_projected_reconstruction is the only new offline caller. It
owns one read-only PDF on its main thread via read_evidence, protects source/output
aliases, verifies source hashes and writes a separate schema-1 compact diagnostic.
The result retains complete roots in memory; JSON exports paragraph provenance,
native exclusions, boundaries, notes/references and summary statistics without
duplicating native glyph geometry. There is no app operation, DocumentIR note
population, AI/multimodal activation or M25.2b.3 implementation.

### M25.2b.3 editorial DocumentIR wrapper

domain.document_ir_projected adds EditorialDocumentIR around the unchanged
DocumentIR v1. Reuse existing Block/Note/NoteReference/Provenance types; do not
add optional native-only fields or nullable reference positions to ordinary DTOs.
The wrapper retains B2b, extraction binding, body provenance bindings, admitted
note details, reference diagnostics and excluded ProjectionDecision objects.
No deep copy of native geometry, source text, candidates or ledger is made.

bind_projected records an explicit ExtractionIdentity, native page hashes and a
streamed fingerprint of compact source/reconstruction/ledger records. Binding is
to the same result instance and detects mutation of the caller-owned ledger.
Optional source_pdf_sha256 is declared caller evidence; only the offline caller
can authenticate PDF bytes. IDs and fingerprints are extraction-local, not
permanent cross-revision editorial identities.

from_projected first runs the existing B2b validator and verifies binding. The
ordinary from_m24 bridge receives the actual reconstruction, so audits mappings
without invoking reconstruction. Body Paragraph objects/portions remain shared;
new projected block IDs prevent treating ordinary paragraph identities as stable.
Core provenance holds native ranges/result intervals; BodyBinding retains exact
Contribution paths, synthetic context and discontinuities by reference.

Each admitted logical note becomes one existing Note with its original physical
segments retained in EditorialNote.original. Existing paragraph_starts divide
the M25 original_text reading view into note blocks, even across page boundaries;
native line ranges and view LF positions are explicit. These Paragraph objects
have no M24 normalized portions, and native provenance is declared separately.
Initial visible labels remain in the view and in Note.label; normalized recognizer
labels remain in original evidence. Internal list-line indices are preserved,
without inferring a new nesting/list structure. Recognizer section/scope hypotheses
do not invent SECTION blocks or a confirmed section_id.

Positioned references use the existing NoteReference boundary offset plus the
wrapper's B2b end offset and source portions. Unpositioned references remain only
in the wrapper, because the core contract requires a real block and offset.
Usable links require recognizable, unique reciprocal B1 evidence, native validity,
an exact B2b body position and an admitted target. Core LinkState is UNCERTAIN
for these automatic hypotheses; unusable core links are UNRESOLVED with no target.
Preserve original targets/competing candidates and reasons independently.
EditorialNote.reference_ids lists usable backlinks, allowing multiple references
without duplicating a note. Excluded candidates are never note content copies.

validate_editorial composes B2b replay/binding checks with unchanged core graph
validation, exact source object/text/subdivision checks and reciprocal links.
domain.document_ir_projected_json exports its own editorial schema 1 with nested
DocumentIR schema 1, compact metadata and ledger summary, never the retained
source graph or full glyph geometry. experiments.m25_editorial_ir is explicit
offline orchestration with read-only preparation and alias/hash protection.
No application, IPC, UI, review, annotation or DOCX caller enables this route.

### M25.2b.4a editorial boundary reliability

The existing note_content.internal_start is the single within-page role decision
used by note_detection before grouping/consumption. Extend it for author-initial
citation wraps after introducing words and short bibliographic page/Roman ranges.
Require a distinct raised root, no independent marker on the incoming row,
compatible font/size/lane and adjacent leading, plus bibliographic context.
The existing continuation gate still rejects headings, captions, incompatible
geometry and unsupported starts. Consumed internal starts do not create a second
candidate owner; original native order/text and exclusive ownership remain intact.

reconstruct_content distinguishes a candidate from a supported editorial start
when recording next_editorial_note_boundary. Inspect possible following tails,
including short rows and content claimed by a weak competing candidate, up to
the next supported start in native order. New evidence
possible_editorial_tail_unresolved signals editorial doubt separately from the
bounded formal-delimitation contract. B1 adds editorial_completeness_unresolved
as an explicit admission veto, even if bounded was supplied. Policy version is
m25.2b.4a-conservative-v2; detector algorithm is
m25.2b.4a-editorial-delimitation-v1. Diagnostic field schemas 1/2 are unchanged.

Changes propagate through existing B1 intervals, B2b ledger and B3 wrapper.
No downstream text repair, special IR branch, new note normalization or M24
boundary changes are introduced. Native locator IDs remain source locators;
logical ordinal IDs can change when false starts disappear and are not persistent
identities across algorithm revisions. Existing bindings must be recomputed.

domain.note_boundary_diagnostics reuses actual grouping/start/continuation
decisions to expose per-line native owners, raw prefix hypotheses, admitted
owners, unresolved claims, typography/lane/neighbour facts and stop/integrity
reasons. Its separate schema-1 offline payload omits glyph quads. The explicit
experiments.m25_note_boundaries caller supports selected physical pages and
input/output alias/hash protection. No application/worker operation activates it.

### M26.1 selective note geometry

`worker.selective_note_evidence.scan_note_geometry` runs synchronously on
the caller's PDF owner thread. The offline caller opens and closes one validated
source. Content-only TEXT and unsorted DICT bind the native text and line
inventory. The existing vector pass collects separators in canonical unrotated
coordinates. The unmodified candidate rules run provisionally over line and
span facts. The selection includes complete lines for labels, note content
and segments, references, section headings and continuation hypotheses.

On each requested page, compare native text and the complete ordered line
inventory from RAWDICT with DICT, including line identities, text, geometry and
span facts. Convert characters to canonical quads only on selected lines using
the existing glyph adapter. RAWDICT still materializes character records for
the entire requested page transiently. On a line with `geometry_acquired=False`,
`quads` is empty. On an acquired line each native Unicode offset has a slot.
A slot with value `None` indicates that exact geometry is unavailable.

The definitive detector sees hydrated candidates and preserves the full
diagnostic contract. A source/layout mismatch or a definitive placement outside
the selected inventory discards the tentative scan and restarts with the full
M25 extractor. Actual unavailable glyphs are retained as negative evidence.
Both modes return native PageEvidence and NoteDiagnostics for unchanged B1
projection and B2b reconstruction with the existing M24 native context and
ledger. B2b still fails closed on an unavailable exact native binding. The
mode is available offline without EditorialDocumentIR, app IPC or a new worker.

### M26.2a editorial ownership and uncertainty

The existing detector still produces 4a note, reference and continuation
hypotheses. B1 accepts an explicit versioned M26 policy while retaining the
default M25 policy and its diagnostic contracts. Complete ownership uses the
existing boundedness, native source and conflict checks. For a complete note
lacking a reliable reference, an independent raised footnote label or verified
endnote section can establish ownership. Each usable reference still requires a
reciprocal, unique target and an exact B2b body position.

Incomplete notes can own an initial prefix. A footnote first line requires a
raised label, the existing relative body size and lane evidence, and either
a supported reference or a nearby vector separator. An endnote first line
requires the established section and either a raised label or a supported
reference. Additional rows require
consecutive same-block wrapping, compatible size, lane and font, and an
uncontested whole native range. A fresh marker, a paragraph/list boundary,
a new block/page or a conflict ends the prefix. Complete-status decisions and
partial ownership are independent of the detector's candidate content.

`NoteProjection.intervals` is the exclusive source partition and authoritative
for separated text. Partial notes retain their original diagnostic candidates
and an owned prefix count. Uncertain residual rows carry only native interval
references, candidate identities and reasons. Tail pointers reuse the existing
4a tail evidence and need no individual geometry. B2b validates the selected
policy, proves that residual uncertainty is copied, and accounts for note
ranges using the unchanged ledger and boundary rules. M25-only serializers
and the editorial IR adapter require the M25 policy. The offline M26 benchmark
can invoke either policy with full or selective acquisition.

### M26.2b editorial layout

The explicit `layout=True` input to B2b requires the M26 projection policy.
`domain.editorial_layout` produces local decisions from retained native rows
and the bound M24 breaks. Its evidence includes a dominant prose lane, the
font and line rhythm, first-line indent, preceding closure and next-line
alignment. Short marked captions, visually distinct headings and confirmed
sequential folios can contribute structural boundaries. An uncertain note
range contributes no boundary by itself.

A compatible full unfinished tail and a lowercase, unindented entry in a
matching lane can justify continuation across a page or a note exclusion.
Blank physical pages and confirmed autonomous elements interrupt that inference.
An explicit discretionary hyphen on a supported page join is a ledger deletion.
ASCII hyphens retain their native character where compound status is unknown.

Changes to order are limited to one verified whole-line move per page.
A late heading can move above its prose when it is visibly above the eligible
lane. A leading native folio can move after the first finished paragraph when
it otherwise interrupts a verified continuation. It stays correctable as its
own paragraph. Floating elements and parallel tracks without a unique
insertion point retain their native order. No geometric global sort is used.

Selection still consumes native input in order and accounts for notes before
layout. A copy-only ledger stage exchanges two adjacent ranges in the selected
page. The validator requires exact input/output coverage, stage-local output
order and matching page identity. Normalization reuses M24 on the reordered
input, translating existing and new break offsets. B2b proves every
paragraph contribution and marker location using the unchanged native sources.
Historical entry points and ledger rules retain their default behavior.

### M26.3 editorial role views

The layout carries its existing autonomous row facts and prose lane profile
into the optional classifier. They do not enter M24/M25 serialization.
The classifier supplements these facts with isolated section and caption
cues, repeated marginal text with stable typography and position, and
adjacent Arabic or Roman folios. It uses existing rows and spans.

A view refers to a normalized paragraph and a half-open output range in its
existing paragraph provenance, or to the ordered owned intervals of a
projection note. Read text through the view on demand. Parts of a mixed
paragraph can have different roles while the paragraph and its ledger remain
identical. Composed note views include only owned intervals and preserve an
incomplete flag. Unknown roles and floating-order uncertainty remain visible.

### M26.4 minimal editorial batches

`domain.editorial_batches` consumes those views and applies the inclusion
policy at their precise ranges. An accessory view overlapping uncertain native
residual stays eligible. It serializes compact JSON with the existing
canonical encoder. The default character target follows M24 and includes
each colocated note once per batch. Exact UTF-8 JSON costs enforce the
independent byte limit, including punctuation, escaped text and metadata.
The greedy packer keeps a heading with the following block when both fit.
It splits oversized views at sentence, word or grapheme boundaries in that
order of preference. Usable marker spans remain indivisible. Stable short
IDs identify original views and distinct fragments under the same policy.

Usable M26.2a links determine `refs`. Referenced notes can repeat with the
same ID. An unlinked note goes to the fitting batch with most pages in
common, then shortest native text distance and earliest batch. Dedicated
batches carry unlinked notes without a fitting body batch and continuation
fragments of oversized notes.

Body spans refer directly to existing paragraph ledger units. Note
readings extend a local ledger branch using the original native roots and
copy operations over owned intervals. Join spaces have synthetic boundary
context. The original ledger and reconstruction stay intact. The separate
manifest holds session and extraction identity, batch membership and hashes,
and item-to-ledger ranges. M26.5 owns correction localization and M26.6
owns application integration.

### M26.4a editorial cohesion

Classify an admissible final native wrap as part of the preceding prose
view within the same paragraph. Require matching typography and syntactic
continuation within one native block, or a repeated justified lane and
regular spacing when native extraction emits consecutive single lines. Protect
explicit roles and uncertain residuals. In the layout pass, use isolated
sparse dividers, adjacent opening and closing typography, and corroborated
folio progression from both sides of a sparse page. A folio-only page is a
paragraph barrier. Use the same native rows, boundary path and normalization
trace for any changed boundaries.

The greedy packer considers a block and the union of its mandatory notes as
one unit. Flush the preceding batch if needed. A lone such unit may exceed
the character target under the hard serialized-byte ceiling. Before packing,
limit body fragments by their actual refs and note sizes. If the byte limit
cannot accommodate an indivisible marker with its complete note, allocate a
stable lead across all references to that note. Each packed note fragment
declares `fragment: true`, has its own range and ID, and shares the original
note identity in the manifest. `partial: true` still describes original
editorial ownership. Reject an unrepresentable marker/note combination.
Every payload is closed over its refs, even under reduced budgets.

### M26.4b normalization of bound readings

Before `_Reading` enters packing, reuse M24's alphabetic hyphen rule and the
existing ledger writer on the M26.3 view and owned note ranges. Remove ASCII
edge whitespace and collapse ASCII runs around traced line or page joins.
Prefer an existing native space and retain in-line runs and typographic
Unicode spaces. Verify the native edges before treating an ASCII or Unicode
discretionary hyphen as a line wrap. Remove a verified discretionary hyphen.
For ASCII, require corroboration from repeated unhyphenated document text and
no opposite compound attestation before deleting the mark. Otherwise remove
only the layout space. Preserve reference and retained uncertain intervals.

Changed slices have a local output unit in an additive ledger stage with
explicit copies and deletions. Translate fragment and reference offsets at
preparation time while retaining exact page attribution. Keep unresolved
U+FFFD in text. The local manifest records their item-relative offsets, which
can be composed through the ledger. This layer leaves the native roots,
M24 output, editorial reconstruction and JSON schema unchanged.

### M26.5 deterministic localization on a sent snapshot

The offline owner opens and hashes immutable PDF bytes. It reproduces the
manifest and payloads from those bytes and validates the existing ledger
once. Each proposal is bound to document, session, extraction and exact
sent batch bytes by its local caller. The proposed item id selects the
only searchable text. Exact matching checks immediate contexts even for
unique quotes. A second pass allows only NFC equivalence with mapped
grapheme boundaries. Insert uses a uniquely matching context boundary.

Localization composes the selected range through `NativeOriginResolver`.
Keep spans in reading order, preserve discontinuities, and reject an
unresolved character or opaque transform. A synthetic space can provide
context but has no independent quad. The worker reuses bound M26.1 rows
and hydrates missing geometry on demand, replaying native TEXT and the
RAWDICT inventory. The same canonical glyph-quad and Caret edge rules
apply. A bounded local cache retains recent pages and rows.

Keep matched text, native spans, verified geometry and native
representability separate. Corrections must fit the existing single-page
native target contract and have a safe range or single Caret boundary.
Whole-item comments can use M20 page fallback when a single page is known.
A stable native target key supports conflict detection across batches.
There are no PDF mutations in the offline resolver.

### M26.6a simulated textual application

An internal `ReviewApplicationBridge` entry point uses the existing review
scheduler, snapshot store, worker client and Qt mutation handoff. Each review
prepares its complete M26 extraction and batching once in the owning worker.
Preparation and each batch reply may open a single disposable read-only PDF
on that thread. Close it before returning. The worker retains the local
ledger, batch bindings and bounded geometry cache until snapshot release or
document shutdown. Transport exact batch bytes and SHA-256 to the simulator
on demand and return compact outcomes. Native ranges and localization
geometry stay in the worker until conversion to ordinary command targets.

Plan across all replies before the first mutation. Equivalent native targets
and operations are applied once. Withhold all incompatible corrections for a
shared range or Caret. Editorial comments can coexist with corrections.
Preserve diagnostics for rejected and multipage operations. The existing
single-page M20 fallback applies only to comments.

Bind the job to the snapshot stamp, document id, generation, file identity
and page xref order. Compare the targeted page's canonical geometry, content
streams and effective resource graph with the snapshot at confirmation and
again at dispatch. Annotation-only edits preserve the binding. A changed
source, page tree or target page stops further application. The existing
one-use worker permit authorizes normal M19 commands and transaction rollback.
Cancellation stops new application and preserves acknowledged history.

### M26.6b production textual review

The `textual` profile uses the existing scheduler, credentials and Responses
transport. The PDF owner prepares once from the snapshot. Classification and
normalization use document-wide evidence locally. Before packing, keep whole
editorial readings that intersect the physical pages, notes physically
intersecting the interval and notes referenced by retained readings. Existing
fragmentation rules still apply. Write eligibility depends on the resolved
native target page, checked again at confirmation.

The scheduler sends the dedicated instructions, nonblank editorial context in
its own message and M26.4b JSON in a separate message. The Responses schema
describes the `proposals` envelope. M26.5 validates each proposal against
the locally bound identity and hash. No provider call holds the PDF worker.
The existing rate controller bounds concurrent attempts. Textual token
reservations do not calibrate the multimodal per-page estimator.

Provider requests settle before localization and the shared conflict plan.
Failed batches have an explicit outcome. Complete replies can still yield
annotations. Cancellation drains admitted calls and stops new mutations.
The textual report records batch and attempt status, usage and application
outcomes. The planning estimate uses prepared payload sizes and per-batch
prompt, schema and output allowances. Usage-based cost is separate.

### M27.1 Unicode audit

The standalone audit binds content-stream codes through the scoped font
resource, Encoding CMap, CID and CIDToGIDMap, then compares the result with
PyMuPDF trace and native extraction. Font names only corroborate that binding.
The audit does not add a worker request, runtime dependency or new PDF writer.

Evaluate a sparse reading projection for a future implementation. Preserve
the native page, line, offset and geometry identity. Represent each recovered
sequence as one ledger replacement of the original native range. Verify the
entire recovered sequence at match boundaries, and obtain geometry from the
native range once. An interior boundary in a single recovered glyph is
unrepresentable. Hold the projection and any font evidence in the owning
worker for the lifetime of the snapshot. Acquire additional source evidence
on anomalous pages only. See `M27_1_REPORT.md` for measured costs and open gates.

### M27.2 Unicode projection and proposals

On the existing snapshot owner, the M26.1 pre-read finds unresolved Unicode
and known presentation ligatures. Reuse RAWDICT where the note pass already
needs it and acquire additional evidence only on flagged pages. Resolve
scoped fonts and CID mappings through the owning MuPDF document, using
pypdf to tokenize bounded content streams. Use fontTools lazily on relevant
embedded programs. Cache program evidence and positive and negative
decisions for that snapshot's preparation, then release the parser data.

Preserve note ownership, line geometry and reconstruction identities on the
native branch. Apply the sparse Unicode projection to the bound body and
note readings before editorial normalization and packing. Use typed
replacement evidence on the existing ledger. An atom may not be split by a
packing boundary or by a correction endpoint. The localizer verifies the
sent text and native range, deduplicates native geometry and admits a
recovered mark without its own quad only with the proven base in the
target. Unverified ranges retain the existing refusal paths.

When explicitly enabled for a textual job, archive sanitized proposal
fields separately from the overall report. Bind rows to the exact job,
snapshot, extraction, batch digest and slot. The artifact is local and
retains proposals even when localization or application rejects them.

For textual range corrections, the one-use native permit can compare two
verified targets from the same snapshot and plan. Disjoint ranges on distinct
native rows may share only the vertical edges of quad bounds. Keep conflicts
on the same row, overlaps reaching either vertical midpoint, real native
range overlaps and the existing geometric guard when proof is unavailable.

### 5.1 Intra-document priority classes

1. `VISIBLE_RENDER` — current visible page(s)
2. `INTERACTION` — annotation CRUD, text selection needed for active gesture
3. `PREFETCH_RENDER` — nearby pages
4. `SEARCH_SLICE` — one/few pages of an active search
5. `MAINTENANCE` — cache cleanup, non-urgent metadata

A long operation must be decomposed when possible. In particular, full-document search must run page-by-page or in small slices so visible rendering can interleave.

Do not attempt to interrupt an individual MuPDF page render halfway through. Instead prevent obsolete queued work from starting and discard stale completed results.

### 5.2 Active vs inactive document policy

The active document tab receives system-level priority.

For the active document:

- visible rendering is scheduled immediately;
- limited nearby prefetch is allowed;
- active search slices may proceed when they do not delay visible rendering.

For inactive documents:

- do not schedule speculative page prefetch;
- do not keep high-resolution raster pages merely for convenience;
- retain only the minimum state/caches needed for fast restoration;
- background work must not consume enough CPU or memory to degrade the active tab.

The worker process itself remains alive while its tab remains open. Do not close/reopen inactive documents merely to reduce memory.

### 5.3 Cross-document scheduling

Because workers are independent processes, priority must also be enforced in the GUI-side scheduler/document manager. Do not flood every worker with background work at once.

The design must remain correct when several documents are open and requests/responses arrive interleaved.

---

## 6. Rendering pipeline

### 6.1 Page geometry first

On open, worker returns lightweight page metadata sufficient for layout using the canonical coordinate contract:

```python
PageGeometry(
    page_index: int,
    width_pt: float,      # canonical unrotated PyMuPDF page-space width
    height_pt: float,     # canonical unrotated PyMuPDF page-space height
    rotation: int,        # 0/90/180/270 display rotation
    cropbox: PdfRect,
    mediabox: PdfRect,
)
```

The GUI immediately creates virtual page placeholders without rasterizing every page.

`width_pt`/`height_pt` and all DTO annotation geometry use the **unrotated PyMuPDF page coordinate space**. Display rotation, scene placement, zoom and device-pixel ratio are separate transforms owned by `coordinate_mapper.py`.

### 6.2 Virtualized scene

The viewer should use Qt graphics/view primitives (e.g. `QGraphicsView`/`QGraphicsScene` or an equivalent custom virtualized widget) so only nearby pages have raster items.

The layout engine knows the rectangle of every page at the current zoom/layout, but raster images exist only near the viewport.

### 6.3 Render request

A render key should contain at least:

```text
(document_id, document_generation, page_index, render_scale_bucket)
```

The scheduler also associates a request/generation id so obsolete responses are rejectable.

At ordinary zoom, a key without a region identifies a full-page raster. When the estimated ideal full-page RGB raster would exceed the single-raster limit, the scheduler uses deterministic page-local regions at the ideal density. A regional key additionally identifies its stable region. Layout is not part of either key because the same page raster is reusable across layout modes.

Regional rectangles are transient display-space derivatives of canonical unrotated page geometry and page rotation. They are never persisted as PDF geometry. The worker receives a bounded clip in the coordinate space required by the pinned `Page.get_pixmap()` API and returns the exact rendered coverage; annotation/text geometry continues to use canonical unrotated coordinates independently.

### 6.3.1 Full-page versus regional rendering

The mode decision is demand based:

1. compute ideal density from geometric zoom, DPR and the active supersampling profile;
2. estimate the full-page opaque RGB allocation at that density;
3. use a full-page raster when it fits the tested single-raster limit;
4. otherwise render only deterministic regions needed by the visible viewport and limited adjacent prefetch.

The decision is deterministic for page geometry and density, so it does not oscillate with viewport motion. Definitive regional rasters are never intentionally upscaled beyond their target density. During debounce or a missing-region transition, a compatible older full-page raster may be painted temporarily as a preview.

### 6.4 Rendering annotations

Default page rendering should use `annots=False` where practical so page content and interactive annotation overlays are conceptually separate.

PyMuPDF supports suppressing annotations during `Page.get_pixmap(..., annots=False)`.

The application owns visual overlays for the seven annotation/correction tools while they are interactive. A correction preview follows its confirmed text target and is not its saved PDF encoding. Existing unsupported annotations may use a worker-produced annotation preview or another documented fallback; they must never be accidentally deleted or flattened.

Do not solve annotation interactivity by baking annotations into the page raster.

Official reference:

- https://pymupdf.readthedocs.io/en/latest/recipes-images.html#how-to-create-or-suppress-annotation-images

### 6.5 Pixmap format

Render ordinary opaque pages as RGB with alpha disabled.

PyMuPDF documentation notes that omitting alpha reduces RGB pixmap memory by about 25% and can reduce processing work.

### 6.6 GUI image transport

Start with the simplest correct bounded IPC transport for rendered pixel data.

Requirements:

- no temporary image files;
- data is transferred in memory;
- GUI safely owns/copies/adopts the final buffer for the full `QImage` lifetime;
- message includes width, height, stride/format and render key;
- each raster payload is checked against a maximum single-message/single-raster size;
- total raster bytes queued/in transit are bounded;
- obsolete render payloads may be discarded before GUI adoption;
- send/receive and shutdown never block the Qt event loop.

Do **not** prematurely implement shared-memory complexity. If profiling later proves copies are a material bottleneck, introduce a transport abstraction and optimize separately.

### 6.7 DisplayList cache

Inside the worker, `Page.get_displaylist()` / `DisplayList.get_pixmap()` may be used as a bounded parse/render cache **only after profiling shows value**.

If DisplayList is used for the base page raster, its construction/render path must explicitly exclude annotations using the verified pinned PyMuPDF API so it remains consistent with §6.4 (`annots=False` semantics). If that cannot be guaranteed cleanly, do not use DisplayList for the base raster.

DisplayLists must not be shared across processes or threads and must have an independent bounded LRU/equivalent policy.

Official reference:

- https://pymupdf.readthedocs.io/en/latest/displaylist.html

---

## 7. Raster cache and prefetch

### 7.1 GUI raster cache

Cache QImages/QPixmaps under a **global application resident-raster budget**, currently 128 MiB across all open documents.

Every cache key includes `document_id` so raster data can never collide across tabs.

Cache/resource cost is byte based, approximately:

```text
bytes = bytes_per_line * height
```

not number of pages.

The budget accounting must include app-controlled raster images still referenced by the scene/view even if they have been evicted from the lookup cache. Track in-flight raster bytes separately and cap them.

Define `MAX_SINGLE_RASTER_BYTES` (16 MiB after M3 measurement). If the ideal full-page render would exceed it, retain the requested geometric zoom and density but switch to deterministic bounded regions. Full-page and regional entries compete in this same cache and the same in-flight budget. Never allocate an oversized full-page or regional raster; resolution degradation is only the final fallback if an individual minimum region cannot fit.

On tab deactivation, aggressively release that document's high-resolution rasters while retaining at most a small restoration set according to profiling.

### 7.2 Prefetch policy

Render first:

- all pages intersecting viewport;
- then one row/spread immediately ahead in scroll direction;
- then one row/spread behind.

For a page in regional mode this means all regions intersecting its visible clip first, followed by a small deterministic adjacent band in the scroll direction. Do not prefetch the rest of a highly zoomed page.

The exact window may be tuned, but it must remain small.

### 7.3 Fast scrolling

When scroll velocity is high:

- stop expanding prefetch aggressively;
- cancel/skip queued pages no longer near viewport;
- prioritize the eventual destination.

### 7.4 Zoom

Zoom has two layers:

1. **geometric zoom** — immediate Qt transform/UI percentage, allowed across the product zoom range;
2. **raster render scale** — bounded by memory/single-raster policy and quantized/debounced for definitive rerenders.

During input, scale the current raster immediately. After debounce, request the ideal full-page raster when it fits or the required deterministic regions at target density. High-DPI device pixel ratio affects raster density, not canonical PDF geometry. Do not multiply rotation/CropBox, regional boundaries or DPR into persistent annotation coordinates. The future text layer remains independent of both full-page and regional rasterization.

## 8. Layout engine

`layout_engine.py` is pure geometry and should be heavily unit-tested.

Inputs:

- page dimensions;
- zoom;
- viewport width if needed for centering;
- mode: `SINGLE`, `DOUBLE`, `DOUBLE_COVER`;
- gaps/margins.

Outputs:

- scene rectangle for each page;
- row/spread membership;
- total scene bounds;
- page anchor utilities.

No PDF calls inside the layout engine.

### Double layout

```text
row 0: page 0, page 1
row 1: page 2, page 3
```

### Double with cover

```text
row 0: page 0 centered/single
row 1: page 1, page 2
row 2: page 3, page 4
```

Use zero-based indexing internally; UI displays page numbers as one-based.

---

## 9. Coordinate system

This is a high-risk architectural contract and must be centralized.

### 9.1 Canonical PDF page space

All cross-process annotation/text-selection DTO geometry uses **PyMuPDF's unrotated page coordinate space**:

- unit: point (1/72 inch);
- origin: top-left;
- +X right;
- +Y down;
- independent of viewer zoom and device-pixel ratio;
- page API coordinates are unrotated unless an explicitly documented PyMuPDF API says otherwise;
- CropBox/MediaBox values are retained explicitly; visible bounds and offsets are verified against fixtures in M0.

### 9.2 Transform chain

`coordinate_mapper.py` owns the only supported transforms among:

```text
Qt viewport logical coordinates
      ↕
scene coordinates
      ↕
displayed page-local coordinates (rotation applied)
      ↕
canonical unrotated PyMuPDF page coordinates
```

It must account for:

- scene placement/margins;
- geometric zoom;
- page rotation 0/90/180/270;
- CropBox origin/offset and page rect semantics;
- mixed page sizes;
- Qt device-pixel ratio only when converting to/from raster pixels.

Annotation tools, hit testing, search overlays and sidebar navigation must call this mapper rather than reproducing transform math.

Tests must include 0/90/180/270 rotation, non-trivial CropBox offsets and combined rotation+CropBox cases with independent expected coordinates.

## 10. Annotation model

Use serializable data-transfer models independent of PyMuPDF objects. Distinguish annotations/reports (Ink, Highlight, Text Box, Callout) from applicable editorial corrections (Delete Text / Strikethrough, Insert Text, Replace Text). Domain kind expresses the intended tool semantics; it must not be inferred from one PDF subtype alone.

Conceptual model:

```python
AnnotationModel(
    app_id: str,           # stable for app-created annotations
    pdf_nm: str | None,    # PDF /NM when unique/available
    xref: int | None,      # session locator only; never permanent identity
    page_index: int,
    kind: AnnotationKind,
    rect: PdfRect,
    text: str | None,
    stroke_color: Color | None,
    fill_color: Color | None,
    opacity: float,
    geometry: ...,
    origin: AnnotationOrigin,   # APP / EXTERNAL
    readonly: bool = False,
)
```

For supported annotation types store the geometry needed for Qt overlay painting:

- Ink: list of point sequences;
- Existing Line (M23.1): two ordered endpoints in inventory geometry, with
  native line endings and border/color properties in the inventory style;
- Highlight: ordered quads;
- FreeText: rectangle plus fixed Base-14 font family and PDF-point size;
- Callout: text rectangle + callout points;
- Delete Text: confirmed original range and ordered text quads;
- Insert Text: confirmed text insertion boundary/canonical geometry and inserted plain text;
- Replace Text: confirmed original range/quads and replacement plain text.

Text targets follow A-06. Exact PDF locators and any associated-object relationships for corrections are selected by the encoding spike, not prescribed by these DTO examples. If a validated encoding uses several objects, expose one logical correction with stable identity for selection, sidebar, deletion, persistence and undo/redo; never leave independent fragments or identify it only by a transient xref.

App-created annotations receive a unique stable PDF annotation name (`/NM`) when supported. External annotations with missing/duplicate `/NM` receive a session identity; `xref` may assist mapping inside one open generation but is not a durable identity.

Untouched external annotations are preserved in place and must not be reconstructed merely to normalize them. External supported annotations are editable only when all materially relevant properties can be represented without loss; otherwise DTO marks them read-only.

## 11. Annotation implementation

All implementations below are adapters behind A-06. UI previews and gestures produce structured commands; only the worker's annotation service implements the PDF-specific behavior.

### Ink

Use PyMuPDF `Page.add_ink_annot()`.

GUI previews the mouse path as a Qt overlay. The final path is converted once to canonical coordinates and submitted as `CreateInk` through the annotation service to the worker.

App-created Ink may be moved only through an explicit `MoveInk` command carrying a canonical translation delta. During drag, the GUI paints a translated overlay only and sends no IPC. On release, the worker applies one serialized mutation to the native `/Ink` geometry. The translation is clamped as one vector so the complete path remains on its originating page; no point-wise clipping, cross-page transfer or shape deformation is allowed. PyMuPDF 1.28 exposes Ink vertices as read-only and does not translate an Ink rectangle, so the app-owned adapter may replace the underlying `/Ink` object while preserving the stable app `annotation_id` and `/NM`, complete path topology and Ink style. `xref` remains a generation-local locator, not identity.

### Existing native Line (M23.1)

Reuse `EditExternalAnnotation(MOVE)` and `DeleteExternalAnnotation`, the
capability-driven native gesture, bounded native appearance cache and exact
native history snapshots. Hit-test the canonical endpoints in viewport space
with a screen-pixel tolerance. Mouse movement paints a rigid translated native
appearance locally; release submits one mutation through A-06.

The worker translates `/L` and `/Rect` in place, updating only `/M` otherwise.
It never calls `Annot.update()` or replaces the Line/AP, so authored line
endings, captions, resources, colors and metadata survive. The existing
transaction restores the native dictionary on adapter or post-write adoption
failure. Existing generation/revision/save barriers apply. The pinned
`Annot.get_pixmap()` includes page rotation: Line appearance coverage is
derotated to canonical coordinates while its pixels remain display-oriented.

M23.1 explicitly authorizes this preserving translation independently of the
historical M15.1 release registry; it does not add a fabricated Acrobat gate
entry. Manual Acrobat Line interoperability remains a separate unrun gate.

### Highlight

Do not implement as a rectangle.

The worker must derive actual text geometry and create `Page.add_highlight_annot()` from quads.

For text marker annotations, PyMuPDF documentation recommends quadrilateral geometry, including for rotated/non-horizontal text.

Official references:

- https://pymupdf.readthedocs.io/en/latest/page.html
- https://pymupdf.readthedocs.io/en/latest/faq/index.html

### FreeText box

Use the verified PyMuPDF 1.28.x FreeText API path that can persist independent fill and border colors.

The **user model remains plain text**. If PyMuPDF requires `richtext=True` to achieve the appearance, worker code must safely HTML/XML-escape user text and generate a fixed internal style wrapper. No arbitrary rich-text input or formatting controls are exposed. The only exposed font values are Helvetica, Times and Courier at 6–72 PDF points; map them consistently through the fixed `/DA` and `/RC` appearance path without system-font discovery or arbitrary embedding.

Before commit/update, verify that the requested fixed font/style fits inside the rectangle. If the saved appearance would clip text, reject confirmation/update with an overflow result; do not silently lose visible text.

Normal UI focus/tool/tab changes request the same confirmation path as `Ctrl+Enter`; only `Esc` discards editor state. An unsuccessful confirmation restores or retains its editable state and a completed request cannot be submitted twice by repeated focus events.

Move/resize keeps the Qt preview authoritative until its request resolves: while pending, suppress the old confirmed overlay and paint the proposed geometry; success replaces it with the returned model and failure/staleness restores the prior model. A typed `TransferFreeText` moves an app-created FreeText between pages in the same document as one worker mutation: add the destination annotation with the preserved app identity/`/NM`, then remove the source, rolling back the destination on failure. The target rectangle is fully valid for its destination page; no cross-document transfer is permitted.

### FreeText callout

Use the verified PyMuPDF 1.28.x FreeText callout path with real callout geometry and independent fill/border-line color.

The user model remains plain text; the same fixed escaped internal rich-text serialization rule as FreeText box applies when technically required.

The callout must remain one FreeText PDF annotation with native callout geometry/intent, not a separate line plus text box baked into page content.

Validate text fit before commit/update and reject silent overflow.

### Editorial corrections: required meaning, encoding to validate

- **Delete Text / Strikethrough:** a native StrikeOut comment requesting removal of the selected range, with ordered text quads. It must be recognized as Strikethrough Text by Acrobat and by InDesign with working `Accept`.
- **Insert Text:** a native comment requesting insertion of its Unicode plain text at the confirmed text boundary. Its concrete PDF representation remains undecided until the spike.
- **Replace Text:** a native comment requesting replacement of the confirmed range with its Unicode plain text. Neither its dictionary layout nor a combination of PDF objects is assumed to provide this meaning until verified.

These operations never edit original PDF page content. A Text Box, Callout, painted line or an unverified set of independent annotations is not a semantic substitute. No flattening is allowed.

The future encoding spike must produce disposable samples with the pinned PyMuPDF writer, inspect/reopen them, compare with Acrobat-authored reference comments where useful, and run the Acrobat and InDesign type/`Accept` gates. An Acrobat reference is evidence to investigate, not an encoding specification or proof that InDesign will accept our output.

Prefer the verified public API. Any necessary low-level dictionary manipulation stays in a small documented worker adapter with focused persistence, grouping, geometry, text and preservation tests. Do not add a PDF library without a demonstrated need and an explicit dependency decision. If native interoperable encoding cannot be established, stop the affected tools before production implementation and report the blocker; do not silently downgrade their semantics.

If the verified encoding spans associated objects, creation/deletion and undo/redo must treat the whole correction as one logical mutation. Confirmation occurs only for a coherent complete result; a partial failure must not leave an orphaned fragment reported as a successful correction or clean save.

## 12. Text extraction and selection targets

The worker maintains a small bounded `TextPage`/text-geometry cache for visible/recent pages.

Selection contract:

- a gesture is confined to the page where it starts; no multi-page highlight gesture in v1;
- GUI converts drag endpoints to canonical unrotated page coordinates;
- worker resolves endpoints to actual character/caret positions using text geometry, not a rectangular marquee alone;
- reverse drag produces the same logical character range with reversed endpoints;
- worker returns exact selected text plus **ordered quads**;
- GUI previews those exact quads;
- commit creates the Highlight annotation from the same confirmed quads/request identity;
- stale delayed selection results are discarded by gesture/request generation.

For `two_columns.pdf`, tests define exact endpoint/range expectations. A gesture whose endpoints are in the same column must not select intervening text from another column merely because bounding rectangles overlap.

If the pointer leaves the starting page, clamp/continue selection only within that starting page until release. Do not silently create a cross-page selection.

Exact extraction implementation may use words/spans/chars, but selection semantics are acceptance-test driven.

Delete Text and Replace Text reuse this single-page confirmed range/quads contract; they must not invent a second rectangular selection model. Insert Text resolves a boundary between text characters and returns an unambiguous target with canonical geometry. Its precise placement interaction is finalized in the interactive correction milestone using fixture expectations for before/after positions, repeated text and line boundaries. Image-only pages offer no fabricated insertion/range targets and no OCR fallback.

The confirmed target and its request/generation identity pass through A-06 for preview and commit. Do not recompute a different range from the plain-text payload at commit time.

## 13. Search architecture

Search is on-demand and progressive.

### 13.1 Query lifecycle

Every new query gets a `search_generation`.

Results from earlier generations are discarded.

### 13.2 Worker slicing

Do not run one blocking loop across hundreds of pages that prevents visible render jobs from running.

Search one page or a small batch, enqueue continuation, and allow higher-priority render/interaction jobs between slices.

### 13.3 Unicode matching

For v1, normalize both query and extracted searchable text with Unicode **NFKC**, then compare using Unicode `casefold()`.

Do not strip diacritics. Preserve a mapping from normalized-match indices back to original text character geometry so result highlights target the original PDF text.

Results are emitted in document/page text order. While search is incomplete, total count is provisional. Next/previous may traverse known results, but global wrap is enabled only after all pages for the current query have completed.

### 13.4 Search overlays

Search highlights are Qt-only ephemeral overlays.

They are not PDF annotations and never make the document dirty.

---

## 14. Sidebar architecture

The sidebar remains a native right-hand Qt dock. Its separator uses a reserved
layout gutter with a centered line, keeping the native hit test, resize limits
and width restoration together. The outer frameless window exposes resize
cursors on the edge and corner widgets occupying its margins, with system
resize initiated from those same regions. The top-level window never sets a
frame resize cursor for its children to inherit. Viewer tool and hover cursors
are local to the viewport, while the Sticky Note reader and its text editor
use their own cursors.

The sidebar consumes the same annotation models used by overlays.

It includes all seven domain kinds, representing an editorial correction as one logical entry even when its verified native encoding has associated objects. Insert/replacement text and target excerpts come from the same DTO; unsupported or unsafe-to-map external corrections remain read-only.

It must not independently rescan the PDF.

Worker emits/returns updated annotation lists after:

- open;
- create;
- update;
- delete;
- save/reload if ids/xrefs change.

Sidebar click calls a navigation service using page index + annotation geometry.

The active session carries the selected logical annotation ID and any
unconsumed expansion requested by a PDF-page click. The sidebar consumes
that request when the relevant row exists and the dock is visible. Updating
the list selection programmatically suppresses navigation back to the PDF.
Rebuilding rows or resolving asynchronous detail preserves the selected
logical ID and uses the existing reply grouping and detail channel.

FreeText and Callout use the same screen-space corner hit when determining
the hover cursor and when starting the gesture. Measure the tolerance in
logical Qt pixels after mapping the canonical corners into the viewport.
The gesture records the canonical corner and uses pointer displacement
from the initial grab to resize along that corner's axes.

---

## 15. Undo/redo

Undo/redo is semantic-command based and isolated per `DocumentSession`.

### 15.1 Mutation ordering

Each mutation request has a per-document sequence id. The worker processes mutation commands serially and acknowledges each with a new monotonic `document_revision` plus resulting annotation DTO(s).

GUI distinguishes:

- `pending_mutations`;
- `confirmed_revision`;
- `saved_revision`.

A command is added to durable undo history only after confirmation. Undo/redo themselves are serialized mutations and increment revision.

### 15.2 Save barrier

A Save request is enqueued as a barrier after all earlier mutation requests for that document. It identifies the revision being saved. A Save result reports `saved_revision`.

If a new mutation was submitted/confirmed after the save barrier, the tab remains dirty even when that Save succeeds.

### 15.3 Command scope

Support inverse semantic state for allowed app-created operations through A-06: create/delete, Ink move, TextBox move/resize/text/color, Callout box/anchor move/resize/text/color. Highlight and the three editorial correction kinds are create/delete only in v1. Undo/redo of a correction preserves its complete native meaning, original target and inserted/replacement text; it never modifies base PDF text or another document's history.

Text-editor-local Ctrl+Z/Delete takes precedence while editing text and must not accidentally dispatch document annotation commands.

## 16. Save strategy

Worker is the live document save authority. Save operations are revision barriers and must first perform the same-file/external-change checks described below.

### 16.1 File identity / external modification

At open and after each successful save, record canonical path plus a lightweight file signature (at least size and high-resolution mtime; include available file identity metadata where practical).

Before Save/Save As overwrite, compare the on-disk target with the expected identity/signature. If it changed externally, abort without overwriting and report a controlled conflict. Continuous file watching or merge is not required.

Only one writable app session may target a canonical/identified source. Reopening an already-open source activates its existing tab. Save As to another open writable document is rejected.

### 16.2 Save in place — incremental path

1. Save is ordered after all earlier mutation commands.
2. Capture the confirmed `target_revision`.
3. Verify source file identity/signature has not unexpectedly changed.
4. If `Document.can_save_incrementally()` is true, perform incremental save using the verified supported API.
5. Refresh file signature and report `saved_revision=target_revision` only after success.

Incremental save is not promised to be crash-atomic; do not claim otherwise.

### 16.3 Save in place — safe full-save fallback

When incremental save is unavailable:

1. create a unique temporary sibling candidate in the same directory;
2. while the live `Document` is still open, save the full confirmed `target_revision` to the candidate;
3. invoke a short-lived validation process that opens **only the candidate**, checks successful parse, expected page count and required smoke invariants, then exits;
4. if writing/validation fails, keep the live document untouched and dirty; delete invalid temporary output when safe;
5. once a candidate is validated and replacement is ready, close the live PyMuPDF `Document` to release Windows file handles;
6. atomically replace the target with `os.replace()` where supported by the filesystem;
7. reopen the final target in the same persistent worker, rebuild session locators/annotation mappings as necessary, increment `document_generation`, refresh file signature, and report `saved_revision`;
8. if replacement fails after the live document was closed, **retain the validated candidate as recovery data**, reopen a recoverable backing document if possible, keep the logical session dirty, and report the recovery path/state. Never silently delete the only copy containing the confirmed changes.

M0 must spike-test the Windows handle/replacement/reopen sequence before production save code is built.

### 16.4 Save As

1. reject destinations already open in another writable tab;
2. if destination exists, require explicit overwrite confirmation from the UI before worker write;
3. write to a unique temporary sibling candidate near the destination;
4. validate candidate in the short-lived validation process;
5. replace/create the destination only after validation;
6. only then transition the live session to the new canonical path, reopen/alignment state as required, refresh identity/signature and generation, and preserve semantic undo/history/view state;
7. subsequent Ctrl+S targets the new path.

Do not casually enable cleanup/garbage/linearization options that could alter unrelated structure.

### 16.5 M32.1 — PDF derivation

`DERIVE_PDF` is a nonblocking worker request ordered with the source's
annotation commands. The envelope binds document ID, generation and request
ID. The payload contains `mode` (`extract` or `split`), `indices` (zero-based
physical pages), `revision`, ordered `targets` (canonical path plus expected
existing FileIdentity or null), and `overwrite`. The caller consumes the
targeted reply, which returns the confirmed revision, output page counts in
destination order, timings and any paths needing cleanup or recovery. When
a desktop caller is introduced, it must reserve all targets against open
sessions and other writes using the file identity service.

The owner serializes a single private snapshot and verifies its graph against
the live revision. For each candidate it opens a disposable instance, selects
pages in source order, projects navigation and accessory structures,
writes a sibling candidate and closes the instance. It reopens only that
candidate for validation, still on the owning thread. Safe-save structural
and page checks are reused for the projected graph. The graph includes native
annotation objects, relationships, decoded appearance and page resource
streams. Page/xref and navigation checks reject dangling destinations and
references to excluded pages. Garbage collection removes unreachable objects
without renumbering retained ones. No change is applied to the live session.

M35.1 projects optional catalog roots independently of the dependency graph
for page content, annotations, print properties and optional content. A
proprietary catalog entry may be dropped while any shared object required by
a retained page stays in its native graph. Unprovable dependencies inside
required content abort derivation. The worker may convert selected widget
appearance streams to static content on the snapshot copy. It compares
original content streams, native annotation dictionaries and bounded
renderings before and after the conversion and after reopening. Signatures
and certification objects are excluded. Application diagnostics record
structure categories and actions without PDF content or paths.

The IPC thread can send `CANCEL_DERIVATION` for the same request while it waits
for the reply. The worker checks for it between steps and immediately before
publication. Cancellation after that boundary leaves the transaction to
finish or roll back. All paths are checked before generation and rechecked
before publishing. Sibling backups retain authorized existing targets.
Final files are installed with an operation that fails if a new file has
claimed the name. A failed batch is rolled back in reverse order. Recovery
paths are reported if external interference prevents restoration. Each file
is published atomically. The batch can be transiently visible during publish
or rollback and has no process-crash atomicity across multiple paths.

### 16.6 M32.2 — Desktop page derivation

The File action opens a window-modal dialog bound to one document session.
The dialog uses physical page indices for selection and naming. The worker
returns logical labels alongside annotated thumbnail rasters. The list
lays out page items in batches, and the thumbnail scheduler requests at most
one current visible page at a time. Requests are scoped by document ID,
generation, revision and request ID. Raster transit and residency use the
same global limits as the main viewer. Closing the dialog discards pending
previews and releases its resident images.

The destination picker captures the source identity, generation and revision.
The file resolver checks the destination batch off-thread. The derivation
coordinator reserves all canonical paths and existing file identities in the
same registry used by Open and Save As. It confirms the reserved names before
submission and holds them until the worker replies. During the transaction,
the source session refuses Save, mutation admission and close. Existing review
proposals wait for admission. The worker retains the authoritative revision
and publication checks from M32.1.

## 17. Worker failure handling

The GUI must monitor worker liveness and must also support bounded graceful shutdown.

Normal close sequence:

1. stop scheduling new work for the document;
2. cancel/mark obsolete queued render/search jobs;
3. resolve or reject pending mutation/save operations according to close policy;
4. request worker shutdown asynchronously;
5. wait with a bounded timeout **without blocking the Qt event loop**;
6. only force termination as a last resort, after transport channels are no longer being actively written where possible;
7. release pending/in-flight raster buffers and IPC resources.

Tests must cover shutdown while a worker is busy and while raster payloads are pending/saturated.

If one document worker exits unexpectedly:

- mark only that document session as failed;
- stop accepting annotation commands for that document;
- invalidate that document's pending requests;
- show a concise document-specific error;
- keep other open document tabs/workers usable;
- allow close/reopen where safe.

Do not silently restart a worker against a dirty unsaved document unless a future recovery design explicitly guarantees correctness.

## 18. Instrumentation

Use lightweight structured logging in development builds for:

- render request latency;
- render execution latency;
- stale render discard count;
- raster cache hits/misses/bytes;
- worker queue depth by priority and document id;
- active/inactive document transitions;
- per-document and global raster-cache bytes;
- search pages/sec;
- save duration;
- worker errors with document id.

No telemetry. Logs remain local.

Performance instrumentation should be easy to disable for normal use.

---

## 19. Testing architecture

### Unit tests

Pure logic:

- layout engine;
- coordinate transforms;
- cache eviction;
- render scheduling/stale result rejection;
- annotation DTO serialization;
- command/service validation independent of GUI events, including stale/ambiguous text-target rejection;
- search normalization/matching;
- command undo/redo state.

### Integration tests

Use generated PDF fixtures with PyMuPDF:

- add/save/reopen each supported annotation;
- verify annotation type and geometry;
- rotated/CropBox pages;
- incremental save behavior where available;
- worker IPC request/response;
- multiple simultaneous document sessions with independent workers;
- interleaved responses without cross-document state leakage;
- worker failure isolation/error reporting where feasible;
- editorial command persistence, native target/payload preservation and whole-correction lifecycle after save/reopen, including associated objects if required by the verified encoding.

### Manual compatibility tests

Adobe Acrobat compatibility cannot be assumed from internal tests. Use the checklist in `ACCEPTANCE_TESTS.md` on Windows with a current Acrobat Desktop installation. The three editorial correction types additionally require current InDesign Import PDF Comments / `Accept` gates using an unchanged source InDesign document and its exported PDF. Reopening with PyMuPDF or success in Acrobat alone never establishes InDesign compatibility.

The encoding-spike gate precedes the interactive correction implementation; gates must then be repeated with the interactive app and the final production save path, including app → Acrobat → save → InDesign and app → Acrobat → app where applicable. Test-only export of disposable fixtures before production Save exists does not qualify production Save or reopen completed M0–M2 milestones.

---

## 20. Architecture invariants

These are release-blocking invariants:

1. One persistent PyMuPDF worker owns each user-open writable PDF session.
2. The only extra PyMuPDF process allowed is a one-shot read-only validator for a temporary save candidate.
3. No PyMuPDF object crosses process boundaries or is used from multiple threads.
4. GUI thread never blocks on heavy PDF work, IPC send/receive, or worker `join()`.
5. Every async result is routed by document id + generation/request identity; stale work is discarded.
6. All persistent annotation/text/search geometry uses canonical unrotated PyMuPDF page coordinates; DPR/raster scale is never stored as PDF geometry.
7. Raster/cache/in-flight resources are explicitly bounded; one oversized page cannot bypass limits.
8. User text is plain text; fixed escaped rich-text serialization is only an internal FreeText appearance mechanism when required.
9. Native PDF annotation objects are preserved; normal save never flattens them.
10. Untouched external annotations are not reconstructed/normalized.
11. Annotation mutations are serialized and revisioned; dirty state is tied to saved vs confirmed/pending revision.
12. Only one writable app session targets a given source/destination file identity.
13. Encrypted/protected PDFs are rejected in v1.
14. Full-save fallback validates a temporary candidate before replacing the target and retains recoverable data on late failure.
15. All seven tools use the shared source-independent command/annotation-service boundary; no GUI tool bypasses it.
16. Editorial corrections preserve native comment semantics and original PDF content; Insert/Replace are never substituted with Text Box/Callout or flattened graphics.
17. Exact correction encodings require the technical spike and separate Acrobat/InDesign manual gates; success in one reader is not proof of `Accept` interoperability.
18. Future UI/automation/AI sources share one command domain, but automation, AI/LLM integration and semantic document models are outside v1.
