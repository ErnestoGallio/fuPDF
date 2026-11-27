"""Native note diagnostics, independent of Qt, PDF engines and DocumentIR."""

from dataclasses import asdict, dataclass
import json
from typing import Literal


Status = Literal["recognizable", "ambiguous", "unresolved"]
Box = tuple[float, float, float, float]
Quad = tuple[tuple[float, float], ...]
TEXT_SOURCE = "content-only-text-sort-false-unicode-v1"
ALGORITHM_VERSION = "m25.2b.4a-editorial-delimitation-v1"


@dataclass(frozen=True, slots=True)
class NativeSpan:
    start: int  # Unicode offsets within the layout line, not M24
    end: int
    size: float
    font: str
    flags: int
    baseline: float


@dataclass(frozen=True, slots=True)
class NativeLine:
    page: int
    block: int
    line: int
    text: str
    bbox: Box
    size: float
    spans: tuple[NativeSpan, ...]
    quads: tuple[Quad | None, ...]  # one slot per Unicode code point when acquired
    native_start: int | None
    horizontal: bool = True
    geometry_acquired: bool = True  # False: empty quads, acquisition not requested


@dataclass(frozen=True, slots=True)
class PageEvidence:
    page: int
    width: float
    height: float
    native_text: str
    lines: tuple[NativeLine, ...]
    separators: tuple[Box, ...] = ()
    mapping_exact: bool = True


@dataclass(frozen=True, slots=True)
class Placement:
    page: int
    block: int
    line: int
    line_range: tuple[int, int]
    native_range: tuple[int, int] | None
    bbox: Box
    quads: tuple[Quad | None, ...]
    geometry_exact: bool


def placement(line: NativeLine, start: int = 0, end: int | None = None) -> Placement:
    end = len(line.text) if end is None else end
    quads = line.quads[start:end]
    return Placement(line.page, line.block, line.line, (start, end),
                     None if line.native_start is None else
                     (line.native_start + start, line.native_start + end),
                     line.bbox, quads, line.geometry_acquired and
                     len(quads) == end - start and all(q is not None for q in quads))


@dataclass(frozen=True, slots=True)
class NoteSegment:
    page: int
    lines: tuple[Placement, ...]
    relation: Literal["initial", "continuation"]
    evidence: tuple[str, ...]
    text_source: str = TEXT_SOURCE


@dataclass(frozen=True, slots=True)
class ContinuationHypothesis:
    page: int
    lines: tuple[Placement, ...]
    note_candidates: tuple[str, ...]
    evidence: tuple[str, ...]
    status: Status = "unresolved"


@dataclass(frozen=True, slots=True)
class NoteCandidate:
    id: str
    proposed_type: Literal["footnote", "endnote"]
    page: int
    original_text: str
    label: str
    label_placement: Placement
    content: tuple[Placement, ...]
    paragraph_starts: tuple[int, ...]  # indices in content; hypotheses only
    evidence: tuple[str, ...]
    status: Status
    scope: str | None = None  # diagnostic chapter hypothesis, not an IR section
    section: str | None = None
    reference_candidates: tuple[str, ...] = ()
    logical_id: str = ""
    segments: tuple[NoteSegment, ...] = ()
    content_integrity: Literal["bounded", "potentially_partial", "undetermined"] = "undetermined"
    integrity_evidence: tuple[str, ...] = ()
    internal_list_items: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class ReferenceCandidate:
    id: str
    page: int
    original_text: str
    label: str
    visible_label: Placement
    insertion_offset: int | None  # native boundary before the visible label
    insertion_point: tuple[float, float] | None
    context: str
    evidence: tuple[str, ...]
    status: Status
    note_candidates: tuple[str, ...] = ()
    link_status: Status = "unresolved"
    scope: str | None = None


@dataclass(frozen=True, slots=True)
class SectionCandidate:
    id: str
    proposed_type: Literal["endnote_section"]
    page: int
    original_text: str
    location: Placement
    evidence: tuple[str, ...]
    status: Status
    note_candidates: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class NoteDiagnostics:
    notes: tuple[NoteCandidate, ...]
    references: tuple[ReferenceCandidate, ...]
    sections: tuple[SectionCandidate, ...]
    continuations: tuple[ContinuationHypothesis, ...] = ()

    def payload(self, pages: tuple[PageEvidence, ...], *, schema_version: int = 2) -> dict:
        if type(schema_version) is not int or schema_version not in (1, 2):
            raise ValueError("Unsupported note diagnostic schema version")
        notes = [asdict(n) for n in self.notes]
        if schema_version == 1:
            for note in notes:
                for field in ("logical_id", "segments", "content_integrity", "integrity_evidence", "internal_list_items"):
                    del note[field]
        payload = {
            "schema_version": schema_version, "algorithm": ALGORITHM_VERSION,
            "text_source": TEXT_SOURCE,
            "offset_contract": "Unicode [start,end); native page text before M24 normalization; no M24 mapping",
            "coordinate_contract": "unrotated PyMuPDF page points",
            "placement_contract": "bbox is the containing native line; quads describe the selected range; null quad means unavailable",
            "reading_order": "native sort=False; no geometric reordering",
            "pages": [{"page": p.page, "width": p.width, "height": p.height,
                       "mapping_exact": p.mapping_exact,
                       "mapping_warning": None if p.mapping_exact else
                       "Layout text differs from native text; native offsets unavailable",
                       "native_text": p.native_text,
                       # Candidate placements carry their glyph quads. The
                       # page inventory needs only line/span facts; repeating
                       # every glyph here would swamp a no-note diagnostic.
                       "lines": [{"block": l.block, "line": l.line, "text": l.text,
                                  "bbox": l.bbox, "size": l.size,
                                  "spans": [asdict(s) for s in l.spans],
                                  "native_start": l.native_start, "horizontal": l.horizontal}
                                 for l in p.lines],
                       "separators": p.separators} for p in pages],
            "notes": notes,
            "references": [asdict(r) for r in self.references],
            "sections": [asdict(s) for s in self.sections],
        }
        if schema_version == 2:
            payload["integrity_contract"] = "bounded means supported delimitation, not absolute completeness; independent of identification and links"
            payload["identity_contract"] = "logical_id follows native note-start order, independent of page numbers; id remains the legacy source locator"
            payload["continuations"] = [asdict(c) for c in self.continuations]
        return payload

    def json(self, pages: tuple[PageEvidence, ...], *, schema_version: int = 2) -> str:
        return json.dumps(self.payload(pages, schema_version=schema_version), ensure_ascii=False, sort_keys=True, indent=2) + "\n"
