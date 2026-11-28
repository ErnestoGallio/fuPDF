"""Editorial roles as read-only views of the M26 reconstruction and ledger."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import groupby
import re
from statistics import median
from typing import Literal

from .editorial_layout import LayoutEvidence, _NUMBER, _closed, _compatible, _folio, _style, _width
from .note_evidence import NativeLine, PageEvidence
from .note_projection import OwnedInterval
from .projected_reconstruction import ParagraphProvenance, ProjectedReconstruction
from .text_batching import Paragraph


Role = Literal["paragraph", "heading", "caption", "note", "running_header", "page_number", "unknown"]
_ROMAN = re.compile(r"(?=[IVXLCDM]+$)M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})"
                    r"(?:IX|IV|V?I{0,3})", re.I)
_CAPTION = re.compile(r"^(?:fig(?:ura|ure)?\.?|tab(?:ella|le)?\.?|tavola)\s*[:–—-]\s*\S", re.I)
_SECTION = re.compile(r"^(?:\d+(?:\.\d+)*[.)]?|[IVXLCDM]+\.)\s+\D")


@dataclass(frozen=True, slots=True)
class EditorialElement:
    id: str
    role: Role
    evidence: tuple[str, ...]
    paragraph: Paragraph | None = None
    provenance: ParagraphProvenance | None = None
    output_range: tuple[int, int] | None = None
    note_intervals: tuple[OwnedInterval, ...] = ()
    incomplete: bool = False

    @property
    def uncertain(self) -> bool:
        return self.role == "unknown" or self.incomplete


@dataclass(frozen=True, slots=True)
class EditorialClassification:
    source: ProjectedReconstruction
    elements: tuple[EditorialElement, ...]

    def text(self, element: EditorialElement) -> str:
        if element.paragraph is not None and element.output_range is not None:
            return element.paragraph.text[slice(*element.output_range)]
        return "\n".join(self.source.projection.original[r.source.page-1].native_text[r.source.start:r.source.end]
                         for r in element.note_intervals)


def _roman(text: str) -> int:
    values = {"I":1, "V":5, "X":10, "L":50, "C":100, "D":500, "M":1000}
    items = [values[c] for c in text.strip().upper()]
    return sum(-n if i+1 < len(items) and n < items[i+1] else n for i,n in enumerate(items))


def _repeated_margins(
    pages: tuple[PageEvidence, ...], rows: list[tuple[NativeLine, ...]],
) -> set[tuple[int,int]]:
    patterns: dict[tuple, list[tuple[NativeLine,float,float]]] = defaultdict(list)
    for page, lines in zip(pages,rows,strict=True):
        if len(lines) < 4:
            continue
        for line in lines:
            text = line.text.strip()
            side = "head" if line.bbox[3] <= .13 * page.height else (
                "foot" if line.bbox[1] >= .87 * page.height else "")
            if (not side or not line.horizontal or not 3 <= len(text) <= 120
                    or not 2 <= len(text.split()) <= 16 or not any(c.isalpha() for c in text)
                    or _width(line) > .66 * page.width or _closed(line)):
                continue
            # Confirm isolation from the closest inside text on the same page.
            if side == "head":
                spacing = min((l.bbox[1]-line.bbox[3] for l in lines if l.bbox[1] >= .14*page.height),
                              default=0)
            else:
                spacing = min((line.bbox[1]-l.bbox[3] for l in lines if l.bbox[3] <= .86*page.height),
                              default=0)
            if spacing < 1.25 * line.size:
                continue
            fonts = tuple(dict.fromkeys(s.font for s in line.spans))
            patterns[(" ".join(text.casefold().split()), side, round(line.size,1), fonts)].append(
                (line,line.bbox[1]/page.height,line.bbox[0]/page.width))
    confirmed = set()
    for matches in patterns.values():
        for line,y,x in matches:
            peers = {other.page for other,yy,xx in matches
                     if abs(y-yy) <= .02 and (abs(x-xx) <= .08 or other.page%2 != line.page%2)}
            if len(peers) >= 3:
                confirmed.add((line.page,line.native_start))
    return confirmed


def _extra_block_roles(page: PageEvidence, rows: tuple[NativeLine, ...], evidence: LayoutEvidence,
                       known: dict[int, tuple[Role,str]]) -> None:
    candidates = [l for l in rows if l.horizontal and len(l.text.split()) >= 6 and _width(l) >= .4*page.width]
    # The reused prose size is preferred. On a cover compare an isolated
    # heading with the actual smaller type on that page.
    normal = [l.size for l in rows if l.horizontal and len(l.text.split()) >= 3 and l.size > 0]
    em = evidence.em or (median(l.size for l in candidates) if len(candidates)>=3
                         else median(normal) if len(normal)>=6 else 0)
    if not em:
        return
    for _, group in groupby(rows,key=lambda l:l.block):
        lines = tuple(group)
        if len(lines)>4 or any(l.native_start in known or not l.horizontal for l in lines):
            continue
        first,last = lines[0],lines[-1]
        text = " ".join(l.text.strip() for l in lines)
        if not text or not any(c.isalpha() for c in text):
            continue
        gap_before = min((first.bbox[1]-l.bbox[3] for l in rows if l.bbox[3]<=first.bbox[1]), default=3*em)
        gap_after = min((l.bbox[1]-last.bbox[3] for l in rows if l.bbox[1]>=last.bbox[3]), default=3*em)
        if (_CAPTION.match(text) and all(_style(l,2) or l.size <= .94*em for l in lines)
                and max(gap_before,gap_after) >= .6*em and last.bbox[1]-first.bbox[1] <= 4*em):
            role,reason = "caption","isolated_caption_label_and_typography"
        elif (len(text.split()) <= 16 and not _closed(last)
              and max(gap_before,gap_after) >= .8*em
              and any(0 <= l.bbox[1]-last.bbox[3] <= .25*page.height
                      and max(first.bbox[0],l.bbox[0]) < min(first.bbox[2],l.bbox[2])
                      and len(l.text.split()) >= 4 for l in rows)
              and (min(l.size for l in lines) >= 1.14*em
                   or _SECTION.match(text) and max(gap_before,gap_after) >= 1.65*em
                   or all(_style(l,16) for l in lines) and min(gap_before,gap_after)>=.6*em
                   and _width(last) < .8*page.width)):
            role,reason = "heading","isolated_short_block_with_size_emphasis_or_section_label"
        else:
            continue
        known.update((l.native_start,(role,reason)) for l in lines)
    for line, following in zip(rows,rows[1:]):
        if (line.native_start not in known and known.get(following.native_start,(None,))[0] == "heading"
                and _ROMAN.fullmatch(line.text.strip().rstrip("."))
                and line.size >= em and 0 <= following.bbox[1]-line.bbox[3] <= 2*em
                and abs(sum(line.bbox[::2])-sum(following.bbox[::2])) <= 3*em):
            known[line.native_start] = known[following.native_start]


def _prose(line: NativeLine, evidence: LayoutEvidence) -> bool:
    return (evidence.prose and line.horizontal and not _style(line,16)
            and .91*evidence.em <= line.size <= 1.09*evidence.em
            and (abs(line.bbox[0]-evidence.left) <= 2.6*evidence.em
                 or abs(line.bbox[2]-evidence.right) <= 1.4*evidence.em
                 and _width(line) >= .45*(evidence.right-evidence.left))
            and _width(line) >= .23*(evidence.right-evidence.left)
            and len(line.text.split()) >= 4 and any(c.isalpha() for c in line.text))


def _native_roles(source: ProjectedReconstruction) -> dict[tuple[int,int,int], tuple[Role,str]]:
    pages = source.projection.original
    owned = {(p.source.page,p.source.start) for p in source.projection.intervals if p.note_id}
    rows = [tuple(l for l in p.lines if l.text.strip() and (p.page,l.native_start) not in owned) for p in pages]
    repeated = _repeated_margins(pages,rows)
    arabic, roman = ([_folio(page,lines,pattern,colocated_footer=True)
                      for page,lines in zip(pages,rows,strict=True)] for pattern in (_NUMBER,_ROMAN))
    result = {}
    for i,(page,lines,evidence) in enumerate(zip(pages,rows,source.layout_evidence,strict=True)):
        known = {}
        for offset,reason in evidence.autonomous:
            role = ("page_number" if reason == "folio" else "caption" if reason.startswith("autonomous_caption")
                    else "unknown" if reason == "autonomous_credit_boundary" else "heading")
            known[offset] = (role, "m26.2b_" + reason.split(":")[0])
        for series, parse, reason in ((arabic,int,"marginal_arabic_progression"),
                                      (roman,_roman,"marginal_roman_progression")):
            candidate = series[i]
            if candidate is not None and any(0 <= i+d < len(series) and (peer := series[i+d]) is not None
                    and _compatible(candidate,peer) and parse(peer.text)==parse(candidate.text)+d for d in (-1,1)):
                if known.get(candidate.native_start,(None,))[0] != "page_number":
                    known[candidate.native_start] = ("page_number",reason)
        for line in lines:
            if ((page.page,line.native_start) in repeated
                    and known.get(line.native_start,(None,))[0] != "page_number"):
                known[line.native_start] = ("running_header","isolated_repeated_marginal_text")
        _extra_block_roles(page,lines,evidence,known)
        for line in lines:
            resolved = known.get(line.native_start)
            if resolved is not None and resolved[0] == "heading" and _NUMBER.fullmatch(line.text.strip()):
                resolved = None
            if resolved is None:
                resolved = (("paragraph","supported_prose_lane") if _prose(line,evidence)
                            else ("unknown","insufficient_independent_role_evidence"))
            result[page.page,line.block,line.line] = resolved
    return result


def _wrapped_tail(previous: NativeLine, tail: NativeLine, earlier: NativeLine | None,
                  evidence: LayoutEvidence) -> bool:
    em = previous.size
    gap = tail.bbox[1]-previous.bbox[1]
    same_block = previous.block == tail.block and previous.line+1 == tail.line and gap <= 1.75*em
    separate_rows = (earlier is not None and earlier.page == tail.page and evidence.prose
                     and earlier.block+1 == previous.block == tail.block-1
                     and earlier.line == previous.line == tail.line == 0 and _compatible(earlier,previous)
                     and gap <= 2.05*em and abs(gap-(previous.bbox[1]-earlier.bbox[1])) <= .14*em
                     and abs(earlier.bbox[0]-previous.bbox[0]) <= .35*em
                     and abs(tail.bbox[0]-previous.bbox[0]) <= .35*em
                     and abs(earlier.bbox[2]-previous.bbox[2]) <= .55*em
                     and previous.bbox[2] >= evidence.right-.7*em and _width(tail) <= .55*_width(previous))
    return (previous.page == tail.page and (same_block or separate_rows)
            and _compatible(previous,tail) and not _closed(previous) and not _style(tail, 16)
            and tail.text.lstrip()[:1].islower()
            and gap >= .75*em and tail.bbox[0] <= previous.bbox[0]+.55*em
            and tail.bbox[2] <= previous.bbox[2]+.55*em)


def classify_editorial(source: ProjectedReconstruction) -> EditorialClassification:
    if (not source.editorial_layout
            or tuple(e.page for e in source.layout_evidence) != tuple(p.page for p in source.pages)):
        raise ValueError("Classification requires the bound M26.2b layout")
    native = _native_roles(source)
    rows = {(l.page,l.block,l.line):l for page in source.projection.original for l in page.lines}
    uncertain = defaultdict(list)
    for item in source.projection.uncertain:
        uncertain[item.source.page].append(item.source)
    elements = []
    for paragraph, provenance in zip(source.body.paragraphs,source.provenance,strict=True):
        fallback = ("unknown","insufficient_independent_role_evidence")
        fragments = []
        native_keys = tuple(dict.fromkeys((n.page,n.block,n.line) for c in provenance.contributions for n in c.native))
        tail_key = native_keys[-1] if len(native_keys)>=2 else None
        if tail_key is not None:
            last, previous = rows.get(tail_key), rows.get(native_keys[-2])
            earlier = rows.get(native_keys[-3]) if len(native_keys)>=3 else None
            previous_role = native.get(native_keys[-2], fallback)
            if (last is None or previous is None or previous_role[0] != "paragraph"
                    or native.get(tail_key, fallback) != fallback
                    or not _wrapped_tail(previous,last,earlier,source.layout_evidence[last.page-1])
                    or any(r.start < last.native_start+len(last.text) and last.native_start < r.end
                           for r in uncertain.get(last.page, ()))):
                tail_key = None
        for c in provenance.contributions:
            if c.synthetic:
                role = fragments[-1][2] if fragments else fallback
            else:
                n, = c.native
                key = (n.page,n.block,n.line)
                role = previous_role if key == tail_key else native.get(key, fallback)
            if fragments and fragments[-1][2] == role:
                fragments[-1] = (fragments[-1][0],c.output.end,role)
            else:
                fragments.append((c.output.start,c.output.end,role))
        for start,end,(role,reason) in fragments:
            elements.append(EditorialElement(f"paragraph:{paragraph.id}:{start}",role,(reason,),
                                             paragraph,provenance,(start,end)))
    by_note = defaultdict(list)
    for item in source.projection.intervals:
        if item.note_id is not None:
            by_note[item.note_id].append(item)
    incomplete = {p.note_id for p in source.projection.partial}
    elements.extend(EditorialElement(f"note:{note}", "note", ("m26.2a_native_ownership",),
                    note_intervals=tuple(items),incomplete=note in incomplete) for note,items in by_note.items())
    return EditorialClassification(source,tuple(elements))
