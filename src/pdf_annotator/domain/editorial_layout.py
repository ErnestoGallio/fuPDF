"""Conservative paragraph evidence over the unchanged M26 native partition."""

from collections import Counter
from bisect import bisect_right
from dataclasses import dataclass
from itertools import groupby
import re
from statistics import median

from .note_evidence import NativeLine, PageEvidence
from .note_projection import NoteProjection
from .projected_boundaries import BoundaryDecision, NativeM24Context


_NUMBER = re.compile(r"[0-9]{1,5}")
_CAPTION_LABEL = re.compile(r"^(?:fig(?:ura|ure)?\.?|tab(?:ella|le)?\.?|tavola)\s+\d+\b", re.I)
_TERMINAL = (".", "!", "?", "…")


def _end(line: NativeLine) -> int:
    return line.native_start + len(line.text)


def _width(line: NativeLine) -> float:
    return line.bbox[2] - line.bbox[0]


def _closed(line: NativeLine) -> bool:
    return line.text.rstrip().rstrip("»”’\")]").endswith(_TERMINAL)


def _font(line: NativeLine) -> str:
    weights: Counter[str] = Counter()
    for span in line.spans:
        if span.size >= .9 * line.size:
            weights[span.font] += span.end - span.start
    return weights.most_common(1)[0][0] if weights else ""


def _style(line: NativeLine, flag: int) -> bool:
    return sum(s.end - s.start for s in line.spans if s.flags & flag) >= .75 * len(line.text)


def _compatible(left: NativeLine, right: NativeLine) -> bool:
    return (left.horizontal and right.horizontal and abs(left.size - right.size) <= .08 * left.size
            and _font(left) == _font(right) != "")


@dataclass(frozen=True, slots=True)
class LineMove:
    start: int
    end: int
    before: int


@dataclass(frozen=True, slots=True)
class EditorialPage:
    breaks: frozenset[int]
    joins: frozenset[int]
    move: LineMove | None = None
    evidence: "LayoutEvidence | None" = None


@dataclass(frozen=True, slots=True)
class LayoutEvidence:
    """Native offsets of autonomous rows and the prose lane already used by M26.2b."""

    page: int
    em: float
    left: float
    right: float
    prose: bool
    autonomous: tuple[tuple[int, str], ...]


@dataclass(frozen=True, slots=True)
class _Page:
    page: PageEvidence
    rows: tuple[NativeLine, ...]
    em: float
    left: float
    right: float
    prose: bool
    folio: NativeLine | None
    autonomous: dict[int, str]
    base_breaks: frozenset[int]
    move: LineMove | None
    decisions: tuple[BoundaryDecision, ...]


def _folio(page: PageEvidence, rows: tuple[NativeLine, ...], pattern: re.Pattern[str] = _NUMBER,
           *, colocated_footer: bool = False, sparse: bool = False) -> NativeLine | None:
    if not rows or (len(rows) < 4 and not sparse):
        return None
    candidates = [line for line in (rows if colocated_footer or len(rows) == 1 else (rows[0], rows[-1]))
                  if line.horizontal and pattern.fullmatch(line.text.strip())
                  and line.bbox[1] > .87 * page.height and _width(line) <= 3 * line.size
                  and all(other.bbox[3] < line.bbox[1] or colocated_footer
                          and abs(other.bbox[1]-line.bbox[1]) <= .45*line.size
                          and (other.bbox[2] < line.bbox[0] or other.bbox[0] > line.bbox[2])
                          for other in rows if other is not line)]
    return candidates[0] if len(candidates) == 1 else None


def _confirmed_folio(row: NativeLine | None, before: NativeLine | None,
                     after: NativeLine | None) -> bool:
    if row is None:
        return False
    value = int(row.text)
    return any(other is not None and int(other.text) == value + delta
               and _compatible(row, other) for other, delta in ((before, -1), (after, 1)))


def _profile(page: PageEvidence, rows: tuple[NativeLine, ...]) -> tuple[float, float, float, bool]:
    wide = [l for l in rows if l.horizontal and l.size > 0 and _width(l) >= .43 * page.width
            and len(l.text.split()) >= 6]
    if len(wide) < 3:
        return 0, 0, 0, False
    em = median(l.size for l in wide)
    right = median(l.bbox[2] for l in wide)
    aligned = [l for l in wide if abs(l.bbox[2] - right) <= 1.3 * em and .9 * em <= l.size <= 1.1 * em]
    left = median(l.bbox[0] for l in aligned) if aligned else 0
    return em, left, right, len(aligned) >= max(3, .68 * len(wide))


def _section_divider(page: PageEvidence, rows: tuple[NativeLine, ...], neighboring_em: float) -> bool:
    if not neighboring_em or not 1 <= len(rows) <= 3:
        return False
    first, last = rows[0], rows[-1]
    return (all(l.block == first.block and l.horizontal and _style(l, 16)
                and l.size >= 1.35 * neighboring_em
                and abs((l.bbox[0]+l.bbox[2])/2-page.width/2) <= .13*page.width for l in rows)
            and .16*page.height <= first.bbox[1] <= .60*page.height
            and last.bbox[3]-first.bbox[1] <= 5*neighboring_em
            and 2 <= sum(len(l.text.split()) for l in rows) <= 12
            and any(c.isalpha() for l in rows for c in l.text) and not _closed(last))


def _opening_heading(page: PageEvidence, rows: tuple[NativeLine, ...], em: float) -> tuple[NativeLine, ...]:
    if not em or not rows or rows[0].bbox[1] > .25*page.height:
        return ()
    first, *following = (tuple(group) for _, group in groupby(rows, key=lambda l: l.block))
    if not following or not 1 <= len(first) <= 4:
        return ()
    body = following[0][0]
    if (not _closed(first[0]) and all(l.horizontal and _style(l, 16) and l.size >= 1.04*em for l in first)
            and sum(len(l.text.split()) for l in first) <= 18
            and 1.25*em <= body.bbox[1]-first[-1].bbox[3] <= .16*page.height
            and abs(first[0].bbox[0]-body.bbox[0]) <= em and len(body.text.split()) >= 6
            and not _style(body, 16) and .88*em <= body.size <= 1.12*em):
        return first
    return ()


def _closing_credit(rows: tuple[NativeLine, ...]) -> NativeLine | None:
    if len(rows) < 3:
        return None
    previous, last = rows[-2:]
    words = last.text.split()
    if (last.horizontal and previous.block != last.block and _closed(previous)
            and 2 <= len(words) <= 5 and all(word[:1].isupper() and word.isalpha() for word in words)
            and last.size >= previous.size and last.bbox[1]-previous.bbox[3] >= 1.25*last.size
            and abs(last.bbox[2]-max(l.bbox[2] for l in rows[:-1])) <= last.size
            and last.bbox[0]-previous.bbox[0] >= 4*last.size):
        return last
    return None


def _autonomous(
    rows: tuple[NativeLine, ...], folio: NativeLine | None, em: float, width: float,
) -> dict[int, str]:
    result = {folio.native_start: "folio"} if folio is not None else {}
    if not em:
        return result
    for _, members in groupby(rows, key=lambda l: l.block):
        lines = tuple(members)
        first, last = lines[0], lines[-1]
        label = first.text.strip()
        if len(lines) > 4 or not all(l.horizontal for l in lines):
            continue
        if (_CAPTION_LABEL.match(label)
                and all(_style(l, 2) or l.size < .95 * em for l in lines)
                and last.bbox[1] - first.bbox[1] <= 5 * em):
            kind = "autonomous_caption_boundary"
        elif (len(" ".join(l.text for l in lines).split()) <= 14
              and all(_style(l, 16) and l.size >= .95 * em for l in lines)
              and not _closed(last) and _width(last) <= .83 * width):
            kind = "autonomous_heading_boundary"
        else:
            continue
        # All rows of one verified block share a label so the internal wraps
        # still use M24. The boundaries are only at entry and exit.
        result.update((line.native_start, f"{kind}:{first.native_start}") for line in lines)
    return result


def _move_heading(rows: tuple[NativeLine, ...], roles: dict[int, str], em: float) -> LineMove | None:
    flow = tuple(row for row in rows if roles.get(row.native_start) != "folio")
    if not flow or roles.get(flow[0].native_start):
        return None
    first = flow[0]
    candidates = []
    for role, group in groupby(flow, key=lambda l: roles.get(l.native_start)):
        if role and role.startswith("autonomous_heading_boundary"):
            lines = tuple(group)
            left, right = lines[0], lines[-1]
            if (left.native_start > first.native_start and 0 <= first.bbox[1] - right.bbox[3] <= 4 * em
                    and max(left.bbox[0], first.bbox[0]) < min(left.bbox[2], first.bbox[2])
                    and all(other.bbox[1] >= first.bbox[1] for other in flow if other not in lines)):
                candidates.append(LineMove(left.native_start, _end(right) + 1, first.native_start))
    return candidates[0] if len(candidates) == 1 else None


def _ordered(rows: tuple[NativeLine, ...], move: LineMove | None) -> tuple[NativeLine, ...]:
    if move is None:
        return rows
    moved = tuple(l for l in rows if move.start <= l.native_start < move.end)
    others = tuple(l for l in rows if not move.start <= l.native_start < move.end)
    index = next(i for i,l in enumerate(others) if l.native_start == move.before)
    return others[:index] + moved + others[index:]


def _whole_line_move(page: PageEvidence, move: LineMove) -> bool:
    raw = page.native_text
    return (all(0 <= p <= len(raw) and (not p or raw[p-1] == "\n")
                for p in (move.start, move.end, move.before))
            and (move.before < move.start or move.end < move.before))


def _edges(
    page: _Page, rows: tuple[NativeLine, ...],
) -> tuple[frozenset[int], tuple[BoundaryDecision, ...]]:
    breaks = set()
    decisions = []
    for index, (left, right) in enumerate(zip(rows, rows[1:])):
        end = _end(left)
        label, following = page.autonomous.get(left.native_start), page.autonomous.get(right.native_start)
        if label != following and (label or following):
            reason = "different_editorial_blocks"
        elif (page.prose and index + 2 < len(rows) and not label and end not in page.base_breaks
                and _paragraph_indent(page, left, right, rows[index + 2])):
            reason = "indented_start_after_closed_line"
        else:
            continue
        breaks.add(end)
        decisions.append(BoundaryDecision(page.page.page, end, end, "editorial_paragraph_boundary", (), (reason,)))
    return frozenset(breaks), tuple(decisions)


def _paragraph_indent(page: _Page, left: NativeLine, right: NativeLine, following: NativeLine) -> bool:
    em = page.em
    return (_compatible(left, right) and _compatible(right, following) and _closed(left)
            and right.text.strip()[:1].isupper()
            and .8 * em <= right.bbox[0] - left.bbox[0] <= 2.7 * em
            and abs(left.bbox[0] - following.bbox[0]) <= .45 * em
            and .8 * em <= right.bbox[1] - left.bbox[1] <= 2.1 * em
            and .8 * em <= following.bbox[1] - right.bbox[1] <= 2.1 * em
            and (left.block != right.block or _width(left) <= .8 * _width(following)))


def _crossing(left: _Page, right: _Page) -> tuple[bool | None, LineMove | None, str]:
    if not left.rows or not right.rows:
        return False, None, "empty_physical_page_barrier"
    if left.rows == (left.folio,) or right.rows == (right.folio,):
        return False, None, "folio_only_page_barrier"
    before, after = left.rows[-1], right.rows[0]
    if left.autonomous.get(before.native_start) or right.move:
        return False, None, "independent_editorial_element_at_edge"
    leading_folio = after is right.folio
    if leading_folio:
        after = right.rows[1]
    if right.autonomous.get(after.native_start):
        return False, None, "independent_editorial_element_at_edge"
    right_index = 1 if leading_folio else 0
    if (_closed(before) and after.text.strip()[:1].isupper() and right.prose
            and after.bbox[0] - right.left >= .8 * right.em and right_index + 1 < len(right.rows)
            and abs(right.rows[right_index + 1].bbox[0] - right.left) <= .45 * right.em):
        return False, None, "closed_sentence_and_fresh_start"
    strong = (left.prose and right.prose and _compatible(before, after) and not _closed(before)
              and after.text.strip()[:1].islower() and len(before.text.split()) >= 3
              and len(after.text.split()) >= 3 and after.bbox[1] <= .32 * right.page.height
              and before.bbox[2] >= left.right - 1.2 * left.em
              and abs(after.bbox[0] - right.left) <= .65 * right.em
              and .78 <= (left.right-left.left)/(right.right-right.left) <= 1.28)
    if not strong:
        return None, None, "continuation_not_independently_supported"
    reason = ("discretionary_hyphen_across_page"
              if before.text.rstrip().endswith("\xad") and after.text[:1].islower()
              else "compatible_lanes_full_unfinished_tail_lowercase_start")
    if not leading_folio:
        return True, None, reason
    extra, _ = _edges(right, right.rows)
    for index, row in enumerate(right.rows[1:-1], 1):
        if _end(row) in right.base_breaks or _end(row) in extra:
            move = LineMove(right.folio.native_start, after.native_start, right.rows[index + 1].native_start)
            if _whole_line_move(right.page, move):
                return True, move, reason
    return None, None, "no_supported_folio_destination"


def _parallel_tracks(page: PageEvidence, rows: tuple[NativeLine, ...]) -> bool:
    middle = page.width / 2
    left = [l for l in rows if l.bbox[2] <= middle and _width(l) >= .2 * page.width]
    right = [l for l in rows if l.bbox[0] >= middle and _width(l) >= .2 * page.width]
    return (len(left) >= 3 and len(right) >= 3
            and max(min(l.bbox[1] for l in left), min(l.bbox[1] for l in right))
            < min(max(l.bbox[3] for l in left), max(l.bbox[3] for l in right)))


def plan_editorial_layout(
    projection: NoteProjection, contexts: tuple[NativeM24Context, ...],
) -> tuple[tuple[EditorialPage, ...], dict[int, tuple[bool, tuple[str, ...]]], tuple[BoundaryDecision, ...]]:
    owned: dict[int, set[int]] = {}
    for item in projection.intervals:
        if item.note_id:
            owned.setdefault(item.source.page, set()).add(item.source.start)
    retained = [tuple(l for l in p.lines if l.text.strip() and l.native_start not in owned.get(p.page, ()))
                for p in projection.original]
    candidates = [_folio(p, rows) for p, rows in zip(projection.original, retained, strict=True)]
    dense = tuple(candidates)
    for i, (page, rows) in enumerate(zip(projection.original, retained, strict=True)):
        if len(rows) >= 4 or (candidate := _folio(page, rows, sparse=True)) is None:
            continue
        peers = []
        for j in range(max(0,i-2), min(len(dense),i+3)):
            peer = dense[j]
            if (peer is not None and _compatible(candidate,peer) and int(peer.text)-int(candidate.text)==j-i
                    and abs(peer.bbox[1]/projection.original[j].height-candidate.bbox[1]/page.height) <= .025):
                peers.append(j)
        if any(j < i for j in peers) and any(j > i for j in peers):
            candidates[i] = candidate
    profiles = [_profile(p, rows) for p, rows in zip(projection.original, retained, strict=True)]
    dividers = set()
    for i, (page, rows) in enumerate(zip(projection.original, retained, strict=True)):
        neighbor_sizes = [em for em, _, _, _ in profiles[max(0,i-2):i+3] if em]
        if _section_divider(page, tuple(l for l in rows if l is not candidates[i]),
                            median(neighbor_sizes) if neighbor_sizes else 0):
            dividers.add(i)
    pages = []
    for i, (page, rows, context) in enumerate(zip(projection.original, retained, contexts, strict=True)):
        candidate = candidates[i]
        folio = candidate if candidate is not None and (dense[i] is None or _confirmed_folio(
            candidate, candidates[i-1] if i else None, candidates[i+1] if i+1 < len(candidates) else None)) else None
        em, left, right, prose = profiles[i]
        roles = _autonomous(rows, folio, em if prose else 0, right-left)
        body = tuple(l for l in rows if l is not folio)
        heading = body if i in dividers else _opening_heading(page, body, em) if i-1 in dividers else ()
        if heading:
            roles.update((row.native_start,f"autonomous_heading_boundary:{heading[0].native_start}") for row in heading)
        if i+1 in dividers and (credit := _closing_credit(body)) is not None:
            roles[credit.native_start] = "autonomous_credit_boundary"
        move = _move_heading(rows, roles, em)
        if move is not None and not _whole_line_move(page, move):
            move = None
        late = any(role.startswith("autonomous_caption_boundary") and any(
            other.bbox[3] > row.bbox[1] and other.native_start < row.native_start
            and other is not folio for other in rows)
            for row in rows if (role := roles.get(row.native_start)))
        parallel = not prose and _parallel_tracks(page, rows)
        reasons = (("floating_element_without_unique_insertion_point",) if late else ()) + (
            ("parallel_text_tracks_without_supported_order",) if parallel else ())
        decisions = (BoundaryDecision(page.page, 0, len(page.native_text), "native_order_retained", (),
                                     reasons, True),) if reasons else ()
        pages.append(_Page(page, rows, em, left, right, prose, folio, roles, context.paragraph_breaks,
                           move, decisions))
    moves = {p.page.page:p.move for p in pages}
    edge_choices = {}
    joins: dict[int, frozenset[int]] = {}
    decisions = [d for p in pages for d in p.decisions]
    for left, right in zip(pages, pages[1:]):
        yes, move, reason = _crossing(left, right)
        if yes is not None:
            edge_choices[left.page.page] = (yes, (reason,))
        if yes:
            joins[left.page.page] = frozenset({_end(left.rows[-1])})
        if move:
            moves[right.page.page] = move

    output = []
    for page in pages:
        move = moves[page.page.page]
        ordered = _ordered(page.rows, move)
        breaks, local = _edges(page, ordered)
        owned_starts = sorted(owned.get(page.page.page, ()))
        uninterrupted = set(joins.get(page.page.page, ()))
        for left, right in zip(page.rows, page.rows[1:]):
            index = bisect_right(owned_starts, _end(left))
            if (page.prose and index < len(owned_starts) and owned_starts[index] < right.native_start
                    and not (page.autonomous.get(left.native_start) or page.autonomous.get(right.native_start))
                    and _compatible(left, right) and not _closed(left) and right.text.strip()[:1].islower()
                    and abs(left.bbox[0] - right.bbox[0]) <= .45 * page.em
                    and left.bbox[2] >= page.right - 1.2 * page.em
                    and .8 * page.em <= right.bbox[1] - left.bbox[1] <= 1.8 * page.em):
                uninterrupted.add(_end(left))
        evidence = LayoutEvidence(page.page.page, page.em, page.left, page.right, page.prose,
                                  tuple(sorted(page.autonomous.items())))
        output.append(EditorialPage(breaks, frozenset(uninterrupted), move, evidence))
        decisions.extend(local)
        if move:
            decisions.append(BoundaryDecision(page.page.page, move.start, move.end,
                "editorial_order_move", (), ("isolated_heading_or_folio",)))
    return tuple(output), edge_choices, tuple(decisions)
