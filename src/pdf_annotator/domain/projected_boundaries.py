"""Explicit structural boundaries around native note exclusions; no normalization."""

from dataclasses import dataclass
import re

from .note_evidence import NativeLine, PageEvidence
from .note_projection import NativeInterval, NoteProjection
from .normalization_ledger import NativeTextSource


@dataclass(frozen=True, slots=True)
class NativeM24Context:
    source: NativeTextSource
    paragraph_breaks: frozenset[int]
    protected_breaks: frozenset[int]


@dataclass(frozen=True, slots=True)
class BoundaryDecision:
    page: int
    start: int
    end: int
    disposition: str
    note_ids: tuple[str, ...]
    reasons: tuple[str, ...]
    uncertain: bool = False
    next_page: int | None = None


@dataclass(frozen=True, slots=True)
class ExclusionZone:
    start: int
    end: int
    note_ids: tuple[str, ...]
    disposition: str
    reasons: tuple[str, ...]
    uncertain: bool = False


@dataclass(frozen=True, slots=True)
class PageBoundaryPlan:
    page: int
    zones: tuple[ExclusionZone, ...]


def _zones(page: PageEvidence, owned: list, protected_lines: set[tuple[int,int,int]]
           ) -> tuple[list[ExclusionZone], list[NativeLine]]:
    claims = {(p.source.start,p.source.end) for p in owned}
    retained = [l for l in page.lines if (l.text.strip() or
                (l.page,l.block,l.line) in protected_lines and l.text)
                and (l.native_start,l.native_start+len(l.text)) not in claims]
    zones = []
    for claim in owned:
        before = [l for l in retained if l.native_start+len(l.text) <= claim.source.start]
        after = [l for l in retained if l.native_start >= claim.source.end]
        start = before[-1].native_start+len(before[-1].text) if before else 0
        end = after[0].native_start if after else len(page.native_text)
        value = ExclusionZone(start,end,(claim.note_id,),"pending",())
        if zones and start <= zones[-1].end:
            prior = zones.pop()
            value = ExclusionZone(prior.start,max(prior.end,end),
                                  tuple(sorted(set(prior.note_ids+value.note_ids))),"pending",())
        zones.append(value)
    return zones,retained


def _carry(left: NativeLine | None, right: NativeLine | None, context: NativeM24Context) -> tuple[bool, tuple[str, ...]]:
    if left is None or right is None:
        return False,("missing_adjacent_residual_line",)
    end = left.native_start+len(left.text)
    boundary = re.match(r"\r\n|[\r\n\v\f\x85\u2028\u2029]",context.source.text[end:])
    if boundary is None:
        return False,("native_body_boundary_unavailable",)
    lf = end+boundary.group().find("\n") if "\n" in boundary.group() else end
    if lf in context.paragraph_breaks:
        return False,("original_m24_paragraph_end",)
    if lf in context.protected_breaks:
        return False,("guarded_native_boundary",)
    if len(left.text.split()) < 3 or len(right.text.split()) < 3:
        return False,("short_continuation_context",)
    if left.text.rstrip().endswith((".","!","?","»",'"',"”")):
        return False,("closed_tail_uncertain_continuation",)
    if not right.text or right.text[0].isspace() or not right.text[0].islower():
        return False,("incoming_start_not_supported_as_continuation",)
    fonts_left = {s.font for s in left.spans if s.size >= .9*left.size}
    fonts_right = {s.font for s in right.spans if s.size >= .9*right.size}
    if (not left.horizontal or not right.horizontal or left.size <= 0
            or abs(left.size-right.size) > .1*left.size
            or abs(left.bbox[0]-right.bbox[0]) > .5*left.size
            or not fonts_left.intersection(fonts_right)):
        return False,("incompatible_residual_typography",)
    return True,("unfinished_unconfirmed_tail","compatible_native_typography","unindented_lowercase_continuation")


def plan_boundaries(projection: NoteProjection, contexts: tuple[NativeM24Context, ...], *,
                    editorial_edges: dict[int, tuple[bool, tuple[str, ...]]] | None = None,
                    editorial_joins: dict[int, frozenset[int]] | None = None,
                    ) -> tuple[tuple[PageBoundaryPlan, ...], tuple[BoundaryDecision, ...]]:
    """Internal gaps always split; page-edge carry requires positive support."""
    raw,retained = {},{}
    protected_lines = {(p.page,p.block,p.line) for d in projection.decisions if not d.admitted
                       for p in d.note.content}
    uncertain = {item.source for item in projection.uncertain}
    if uncertain:
        protected_lines.update((line.page, line.block, line.line)
            for page in projection.original for line in page.lines
            if line.native_start is not None
            and NativeInterval(page.page, line.native_start, line.native_start + len(line.text)) in uncertain)
    for p in projection.original:
        owned = [i for i in projection.intervals if i.source.page == p.page and i.note_id is not None]
        raw[p.page],retained[p.page] = _zones(p,owned,protected_lines)
    carry,force_end,edges = set(),set(),[]
    for left,right in zip(projection.original,projection.original[1:]):
        tail = bool(raw[left.page] and raw[left.page][-1].end == len(left.native_text))
        head = bool(raw[right.page] and raw[right.page][0].start == 0)
        override = editorial_edges.get(left.page) if editorial_edges else None
        if not (tail or head or override):
            continue
        yes,reasons = override or _carry(retained[left.page][-1] if retained[left.page] else None,
                                         retained[right.page][0] if retained[right.page] else None,
                                         contexts[left.page-1])
        if yes:
            carry.add(left.page)
        elif retained[left.page]:
            force_end.add(left.page)
        edges.append(BoundaryDecision(left.page,len(left.native_text),len(left.native_text),
            "continue_across_page" if yes else "separate_across_page",(),reasons,
            not yes and reasons != ("original_m24_paragraph_end",),right.page))
    plans,decisions = [],[]
    for p in projection.original:
        zones = []
        for z in raw[p.page]:
            if not retained[p.page]:
                disposition,reasons,uncertain = "note_only_page",("no_residual_text_line",),False
            elif z.start == 0:
                disposition,reasons,uncertain = "leading_exclusion",("no_preceding_residual_text",),False
            elif z.end == len(p.native_text) and p.page in carry:
                disposition,reasons,uncertain = "open_page_tail",("supported_page_continuation",),False
            elif z.end == len(p.native_text):
                disposition,reasons,uncertain = "hard_page_tail",("conservative_structural_end",),True
            elif editorial_joins and z.start in editorial_joins.get(p.page, ()):
                disposition,reasons,uncertain = "open_internal_gap",("adjacent_prose_across_native_note",),False
            else:
                disposition,reasons,uncertain = "hard_internal_gap",("excluded_native_region_is_barrier",),True
            zones.append(ExclusionZone(z.start,z.end,z.note_ids,disposition,reasons,uncertain))
        if p.page in force_end and not (zones and zones[-1].end == len(p.native_text)):
            start = retained[p.page][-1].native_start+len(retained[p.page][-1].text)
            zones.append(ExclusionZone(start,len(p.native_text),(),"hard_page_tail",
                ("explicit_editorial_page_boundary",) if editorial_edges and p.page in editorial_edges else
                ("following_page_starts_with_exclusion",),True))
        plans.append(PageBoundaryPlan(p.page,tuple(zones)))
        decisions.extend(BoundaryDecision(p.page,z.start,z.end,z.disposition,z.note_ids,z.reasons,z.uncertain)
                         for z in zones)
    return tuple(plans),tuple(sorted(decisions+edges,key=lambda d:(d.page,d.start,d.end,d.disposition)))
