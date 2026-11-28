"""Opt-in M24 reconstruction over native residual text, with complete accounting."""

from bisect import bisect_right
from dataclasses import dataclass

from .editorial_layout import EditorialPage, LayoutEvidence, plan_editorial_layout
from .note_evidence import TEXT_SOURCE
from .note_projection import (
    EDITORIAL_POLICY, NoteProjection, ProjectionDecision, SemanticReference, project_notes, validate_projection,
)
from .normalization_ledger import (
    EDITORIAL_ORDER_PHASE, Contribution, NormalizationLedger, TextRange, NativeOriginResolver, validate_ledger,
)
from .normalization_trace import PageNormalizationTrace, _Writer
from .projected_boundaries import NativeM24Context, BoundaryDecision, PageBoundaryPlan, plan_boundaries
from .structured_text import PageText, normalize_page_text
from .text_batching import Reconstruction, TextBatch, reconstruct_paragraphs, build_batches


@dataclass(frozen=True, slots=True)
class PageSelectionStats:
    page: int
    native_characters: int
    note_characters: int
    residual_characters: int
    copied_residual_characters: int
    unused_separator_characters: int
    synthetic_separator_characters: int
    selected_characters: int
    normalized_characters: int


@dataclass(frozen=True, slots=True)
class ParagraphProvenance:
    paragraph_id: int
    unit: str
    contributions: tuple[Contribution, ...]


@dataclass(frozen=True, slots=True)
class ParagraphLocation:
    paragraph_id: int
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class ProjectedReference:
    original: SemanticReference
    locations: tuple[ParagraphLocation, ...]
    status: str
    reasons: tuple[str, ...]

    @property
    def usable(self) -> bool:
        return (self.status == "mapped" and len(self.locations) == 1 and self.original.native_valid
                and self.original.target_note_id is not None and self.original.target_admitted)


@dataclass(frozen=True, slots=True)
class ProjectedReconstruction:
    projection: NoteProjection
    pages: tuple[PageText, ...]
    body: Reconstruction
    batches: tuple[TextBatch, ...]
    ledger: NormalizationLedger
    boundaries: tuple[BoundaryDecision, ...]
    references: tuple[ProjectedReference, ...]
    provenance: tuple[ParagraphProvenance, ...]
    coverage: tuple[PageSelectionStats, ...]
    editorial_layout: bool = False
    layout_evidence: tuple[LayoutEvidence, ...] = ()

    @property
    def admitted(self) -> tuple[ProjectionDecision, ...]:
        return tuple(d for d in self.projection.decisions if d.admitted)

    @property
    def excluded(self) -> tuple[ProjectionDecision, ...]:
        return tuple(d for d in self.projection.decisions if not d.admitted)


def _check_context(projection: NoteProjection, contexts: tuple[NativeM24Context, ...]) -> None:
    if len(contexts) != len(projection.original):
        raise ValueError("Missing native M24 context")
    for index,(p,c) in enumerate(zip(projection.original,contexts),1):
        s = c.source
        if (p.page != index or s.page != p.page or s.text_source != TEXT_SOURCE
                or s.text != p.native_text or not p.mapping_exact or s.layout_warning
                or [(l.block,l.line,l.native_start,l.native_start+len(l.text)) for l in p.lines
                    if type(l.native_start) is int] != [(l.block,l.line,l.start,l.end) for l in s.lines]
                or any(type(l.native_start) is not int for l in p.lines)):
            raise ValueError("Projection and M24 native contracts are incompatible")
        for offset in c.paragraph_breaks:
            if type(offset) is not int or not 0 <= offset < len(s.text) or s.text[offset] != "\n":
                raise ValueError("Invalid original M24 paragraph boundary")
        for offset in c.protected_breaks:
            if type(offset) is not int or not 0 <= offset < len(s.text) or s.text[offset] != "\n":
                raise ValueError("Invalid original M24 protected boundary")


def _select_page(projection: NoteProjection, context: NativeM24Context, plan: PageBoundaryPlan,
                 ledger: NormalizationLedger, layout: EditorialPage | None = None
                 ) -> tuple[PageText, PageSelectionStats]:
    page = plan.page
    raw = context.source.text
    ledger.page_trace(page,raw,native=context.source)  # register the authoritative root only
    root,stage,selected = f"page:{page}:native",f"page:{page}:selection",f"page:{page}:selected"
    sink = f"page:{page}:unused-separators"
    claims = [i for i in projection.intervals if i.source.page == page and i.note_id is not None]
    note_sinks = {p.note_id:f"page:{page}:note:{p.note_id}" for p in claims}
    ledger.unit(sink,"structurally_excluded_separators","")
    for identity in note_sinks.values():
        ledger.unit(identity,"separated_note_native_text","")
    ledger.stage(stage,"m24.projected_selection",inputs=(root,),outputs=(selected,sink,*note_sinks.values()))
    writer = _Writer(ledger,stage,selected)
    unused = _Writer(ledger,stage,sink)
    notes = {n:_Writer(ledger,stage,s) for n,s in note_sinks.items()}
    chunks,mapping,hard = [],[],set()
    copied = separators = synthetic = note_chars = 0
    def copy(a: int,b: int) -> None:
        nonlocal copied
        if a < b:
            mapping.append((a,b,writer.cursor))
            chunks.append(raw[a:b])
            writer.copy(root,a,b,"residual_native_text")
            copied += b-a
    cursor = 0
    for zone in plan.zones:
        copy(cursor,zone.start)
        has_left = zone.disposition not in ("leading_exclusion","note_only_page")
        is_hard = zone.disposition.startswith("hard_")
        local = [p for p in claims if zone.start <= p.source.start and p.source.end <= zone.end]
        chosen = None
        if has_left:
            # Prefer a real residual LF. A CR in CRLF remains explicitly excluded;
            # a lone LF is necessary for M24's confirmed-boundary contract.
            start = zone.start
            for p in local:
                value = raw.find("\n",start,p.source.start)
                if value >= 0:
                    chosen = value
                    break
                start = p.source.end
            if chosen is None:
                value = raw.find("\n",start,zone.end)
                if value >= 0: chosen = value
        endpoints = {zone.start,zone.end}
        for p in local: endpoints.update((p.source.start,p.source.end))
        if chosen is not None: endpoints.update((chosen,chosen+1))
        edges = sorted(endpoints)
        for a,b in zip(edges,edges[1:]):
            if a == b: continue
            owner = next((p.note_id for p in local if p.source.start <= a < b <= p.source.end),None)
            if owner is not None:
                notes[owner].remove(root,a,b,"admitted_note_text",excluded=True)
                note_chars += b-a
            elif chosen == a and b == a+1:
                if is_hard: hard.add(writer.cursor)
                copy(a,b)
            else:
                if raw[a:b].strip():
                    raise ValueError("Non-separator residual text would be excluded")
                unused.remove(root,a,b,"unused_native_separator",excluded=True)
                separators += b-a
        if is_hard and chosen is None:
            hard.add(writer.cursor)
            writer.insert("\n","structural_exclusion_boundary",(TextRange(root,zone.start,zone.end),))
            chunks.append("\n")
            synthetic += 1
        cursor = zone.end
    copy(cursor,len(raw))
    text = "".join(chunks)
    ledger.unit(selected,"selected_residual_page",text,page=page)
    def transfer(offsets: frozenset[int]) -> frozenset[int]:
        return frozenset(out+o-a for a,b,out in mapping for o in offsets if a <= o < b)
    breaks = transfer(context.paragraph_breaks) | frozenset(hard)
    protected = transfer(context.protected_breaks)
    normalization_input = selected
    if layout is not None:
        breaks = (breaks | transfer(layout.breaks)) - transfer(layout.joins)
        if layout.move is not None:
            move = layout.move
            offsets = [transfer(frozenset({move.start})),
                       frozenset(p+1 for p in transfer(frozenset({move.end-1}))),
                       transfer(frozenset({move.before}))]
            if any(len(position) != 1 for position in offsets):
                raise ValueError("Editorial movement touches unavailable residual text")
            a, b, dest = (next(iter(position)) for position in offsets)
            text, breaks, protected, normalization_input = _reorder(
                ledger, page, selected, text, a, b, dest, breaks, protected)
    normalized = normalize_page_text(text,paragraph_breaks=breaks,protected_breaks=protected,
        trace=PageNormalizationTrace(ledger,page,normalization_input))
    return PageText(page,normalized),PageSelectionStats(page,len(raw),note_chars,len(raw)-note_chars,
        copied,separators,synthetic,len(text),len(normalized))


def _reorder(
    ledger: NormalizationLedger, page: int, selected: str, text: str, a: int, b: int, dest: int,
    breaks: frozenset[int], protected: frozenset[int],
) -> tuple[str, frozenset[int], frozenset[int], str]:
    if 0 <= dest < a < b <= len(text):
        slices = ((0,dest),(a,b),(dest,a),(b,len(text)))
    elif 0 <= a < b < dest <= len(text):
        slices = ((0,a),(b,dest),(a,b),(dest,len(text)))
    else:
        raise ValueError("Invalid editorial movement")
    if any(p and text[p-1] != "\n" for p in (a,b,dest)):
        raise ValueError("Editorial movement must preserve whole lines")
    stage, output = f"page:{page}:editorial-order", f"page:{page}:ordered"
    ledger.stage(stage, EDITORIAL_ORDER_PHASE, inputs=(selected,), outputs=(output,))
    writer = _Writer(ledger, stage, output)
    chunks, moved_breaks, moved_protected = [], set(), set()
    for lo,hi in slices:
        chunks.append(text[lo:hi])
        moved_breaks.update(writer.cursor + p - lo for p in breaks if lo <= p < hi)
        moved_protected.update(writer.cursor + p - lo for p in protected if lo <= p < hi)
        writer.copy(selected, lo, hi, "editorial_line_order")
    result = "".join(chunks)
    ledger.unit(output, "editorial_ordered_page", result, page=page)
    return result, frozenset(moved_breaks), frozenset(moved_protected), output


def _references(projection: NoteProjection, body: Reconstruction,
                provenance: tuple[ParagraphProvenance, ...]) -> tuple[ProjectedReference, ...]:
    paragraphs = {p.id:p for p in body.paragraphs}
    index = {}
    for p in provenance:
        for c in p.contributions:
            if not c.synthetic and not c.unresolved and len(c.native) == 1:
                n = c.native[0]
                if n.end-n.start == c.output.end-c.output.start:
                    index.setdefault(n.page,[]).append((n.start,n.end,p.paragraph_id,c.output.start))
    for rows in index.values(): rows.sort()
    results = []
    for semantic in projection.references:
        r = semantic.reference
        native = r.visible_label.native_range
        if not semantic.native_valid or native is None:
            results.append(ProjectedReference(semantic,(),"unresolved",("native_reference_unverified",)))
            continue
        a,b = native
        rows = index.get(r.page,[])
        starts = [x[0] for x in rows]
        i = max(0,bisect_right(starts,a)-1)
        matches = []
        while i < len(rows) and rows[i][0] < b:
            start,end,pid,out = rows[i]
            left,right = max(a,start),min(b,end)
            if left < right:
                matches.append((left,right,pid,out+left-start,out+right-start))
            i += 1
        complete = bool(matches and matches[0][0] == a and matches[-1][1] == b
            and all(x[1] == y[0] and x[2] == y[2] and x[4] == y[3] for x,y in zip(matches,matches[1:])))
        if complete:
            pid,start,end = matches[0][2],matches[0][3],matches[-1][4]
            complete = paragraphs[pid].text[start:end] == r.original_text
        if complete:
            results.append(ProjectedReference(semantic,(ParagraphLocation(pid,start,end),),"mapped",()))
        else:
            results.append(ProjectedReference(semantic,(),"unresolved",("normalized_position_not_exact_and_unique",)))
    return tuple(results)


def _hyphen_pages(boundaries: tuple[BoundaryDecision, ...]) -> frozenset[int]:
    return frozenset(b.page for b in boundaries if b.disposition == "continue_across_page"
                     and "discretionary_hyphen_across_page" in b.reasons)


def reconstruct_projected(projection: NoteProjection, contexts: tuple[NativeM24Context, ...],
                          *, batch_characters: int = 12_000, layout: bool = False) -> ProjectedReconstruction:
    """Explicit experimental entry point. Ordinary M24 never calls this adapter."""
    validate_projection(projection)
    if projection != project_notes(projection.original, projection.evidence, policy=projection.policy):
        raise ValueError("Projection does not match its admission policy")
    _check_context(projection,contexts)
    if layout:
        if projection.policy != EDITORIAL_POLICY:
            raise ValueError("Editorial layout requires the M26 projection policy")
        editorial, edges, facts = plan_editorial_layout(projection, contexts)
        plans, boundaries = plan_boundaries(projection, contexts, editorial_edges=edges,
            editorial_joins={p.page: l.joins for p,l in zip(projection.original,editorial,strict=True) if l.joins})
        boundaries += facts
    else:
        plans,boundaries = plan_boundaries(projection,contexts)
        editorial = (None,) * len(plans)
    ledger = NormalizationLedger()
    rows = [_select_page(projection,c,p,ledger,l) for c,p,l in zip(contexts,plans,editorial,strict=True)]
    pages = tuple(p for p,_ in rows)
    hyphen_pages = _hyphen_pages(boundaries)
    body = reconstruct_paragraphs(pages, ledger=ledger, hyphen_pages=hyphen_pages)
    resolver = NativeOriginResolver(ledger)
    provenance = tuple(ParagraphProvenance(p.id,ledger.paragraph_units[p.id],
        resolver.origins(TextRange(ledger.paragraph_units[p.id],0,len(p.text)))) for p in body.paragraphs)
    result = ProjectedReconstruction(projection,pages,body,build_batches(body.paragraphs,batch_characters),ledger,
        boundaries,_references(projection,body,provenance),provenance,tuple(s for _,s in rows),layout,
        tuple(p.evidence for p in editorial if p is not None and p.evidence is not None))
    validate_projected(result)
    return result


def validate_projected(result: ProjectedReconstruction) -> dict:
    """Full source accounting and provenance disjointness, never string removal."""
    original = validate_projection(result.projection)
    projection = result.projection
    moves = {f"page:{d.page}:editorial-order" for d in result.boundaries if d.disposition == "editorial_order_move"}
    order_stages = {s.id for s in result.ledger.stages.values() if s.phase == EDITORIAL_ORDER_PHASE}
    if (moves != order_stages or order_stages and not result.editorial_layout
            or result.editorial_layout and projection.policy != EDITORIAL_POLICY):
        raise ValueError("Editorial movement differs from recorded layout decisions")
    hyphen_pages = _hyphen_pages(result.boundaries)
    if result.editorial_layout and result.body != reconstruct_paragraphs(result.pages, hyphen_pages=hyphen_pages):
        raise ValueError("Editorial paragraphs differ from the normalized layout")
    if projection != project_notes(projection.original, projection.evidence, policy=projection.policy):
        raise ValueError("Projection does not match its admission policy")
    if tuple(p.page for p in result.pages) != tuple(p.page for p in result.projection.original):
        raise ValueError("Projected pages differ from native source pages")
    _check_context(result.projection,tuple(NativeM24Context(result.ledger.sources[p.page],frozenset(),frozenset())
        for p in result.projection.original if p.page in result.ledger.sources))
    expected = {result.ledger.page_units[p.page]:p.text for p in result.pages}
    expected.update({result.ledger.paragraph_units[p.id]:p.text for p in result.body.paragraphs})
    proof = validate_ledger(result.ledger,expected=expected)
    claims = {}
    owned = {}
    for item in result.projection.intervals:
        if item.note_id is not None:
            claims.setdefault(item.source.page,[]).append(item.source)
            owned.setdefault(item.source.page,[]).append(item)
    selection_ops = {}
    remaining_hyphens = set(hyphen_pages)
    for op in result.ledger.operations:
        if op.stage.endswith(":selection"):
            selection_ops.setdefault(op.stage,[]).append(op)
        elif op.kind == "cross_page_discretionary_hyphen":
            if len(op.inputs) != 1 or op.mode != "delete" or op.stage != "paragraphs:join":
                raise ValueError("Invalid discretionary hyphen operation")
            span = op.inputs[0]
            page = result.ledger.units[span.unit].page
            if (not result.editorial_layout or page not in remaining_hyphens
                    or span.end != len(result.pages[page-1].text)
                    or result.pages[page-1].text[span.start:span.end].rstrip(" \t") != "\xad"):
                raise ValueError("Discretionary hyphen differs from the normalized source")
            remaining_hyphens.remove(page)
    if remaining_hyphens:
        raise ValueError("Missing discretionary hyphen operations")
    for p,s in zip(original,result.coverage):
        if (p.page != s.page or p.characters != s.native_characters or p.note_characters != s.note_characters
                or p.residual_characters != s.residual_characters
                or s.residual_characters != s.copied_residual_characters+s.unused_separator_characters
                or s.selected_characters != s.copied_residual_characters+s.synthetic_separator_characters):
            raise ValueError("Projected source accounting differs from original projection")
    if len(result.coverage) != len(original): raise ValueError("Missing projected coverage")
    if any(len(p.text) != s.normalized_characters for p,s in zip(result.pages,result.coverage)):
        raise ValueError("Normalized page statistics differ from produced text")
    copied_ranges = {}
    for s in result.coverage:
        root,selected = f"page:{s.page}:native",f"page:{s.page}:selected"
        copied = note_chars = separators = synthetic = 0
        ranges = []
        for op in selection_ops.get(f"page:{s.page}:selection",()):
            if op.kind == "structural_exclusion_boundary":
                if op.mode != "insert" or op.generated != "\n" or op.output.unit != selected:
                    raise ValueError("Invalid structural separator insertion")
                synthetic += op.output.end-op.output.start
                continue
            if len(op.inputs) != 1 or op.inputs[0].unit != root:
                raise ValueError("Selection does not consume the original native page")
            span = op.inputs[0]
            overlap = [x for x in owned.get(s.page,())
                       if max(span.start,x.source.start) < min(span.end,x.source.end)]
            if op.kind == "residual_native_text":
                if op.mode != "copy" or overlap or op.output.unit != selected:
                    raise ValueError("Selection copies admitted note text")
                copied += span.end-span.start
                ranges.append((span.start,span.end))
            elif op.kind == "admitted_note_text":
                if (op.mode != "exclude" or len(overlap) != 1
                        or not overlap[0].source.start <= span.start < span.end <= overlap[0].source.end
                        or op.output.unit != f"page:{s.page}:note:{overlap[0].note_id}"):
                    raise ValueError("Note exclusion differs from original ownership")
                note_chars += span.end-span.start
            elif op.kind == "unused_native_separator":
                if (op.mode != "exclude" or overlap or result.ledger.sources[s.page].text[span.start:span.end].strip()
                        or op.output.unit != f"page:{s.page}:unused-separators"):
                    raise ValueError("Non-separator residual text excluded")
                separators += span.end-span.start
            else:
                raise ValueError("Unexpected selection operation")
        if (copied,note_chars,separators,synthetic) != (s.copied_residual_characters,s.note_characters,
                                                      s.unused_separator_characters,s.synthetic_separator_characters):
            raise ValueError("Selection statistics differ from recorded operations")
        copied_ranges[s.page] = ranges
    for d in result.excluded:
        for loc in d.note.content:
            if loc.native_range is None: continue
            a,b = loc.native_range
            source = result.ledger.sources.get(loc.page)
            if source is None or not 0 <= a < b <= len(source.text):
                continue  # invalid candidate provenance is retained, never forced
            covered = sum(max(0,min(b,y)-max(a,x)) for x,y in copied_ranges.get(loc.page,()))
            if covered != b-a:
                raise ValueError("An excluded candidate was removed from residual input")
    for interval in projection.uncertain:
        page, a, b = interval.source.page, interval.source.start, interval.source.end
        covered = sum(max(0,min(b,y)-max(a,x)) for x,y in copied_ranges.get(page,()))
        if covered != b-a:
            raise ValueError("Uncertain text was removed from residual input")
    resolver = NativeOriginResolver(result.ledger)
    for p,provenance in zip(result.body.paragraphs,result.provenance):
        if p.id != provenance.paragraph_id: raise ValueError("Paragraph provenance identity mismatch")
        if provenance.contributions != resolver.origins(TextRange(provenance.unit,0,len(p.text))):
            raise ValueError("Cached provenance differs from ledger")
        cursor = 0
        for c in provenance.contributions:
            if c.output.unit != provenance.unit or c.output.start != cursor:
                raise ValueError("Body provenance gap or overlap")
            cursor = c.output.end
            if c.unresolved: raise ValueError("Inconcilable body provenance")
            for n in c.native:
                if any(max(n.start,x.start) < min(n.end,x.end) for x in claims.get(n.page,())):
                    raise ValueError("Admitted note contributes to body")
                if len(c.native) != 1 or result.ledger.sources[n.page].text[n.start:n.end] != p.text[c.output.start:c.output.end]:
                    raise ValueError("Body native contribution differs from produced text")
            if c.synthetic and (c.native or not c.context): raise ValueError("Invented native synthetic character")
        if cursor != len(p.text): raise ValueError("Body provenance incomplete")
    if len(result.body.paragraphs) != len(result.provenance): raise ValueError("Missing paragraph provenance")
    if result.references != _references(result.projection,result.body,result.provenance):
        raise ValueError("Reference positions differ from native provenance")
    if tuple(p for b in result.batches for p in b.paragraphs) != result.body.paragraphs:
        raise ValueError("Batches differ from projected body")
    checked = proof.pop("standard_outputs_checked")
    return {**proof,"experimental_outputs_checked":checked,"native_characters":sum(p.characters for p in original),
        "note_characters":sum(p.note_characters for p in original),
        "residual_characters":sum(p.residual_characters for p in original),
        "body_note_overlap":0,"integrity_failures":0}
