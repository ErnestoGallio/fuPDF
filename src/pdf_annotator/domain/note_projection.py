"""Reversible native-text ownership hypotheses. Never normalizes or edits text."""

from bisect import bisect_right
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256

from .note_content import (
    EDITORIAL_TAIL_UNRESOLVED, editorial_start_supported, key, possible_editorial_tails,
    raised_label, supported_wrapped_note_line,
)
from .note_detection import _label, _start
from .note_evidence import (
    NativeLine, NoteCandidate, NoteDiagnostics, PageEvidence, Placement,
    ReferenceCandidate, TEXT_SOURCE, placement,
)
from .note_links import allows_link, eligible_note


POLICY_VERSION = "m25.2b.4a-conservative-v2"
EDITORIAL_POLICY = "m26.2a-editorial-v1"
_HARD = frozenset({"repeated_text_possible_footer", "possible_formula",
    "possible_monospaced_listing", "possible_exercise_placeholder",
    "native_text_mapping_unresolved", "candidate_within_bibliography_section",
    "ownership_not_confirmed", "continuation_ownership_unresolved", "native_mapping_unresolved"})
_BOUNDARIES = frozenset({"next_editorial_note_boundary", "closed_short_tail"})
_CONTINUATION = frozenset({"unfinished_previous_tail", "same_font_size_and_lane"})
_NEGATIVE = _HARD | {"possible_bibliographic_entry", "possible_numbered_list", "partial_character_geometry"}
_LINK_ONLY = frozenset({"related_reference_not_reliable", "reliable_reference_missing"})
_INCOMPLETE = frozenset({"content_not_bounded", "delimitation_evidence_missing",
                         "editorial_completeness_unresolved", "continuation_ownership_unresolved"})


@dataclass(frozen=True, slots=True, order=True)
class NativeInterval:
    page: int
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class OwnedInterval:
    source: NativeInterval
    note_id: str | None = None  # None means unclassified residual, not body prose
    segment: int | None = None  # zero-based index into the original NoteSegment tuple


@dataclass(frozen=True, slots=True)
class ProjectionConflict:
    kind: str
    note_ids: tuple[str, ...]
    reference_ids: tuple[str, ...] = ()
    source: NativeInterval | None = None


@dataclass(frozen=True, slots=True)
class ProjectionDecision:
    note: NoteCandidate
    admitted: bool
    reasons: tuple[str, ...]
    reliable_reference_ids: tuple[str, ...]
    favorable: tuple[str, ...]
    negative: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SemanticReference:
    reference: ReferenceCandidate
    native_valid: bool
    target_note_id: str | None
    target_admitted: bool
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PageCoverage:
    page: int
    characters: int
    residual_characters: int
    note_characters: int
    intervals: int
    reconstructed_exact: bool
    native_sha256_utf8: str


@dataclass(frozen=True, slots=True)
class PartialNote:
    note_id: str
    initial_lines: int


@dataclass(frozen=True, slots=True)
class UncertainResidual:
    source: NativeInterval
    note_ids: tuple[str, ...]
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class NoteProjection:
    original: tuple[PageEvidence, ...]
    evidence: NoteDiagnostics
    intervals: tuple[OwnedInterval, ...]
    decisions: tuple[ProjectionDecision, ...]
    references: tuple[SemanticReference, ...]
    conflicts: tuple[ProjectionConflict, ...]
    policy: str = POLICY_VERSION
    partial: tuple[PartialNote, ...] = ()
    uncertain: tuple[UncertainResidual, ...] = ()


class _Source:
    def __init__(self, pages: tuple[PageEvidence, ...]) -> None:
        numbers = [p.page for p in pages]
        if (any(type(n) is not int or n < 1 for n in numbers)
                or numbers != sorted(set(numbers))):
            raise ValueError("Source pages must be unique and in physical order")
        if any(not isinstance(p.native_text, str) for p in pages):
            raise ValueError("Native source must be Unicode text")
        self.pages = {p.page: p for p in pages}
        counts = Counter(key(l) for p in pages for l in p.lines)
        self.lines = {key(l): l for p in pages for l in p.lines if counts[key(l)] == 1}
        self.order = {key(l): i for i, l in enumerate(l for p in pages for l in p.lines)}

    def interval(self, loc: Placement) -> NativeInterval | None:
        page = self.pages.get(loc.page)
        value = loc.native_range
        if (type(loc.page) is not int or page is None or not isinstance(value, tuple)
                or len(value) != 2):
            return None
        a, b = value
        if type(a) is not int or type(b) is not int or not 0 <= a < b <= len(page.native_text):
            return None
        return NativeInterval(loc.page, a, b)

    def valid(self, loc: Placement, *, whole_line: bool = False) -> bool:
        line = self.lines.get((loc.page, loc.block, loc.line))
        span = self.interval(loc)
        if line is None or span is None or not self.pages[loc.page].mapping_exact:
            return False
        if line.page != loc.page or type(line.native_start) is not int:
            return False
        if not isinstance(loc.line_range, tuple) or len(loc.line_range) != 2:
            return False
        a, b = loc.line_range
        if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(line.text)
                or line.native_start < 0
                or self.pages[loc.page].native_text[line.native_start:line.native_start + len(line.text)] != line.text):
            return False
        return (not whole_line or (a, b) == (0, len(line.text))) and loc == placement(line, a, b)


def _unique_ids(values: tuple, kind: str) -> None:
    ids = [v.id for v in values]
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError(f"Invalid or duplicate {kind} IDs")


def _note_reasons(note: NoteCandidate, source: _Source, diagnostics: NoteDiagnostics) -> set[str]:
    reasons = set()
    if note.status != "recognizable":
        reasons.add("identification_not_recognizable")
    if note.content_integrity != "bounded":
        reasons.add("content_not_bounded")
    if EDITORIAL_TAIL_UNRESOLVED in note.integrity_evidence or EDITORIAL_TAIL_UNRESOLVED in note.evidence:
        reasons.add("editorial_completeness_unresolved")
    if not _BOUNDARIES.intersection(note.integrity_evidence) or "native_ranges_recorded" not in note.integrity_evidence:
        reasons.add("delimitation_evidence_missing")
    reasons.update("negative_evidence:" + e for e in _HARD.intersection(note.evidence))
    if ("possible_bibliographic_entry" in note.evidence
            and "bibliographic_or_legal_citation_inside_note" not in note.evidence):
        reasons.add("bibliographic_conflict_not_resolved")
    if ("possible_numbered_list" in note.evidence
            and "editorial_label_distinct_from_internal_numbering" not in note.evidence):
        reasons.add("numbered_list_conflict_not_resolved")
    if not note.logical_id:
        reasons.add("logical_identity_missing")
    if not note.content or not all(source.valid(p, whole_line=True) for p in note.content):
        reasons.add("content_provenance_invalid")
    else:
        order = [source.order[(p.page, p.block, p.line)] for p in note.content]
        native_order = [(p.page, p.native_range[0]) for p in note.content]
        if order != sorted(set(order)) or native_order != sorted(set(native_order)):
            reasons.add("content_not_in_native_order")
        if "\n".join(source.lines[(p.page,p.block,p.line)].text for p in note.content) != note.original_text:
            reasons.add("content_text_mismatch")
    if (not source.valid(note.label_placement) or not note.content
            or note.page != note.content[0].page
            or (note.label_placement.page, note.label_placement.block, note.label_placement.line) !=
               (note.content[0].page, note.content[0].block, note.content[0].line)):
        reasons.add("label_provenance_invalid")
    else:
        p = note.label_placement
        if _label(source.pages[p.page].native_text[slice(*p.native_range)]) != note.label:
            reasons.add("label_text_mismatch")
    if (not note.segments or any(not s.lines for s in note.segments)
            or tuple(p for s in note.segments for p in s.lines) != note.content
            or any(s.text_source != TEXT_SOURCE or any(p.page != s.page for p in s.lines)
                   or s.relation != ("initial" if i == 0 else "continuation")
                   for i, s in enumerate(note.segments))
            or any(b.page != a.page + 1 for a, b in zip(note.segments, note.segments[1:]))):
        reasons.add("physical_segments_incoherent")
    for s in note.segments[1:]:
        if (not _CONTINUATION.issubset(s.evidence)
                or not {"isolated_small_text_after_body", "near_separator"}.intersection(s.evidence)):
            reasons.add("continuation_evidence_missing")
    if any(note.id in c.note_candidates or note.logical_id in c.note_candidates for c in diagnostics.continuations):
        reasons.add("continuation_ownership_unresolved")
    if not note.paragraph_starts or note.paragraph_starts[0] != 0 or any(
            type(i) is not int or not 0 <= i < len(note.content) for i in note.paragraph_starts
    ) or list(note.paragraph_starts) != sorted(set(note.paragraph_starts)):
        reasons.add("paragraph_provenance_invalid")
    if "content_provenance_invalid" not in reasons and note.content and source.valid(note.label_placement):
        first = source.lines[(note.content[0].page,note.content[0].block,note.content[0].line)]
        if note.proposed_type == "footnote":
            cues = {"smaller_than_body", "below_body_in_overlapping_lane"}.issubset(note.evidence)
            marker = raised_label(first, note.label_placement.line_range[1]) or "near_horizontal_separator" in note.evidence
            if not cues or not marker:
                reasons.add("independent_editorial_start_not_supported")
        elif note.proposed_type == "endnote":
            sections = [s for s in diagnostics.sections if s.id == note.section and note.id in s.note_candidates]
            if (len(sections) != 1 or sections[0].status != "recognizable"
                    or not source.valid(sections[0].location)
                    or "progressive_numbered_entries" not in note.evidence):
                reasons.add("endnote_section_not_supported")
        else:
            reasons.add("unsupported_note_type")
    return reasons


def _reference_reasons(ref: ReferenceCandidate, source: _Source) -> set[str]:
    reasons = set()
    if ref.status != "recognizable" or ref.link_status != "recognizable" or len(ref.note_candidates) != 1:
        reasons.add("link_not_recognizable_and_unique")
    if ref.page != ref.visible_label.page or not source.valid(ref.visible_label):
        reasons.add("reference_provenance_invalid")
    else:
        span = source.interval(ref.visible_label)
        text = source.pages[span.page].native_text[span.start:span.end]
        if text != ref.original_text or _label(text) != ref.label or ref.insertion_offset != span.start:
            reasons.add("reference_text_or_boundary_mismatch")
    if not allows_link(ref) or "marker_within_bibliography_section" in ref.evidence:
        reasons.add("contradictory_reference_evidence")
    if not {"small_elevated_span", "unicode_superscript", "bracketed_marker"}.intersection(ref.evidence):
        reasons.add("editorial_reference_evidence_missing")
    return reasons


def _editorial_selection(
    note: NoteCandidate, source: _Source, failures: set[str], reliable: list[str],
    blocked: set[NativeInterval],
) -> tuple[int, bool]:
    if not failures:
        return len(note.content), False
    ownership_failures = failures - _LINK_ONLY
    if ownership_failures - (_INCOMPLETE | {"ownership_conflict", "reference_must_remain_residual"}):
        return 0, False
    first_loc = note.content[0]  # B1 has already checked content and label provenance.
    first = source.lines[(first_loc.page, first_loc.block, first_loc.line)]
    raised = raised_label(first, note.label_placement.line_range[1])
    if not ownership_failures:
        return (len(note.content), False) if raised or note.proposed_type == "endnote" else (0, False)
    if not ownership_failures.intersection(_INCOMPLETE) or not first.horizontal or source.interval(first_loc) in blocked:
        return 0, False
    anchored = (raised and (bool(reliable) or "near_horizontal_separator" in note.evidence)
                if note.proposed_type == "footnote" else raised or bool(reliable))
    if not anchored:
        return 0, False

    # The foot area or verified section independently anchors the first row.
    # Even inside the candidate, only consecutive typographically compatible
    # wraps extend this prefix. Stop at a fresh label, boundary or rival claim.
    count = 1
    previous = first
    boundaries = set(note.paragraph_starts) | set(note.internal_list_items)
    for index, loc in enumerate(note.content[1:], 1):
        line = source.lines[(loc.page, loc.block, loc.line)]
        if (index in boundaries or source.interval(loc) in blocked or _start(line)
                or not supported_wrapped_note_line(first, previous, line)):
            break
        count += 1
        previous = line
    return count, True


def _uncertain_residual(
    source: _Source, diagnostics: NoteDiagnostics, selections: dict[str, int],
    assigned: dict[int, list[OwnedInterval]],
) -> tuple[UncertainResidual, ...]:
    claims: dict[NativeInterval, tuple[set[str], set[str]]] = {}
    # Whole source rows are retained or owned. Key the residual facts by the
    # original interval, allowing several hypotheses without text duplication.
    owned = {item.source for rows in assigned.values() for item in rows}

    def record(loc: Placement, ids: tuple[str, ...], reason: str) -> None:
        if source.valid(loc, whole_line=True):
            interval = source.interval(loc)
            if interval not in owned:
                owners, reasons = claims.setdefault(interval, (set(), set()))
                owners.update(ids)
                reasons.add(reason)

    starts: dict[int, set[tuple[int, int, int]]] = {}
    row_indices = {key(line): i for page in source.pages.values() for i, line in enumerate(page.lines)}
    logical = {n.logical_id: n.id for n in diagnostics.notes}
    for note in diagnostics.notes:
        if note.content:
            loc = note.content[0]
            line_key = (loc.page, loc.block, loc.line)
            if line_key in source.lines and editorial_start_supported(note, source.lines):
                starts.setdefault(note.page, set()).add(line_key)
    for note in diagnostics.notes:
        count = selections[note.id]
        for loc in note.content[count:]:
            record(loc, (note.id,), "unseparated_note_content")
        if (not note.content or EDITORIAL_TAIL_UNRESOLVED not in note.integrity_evidence
                or not all(source.valid(loc, whole_line=True) for loc in (note.content[0], note.content[-1]))):
            continue
        first_loc, last_loc = note.content[0], note.content[-1]
        first = source.lines[(first_loc.page, first_loc.block, first_loc.line)]
        last = source.lines[(last_loc.page, last_loc.block, last_loc.line)]
        following = source.pages[last.page].lines[row_indices[key(last)] + 1:]
        for line in possible_editorial_tails(first, last, following, starts.get(last.page, set())):
            record(placement(line), (note.id,), "possible_editorial_tail")
    valid_ids = set(selections)
    for hypothesis in diagnostics.continuations:
        ids = tuple(n for candidate in hypothesis.note_candidates
                    if (n := logical.get(candidate, candidate)) in valid_ids)
        for loc in hypothesis.lines:
            record(loc, ids, "contested_continuation")
    return tuple(UncertainResidual(span, tuple(sorted(ids)), tuple(sorted(reasons)))
                 for span, (ids, reasons) in sorted(claims.items()))


def project_notes(pages: tuple[PageEvidence, ...], diagnostics: NoteDiagnostics,
                  *, policy: str = POLICY_VERSION) -> NoteProjection:
    """Partition native characters; all competing claims block every claimant.

    A note owns only its verified whole native line ranges, including its label
    and internal spaces. Inter-line separators (LF/CRLF/gaps) remain residual.
    This rule never manufactures a joined note string or normalizes whitespace.
    """
    if policy not in (POLICY_VERSION, EDITORIAL_POLICY):
        raise ValueError("Unsupported projection policy")
    editorial = policy == EDITORIAL_POLICY
    source = _Source(pages)
    _unique_ids(diagnostics.notes, "note")
    _unique_ids(diagnostics.references, "reference")
    _unique_ids(diagnostics.sections, "section")
    notes = sorted(diagnostics.notes, key=lambda n: n.id)
    refs = sorted(diagnostics.references, key=lambda r: r.id)
    reasons = {n.id: _note_reasons(n, source, diagnostics) for n in notes}
    ref_reasons = {r.id: _reference_reasons(r, source) for r in refs}
    if editorial:
        for ref in refs:
            if any(target not in reasons for target in ref.note_candidates):
                ref_reasons[ref.id].add("reference_target_unavailable")
    reliable = {n.id: [] for n in notes}
    conflicts = set()
    logical = Counter(n.logical_id for n in notes if n.logical_id)
    for n in notes:
        if logical[n.logical_id] > 1:
            reasons[n.id].add("logical_identity_conflict")
            conflicts.add(ProjectionConflict("logical_identity", tuple(x.id for x in notes if x.logical_id == n.logical_id)))
        related = [r for r in refs if n.id in r.note_candidates or r.id in n.reference_candidates]
        if set(n.reference_candidates) != {r.id for r in refs if n.id in r.note_candidates}:
            reasons[n.id].add("reference_backlinks_incoherent")
        for r in related:
            bad = set(ref_reasons[r.id])
            if r.note_candidates != (n.id,) or r.label != n.label:
                bad.add("reference_target_or_label_mismatch")
            if editorial and r.id not in n.reference_candidates:
                bad.add("reference_backlink_missing")
            if (not n.content or "content_provenance_invalid" in reasons[n.id]
                    or not source.valid(r.visible_label) or not eligible_note(r, n, source.order)):
                bad.add("reference_position_not_supported")
            if bad:
                reasons[n.id].add("related_reference_not_reliable")
                ref_reasons[r.id].update(bad)
            else:
                reliable[n.id].append(r.id)
        if not reliable[n.id]:
            reasons[n.id].add("reliable_reference_missing")
    if editorial:
        # A contradictory backlink from a later candidate can invalidate a
        # reference already seen above. Use only the final reciprocal evidence.
        for note_id, links in reliable.items():
            accepted = [link for link in links if not ref_reasons[link]]
            if accepted != links:
                reliable[note_id] = accepted
                reasons[note_id].add("related_reference_not_reliable")
                if not accepted:
                    reasons[note_id].add("reliable_reference_missing")

    # Include plausible claims from rejected candidates as well: confidence may
    # not decide which overlapping candidate owns text. Never pick the first.
    claims = []
    blocked: set[NativeInterval] = set()
    for n in notes:
        for p in n.content:
            span = source.interval(p)
            if span:
                claims.append((span, n.id))
    claims.sort()
    for i, (a, owner) in enumerate(claims):
        for b, other in claims[i + 1:]:
            if b.page != a.page or b.start >= a.end:
                break
            overlap = NativeInterval(a.page, max(a.start,b.start), min(a.end,b.end))
            conflicts.add(ProjectionConflict("note_range_overlap", tuple(sorted({owner,other})), source=overlap))
            reasons[owner].add("ownership_conflict")
            reasons[other].add("ownership_conflict")
            if editorial:
                blocked.update((a, b))
    for span, owner in claims:
        for r in refs:
            marker = source.interval(r.visible_label)
            if marker and marker.page == span.page and max(marker.start,span.start) < min(marker.end,span.end):
                overlap = NativeInterval(span.page,max(marker.start,span.start),min(marker.end,span.end))
                conflicts.add(ProjectionConflict("reference_text_claim", (owner,), (r.id,), overlap))
                reasons[owner].add("reference_must_remain_residual")
                if editorial:
                    blocked.add(span)
        for c in diagnostics.continuations:
            for loc in c.lines:
                disputed = source.interval(loc)
                if disputed and disputed.page == span.page and max(disputed.start,span.start) < min(disputed.end,span.end):
                    overlap = NativeInterval(span.page,max(disputed.start,span.start),min(disputed.end,span.end))
                    conflicts.add(ProjectionConflict("unresolved_continuation_claim", (owner,), source=overlap))
                    reasons[owner].add("ownership_conflict")
                    if editorial:
                        blocked.add(span)

    decisions, selected, partial = [], {}, []
    for n in notes:
        failures = reasons[n.id]
        if editorial:
            count, incomplete = _editorial_selection(n, source, failures, reliable[n.id], blocked)
        else:
            count, incomplete = (0 if failures else len(n.content)), False
        selected[n.id] = count
        if incomplete:
            partial.append(PartialNote(n.id, count))
        if count and not incomplete:
            failures = set()
        decisions.append(ProjectionDecision(n, bool(count), tuple(sorted(failures)),
            tuple(reliable[n.id]), tuple(sorted(set(n.evidence) - _NEGATIVE)),
            tuple(sorted(set(n.evidence).intersection(_NEGATIVE)))))
    admitted = {d.note.id for d in decisions if d.admitted}
    assigned = {}
    for d in decisions:
        if d.admitted:
            remaining = selected[d.note.id]
            for i, segment in enumerate(d.note.segments):
                for loc in segment.lines[:remaining]:
                    span = source.interval(loc)
                    assigned.setdefault(span.page, []).append(OwnedInterval(span, d.note.id, i))
                remaining -= min(remaining, len(segment.lines))
    intervals = []
    for page in pages:
        cursor = 0
        for part in sorted(assigned.get(page.page, []), key=lambda p: p.source):
            if cursor < part.source.start:
                intervals.append(OwnedInterval(NativeInterval(page.page,cursor,part.source.start)))
            intervals.append(part)
            cursor = part.source.end
        if cursor < len(page.native_text):
            intervals.append(OwnedInterval(NativeInterval(page.page,cursor,len(page.native_text))))
    semantic = tuple(SemanticReference(r, source.valid(r.visible_label) and
        not {"reference_provenance_invalid", "reference_text_or_boundary_mismatch"}.intersection(ref_reasons[r.id]),
        r.note_candidates[0] if not ref_reasons[r.id] else None,
        bool(not ref_reasons[r.id] and r.note_candidates[0] in admitted),
        tuple(sorted(ref_reasons[r.id]))) for r in refs)
    result = NoteProjection(pages, diagnostics, tuple(intervals), tuple(decisions), semantic,
        tuple(sorted(conflicts, key=lambda c: (c.kind,c.note_ids,c.reference_ids,
                     c.source or NativeInterval(0,0,0)))), policy, tuple(partial),
        _uncertain_residual(source, diagnostics, selected, assigned) if editorial else ())
    validate_projection(result)
    return result


def validate_projection(projection: NoteProjection) -> tuple[PageCoverage, ...]:
    """Detect gaps, overlaps, wrong owners and semantic-reference consumption."""
    source = _Source(projection.original)
    if (projection.policy not in (POLICY_VERSION, EDITORIAL_POLICY)
            or projection.policy == POLICY_VERSION and (projection.partial or projection.uncertain)):
        raise ValueError("Unsupported projection policy")
    _unique_ids(projection.evidence.notes, "note")
    _unique_ids(projection.evidence.references, "reference")
    originals = {n.id:n for n in projection.evidence.notes}
    if (len(projection.decisions) != len(originals)
            or {d.note.id for d in projection.decisions} != set(originals)
            or any(d.note != originals[d.note.id] for d in projection.decisions)):
        raise ValueError("Projection decisions do not preserve original candidates")
    references = {r.id:r for r in projection.evidence.references}
    if (len(projection.references) != len(references)
            or {r.reference.id for r in projection.references} != set(references)
            or any(r.reference != references[r.reference.id] for r in projection.references)):
        raise ValueError("Projection does not preserve semantic references")
    partial = {item.note_id: item.initial_lines for item in projection.partial}
    decisions = {d.note.id: d for d in projection.decisions}
    if len(partial) != len(projection.partial) or any(
        note_id not in decisions or not decisions[note_id].admitted
        or type(count) is not int or not 0 < count <= len(decisions[note_id].note.content)
        for note_id, count in partial.items()
    ):
        raise ValueError("Invalid partial note ownership")
    expected = []
    for d in projection.decisions:
        if d.admitted:
            remaining = partial.get(d.note.id, len(d.note.content))
            for i, s in enumerate(d.note.segments):
                for loc in s.lines[:remaining]:
                    if not source.valid(loc, whole_line=True):
                        raise ValueError("Admitted content has invalid provenance")
                    expected.append(OwnedInterval(source.interval(loc),d.note.id,i))
                remaining -= min(remaining, len(s.lines))
    actual = [p for p in projection.intervals if p.note_id is not None]
    if sorted(actual, key=lambda p:p.source) != sorted(expected, key=lambda p:p.source):
        raise ValueError("Projection owners differ from admitted note segments")
    if list(projection.intervals) != sorted(projection.intervals, key=lambda p:p.source):
        raise ValueError("Projection intervals are not in native order")
    if any(type(p.source.page) is not int or p.source.page not in source.pages
           for p in projection.intervals):
        raise ValueError("Projection interval page unavailable")
    if projection.uncertain:
        starts = [(p.source.page, p.source.start) for p in projection.intervals]
        if [item.source for item in projection.uncertain] != sorted({item.source for item in projection.uncertain}):
            raise ValueError("Uncertain residual intervals are not unique and ordered")
        for item in projection.uncertain:
            index = bisect_right(starts, (item.source.page, item.source.start)) - 1
            retained = projection.intervals[index] if index >= 0 else None
            if (retained is None or retained.note_id is not None or not item.reasons
                    or not set(item.note_ids) <= originals.keys() or retained.source.page != item.source.page
                    or not retained.source.start <= item.source.start < item.source.end <= retained.source.end):
                raise ValueError("Uncertain interval is outside the residual source")
    coverage = []
    for page in projection.original:
        cursor = 0
        parts = [p for p in projection.intervals if p.source.page == page.page]
        fragments = []
        note_characters = 0
        for part in parts:
            span = part.source
            if (type(span.start) is not int or type(span.end) is not int
                    or span.start != cursor or not cursor < span.end <= len(page.native_text)
                    or part.note_id is None and part.segment is not None
                    or part.note_id is not None and (type(part.segment) is not int or part.segment < 0)):
                raise ValueError("Projection gap, overlap or invalid range")
            fragments.append(page.native_text[span.start:span.end])
            if part.note_id is not None:
                note_characters += span.end - span.start
            cursor = span.end
        if cursor != len(page.native_text) or "".join(fragments) != page.native_text:
            raise ValueError("Projection is not exactly reversible")
        coverage.append(PageCoverage(page.page, cursor, cursor-note_characters, note_characters,
            len(parts), True, sha256(page.native_text.encode("utf-8")).hexdigest()))
    for ref in projection.references:
        if ref.native_valid:
            span = source.interval(ref.reference.visible_label)
            if span is None or not source.valid(ref.reference.visible_label):
                raise ValueError("Semantic reference has invalid provenance")
            if any(p.source.page == span.page and max(p.source.start,span.start) < min(p.source.end,span.end)
                   for p in actual):
                raise ValueError("Semantic reference consumed by note")
    return tuple(coverage)


def reconstruct_native(projection: NoteProjection) -> tuple[tuple[int, str], ...]:
    """Reassemble by original positions, after independently checking coverage."""
    validate_projection(projection)
    return tuple((p.page, "".join(p.native_text[i.source.start:i.source.end]
        for i in projection.intervals if i.source.page == p.page)) for p in projection.original)
