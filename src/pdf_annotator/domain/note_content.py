"""Contextual boundaries and conservative physical continuation of note content."""

from collections.abc import Iterator
from dataclasses import replace
import re

from .note_evidence import (
    ContinuationHypothesis, NativeLine, NoteCandidate, NoteSegment, PageEvidence, placement,
)

EDITORIAL_TAIL_UNRESOLVED = "possible_editorial_tail_unresolved"


def _bibliographic_context(text: str) -> bool:
    return bool(re.search(r"\b(?:18|19|20)\d{2}\b|\b(?:pp?|ed|eds|vol|cit)\.\s|\b(?:cura|press|editore)\b|\b[A-Z]\.\s+[A-Z]", text))


def key(line: NativeLine) -> tuple[int, int, int]:
    return line.page, line.block, line.line


def raised_label(line: NativeLine, end: int) -> bool:
    return any(s.start < end and (s.flags & 1 or s.size <= .8 * line.size)
               for s in line.spans)


def internal_start(first: NativeLine, previous: NativeLine, current: NativeLine,
                   content: list[NativeLine], label_end: int, first_end: int,
                   has_body_marker: bool) -> str | None:
    """Return a supported internal label role; authentic marked notes win."""
    if has_body_marker or raised_label(current, label_end):
        return None
    prefix = current.text[:label_end].strip()
    text = "\n".join(line.text for line in content)
    open_quote = text.count("«") > text.count("»") or text.count('"') % 2 == 1
    profile_differs = raised_label(first, first_end) or bool(re.match(r"^\s*\d+\s", first.text))
    if (re.match(r"^\s*\d+\s", current.text) and raised_label(first, first_end)
            and re.search(r"(?:\bn\.|\bno\.|\bnn\.|\bart\.|\barticolo)\s*$", previous.text, re.I)):
        return "numeric_citation_continuation"
    if (re.match(r"^\s*\d+[.)]\s", current.text) and profile_differs
            and (open_quote or previous.text.rstrip().endswith(":")
                 or any(re.match(r"^\s*\d+[.)]\s", line.text) for line in content[1:]))):
        return "internal_numbered_item"
    if (re.match(r"^\s*[A-Z]\.\s+[A-ZÀ-ÖØ-Þ][^\W\d_]+", current.text)
            and re.match(r"^\s*\d+", first.text)
            and raised_label(first, first_end)
            and previous.text.rstrip().endswith((",", ";"))):
        return "author_initial_continuation"
    # A citation can wrap after an introducing word, not just punctuation.
    # Require a distinct editorial root, compatible adjacent typography and
    # independent bibliographic context; proximity alone never assigns a row.
    adjacent = (current.page == previous.page and _compatible(first, current)
                and .5 * first.size <= current.bbox[1]-previous.bbox[1] <= 1.8 * first.size)
    if raised_label(first, first_end) and adjacent:
        if (re.match(r"^\s*[A-Z]\.\s+[A-ZÀ-ÖØ-Þ][^\W\d_]+", current.text)
                and re.search(r"\b(?:in|cfr|vedi|see)\.?\s*$", previous.text, re.I)
                and _bibliographic_context(text+"\n"+current.text)):
            return "author_initial_bibliographic_continuation"
        if (re.fullmatch(r"\s*(?:pp?|pagg?|pages?)\.\s*(?:\d+|[IVXLCDM]+)(?:\s*[-–,]\s*(?:\d+|[IVXLCDM]+))*[.,;]?\s*",current.text,re.I)
                and _bibliographic_context(text)
                and (previous.block == current.block or previous.text.rstrip().endswith((",",";")))):
            return "bibliographic_page_continuation"
    return None


def paragraph_boundary(previous: NativeLine, current: NativeLine,
                       first: NativeLine, internal_item: bool = False) -> bool:
    if internal_item or re.match(r"^\s*[-•]\s+", current.text):
        return True
    step = current.bbox[1] - previous.bbox[1]
    if step > 1.8 * first.size:
        return True
    # A short, closed preceding line followed by aligned prose is evidence
    # even when paragraph leading is unchanged. No page-break-only boundary.
    deficit = current.bbox[2] - previous.bbox[2]
    return (previous.text.rstrip().endswith((".", "!", "?", "»."))
            and deficit > 2 * first.size
            and abs(current.bbox[0] - first.bbox[0]) <= 2.5 * first.size)


def _lane(a: NativeLine, b: NativeLine) -> bool:
    return (max(a.bbox[0], b.bbox[0]) < min(a.bbox[2], b.bbox[2])
            and abs(a.bbox[0] - b.bbox[0]) <= 2.5 * max(a.size, b.size))


def _compatible(a: NativeLine, b: NativeLine) -> bool:
    fonts_a = {s.font for s in a.spans if s.size >= .9 * a.size}
    fonts_b = {s.font for s in b.spans if s.size >= .9 * b.size}
    return (b.horizontal and _lane(a, b) and abs(a.size - b.size) <= .12 * max(a.size, 1)
            and bool(fonts_a & fonts_b))


def editorial_start_supported(note: NoteCandidate, source: dict) -> bool:
    """A raw candidate is not itself evidence of an editorial boundary."""
    first = source[(note.content[0].page,note.content[0].block,note.content[0].line)]
    veto = {"possible_formula","possible_monospaced_listing","possible_exercise_placeholder",
            "repeated_text_possible_footer"}.intersection(note.evidence)
    if veto:
        return False
    if note.proposed_type == "endnote":
        return "progressive_numbered_entries" in note.evidence or "matching_section_marker" in note.evidence
    return (raised_label(first,note.label_placement.line_range[1])
            or "matching_body_marker" in note.evidence
            or note.label.isdecimal() and {"near_horizontal_separator","smaller_than_body"}.issubset(note.evidence))


def possible_editorial_tails(first: NativeLine, last: NativeLine, following: tuple[NativeLine, ...],
                             starts: set[tuple[int, int, int]]) -> Iterator[NativeLine]:
    """Yield plausible residual tail rows up to a separately supported start."""
    for line in following:
        if not line.text.strip() or not _lane(first, line) or line.bbox[1] <= last.bbox[1]:
            continue
        if key(line) in starts:
            break
        if (_compatible(first, line) and not re.fullmatch(r"\s*\d+\s*", line.text)
                and (len(line.text.split()) >= 3
                     or .5 * last.size <= line.bbox[1] - last.bbox[1] <= 3.2 * last.size)):
            yield line


def supported_wrapped_note_line(first: NativeLine, previous: NativeLine, line: NativeLine) -> bool:
    """Recognize a same-block physical wrap inside an independently anchored note."""
    return (key(line) == (previous.page, previous.block, previous.line + 1)
            and _compatible(first, line)
            and .5 * first.size <= line.bbox[1] - previous.bbox[1] <= 1.8 * first.size
            and not paragraph_boundary(previous, line, first))


def reconstruct_content(notes: list[NoteCandidate], pages: tuple[PageEvidence, ...]
                        ) -> tuple[list[NoteCandidate], tuple[ContinuationHypothesis, ...]]:
    """Attach only uniquely supported foot-area prefixes on the next page.

    Ownership is exclusive. Ambiguous prefixes are hypotheses, never content.
    A body-sized opening at the top of a page cannot satisfy the foot-area
    test. Neither a page boundary nor label succession is continuity evidence.
    """
    source = {key(line): line for page in pages for line in page.lines}
    by_page = {page.page: page for page in pages}
    owned = {key(source[(p.page, p.block, p.line)]) for n in notes for p in n.content}
    current = [replace(note, logical_id=f"note:{index:06d}") for index, note in enumerate(notes, 1)]
    continuation_evidence = {}
    hypotheses = []
    uncertain = set()
    # Process physical pages once; notes extended here may continue again.
    for page in pages[1:]:
        previous_page = by_page.get(page.page - 1)
        if previous_page is None:
            continue
        if any(re.match(r"^\s*(?:capitolo|chapter|parte|part)\s+(?:\d+|[IVXLCDM]+)\b", l.text, re.I)
               for l in page.lines):
            continue
        preceding = [(i, n) for i, n in enumerate(current)
                     if n.proposed_type == "footnote" and n.content[-1].page == previous_page.page]
        offers: dict[tuple, list[tuple[int, list[NativeLine], tuple[str, ...]]]] = {}
        for i, note in preceding:
            last = source[(note.content[-1].page, note.content[-1].block, note.content[-1].line)]
            first = source[(note.content[0].page, note.content[0].block, note.content[0].line)]
            editorial_start = (raised_label(first, note.label_placement.line_range[1])
                               or "matching_body_marker" in note.evidence
                               or "near_horizontal_separator" in note.evidence)
            if not editorial_start:
                continue
            if last.text.rstrip().endswith((".", "!", "?", "»", '"')):
                continue
            # Only the last note/prose in its lane can run off the page.
            if any(l.text.strip() and len(l.text.split()) >= 3 and _lane(first, l)
                   and l.bbox[1] > last.bbox[1] for l in previous_page.lines):
                continue
            for j, line in enumerate(page.lines):
                if (key(line) in owned or not line.text.strip() or not _compatible(first, line)
                        or len(line.text.split()) < 3):
                    continue
                if re.match(r"^\s*(?:\d+|[A-Za-z])[.)]\s+", line.text):
                    # A new list/label at the start of an unowned region is
                    # not sufficient evidence of a continued note.
                    continue
                larger_above = [l for l in page.lines if l.bbox[3] < line.bbox[1]
                                and l.size >= line.size / .85 and len(l.text.split()) >= 4
                                and max(l.bbox[0],line.bbox[0]) < min(l.bbox[2],line.bbox[2])]
                isolated = bool(larger_above) and line.bbox[1] - max(l.bbox[3] for l in larger_above) >= line.size
                separator = any(max(b[0],line.bbox[0]) < min(b[2],line.bbox[2])
                                and 0 <= line.bbox[1] - b[3] <= 4 * line.size for b in page.separators)
                if not (isolated or separator):
                    continue
                # It must be the first small-text prose in this foot lane;
                # never jump over another owned or unowned note-sized row.
                if any(l.text.strip() and len(l.text.split()) >= 3 and _compatible(first, l)
                       and l.bbox[1] < line.bbox[1] and
                       (not larger_above or l.bbox[1] > max(a.bbox[3] for a in larger_above))
                       for l in page.lines):
                    continue
                group = [line]
                for following in page.lines[j + 1:]:
                    step = following.bbox[1] - group[-1].bbox[1]
                    if (key(following) in owned or not following.text.strip()
                            or not _compatible(first, following)
                            or not .5 * first.size <= step <= 3.2 * first.size):
                        break
                    group.append(following)
                evidence = ("unfinished_previous_tail", "same_font_size_and_lane",
                            "isolated_small_text_after_body" if isolated else "near_separator")
                offers.setdefault(key(line), []).append((i, group, evidence))
                break
        for offers_for_prefix in offers.values():
            i, group, evidence = offers_for_prefix[0]
            exact = all(l.native_start is not None for l in group)
            if len(offers_for_prefix) != 1 or not exact:
                candidates = tuple(current[index].logical_id for index, _, _ in offers_for_prefix)
                uncertain.update(index for index, _, _ in offers_for_prefix)
                hypotheses.append(ContinuationHypothesis(page.page, tuple(placement(l) for l in group),
                                                         candidates, evidence + ("ownership_not_confirmed",)))
                continue
            if any(key(l) in owned for l in group):
                uncertain.add(i)
                continue
            note = current[i]
            continuation_evidence[(note.id, page.page)] = evidence
            current[i] = replace(note, content=note.content + tuple(placement(l) for l in group),
                                 original_text=note.original_text + "\n" + "\n".join(l.text for l in group))
            owned.update(key(l) for l in group)

    supported = {note.id for note in current if editorial_start_supported(note, source)}
    starts: dict[int, set[tuple[int, int, int]]] = {}
    for note in current:
        if note.id in supported:
            loc = note.content[0]
            starts.setdefault(note.page, set()).add((loc.page, loc.block, loc.line))
    result = []
    for i, note in enumerate(current):
        content = [source[(p.page, p.block, p.line)] for p in note.content]
        paragraphs, items = [0], []
        for index, (previous, line) in enumerate(zip(content, content[1:]), 1):
            internal = bool(re.match(r"^\s*(?:\d+[.)]|[-•])\s+", line.text))
            if internal:
                items.append(index)
            if previous.page == line.page and paragraph_boundary(previous, line, content[0], internal):
                paragraphs.append(index)
        segments = []
        for part in note.content:
            if not segments or segments[-1].page != part.page:
                segments.append(NoteSegment(part.page, (part,), "initial" if not segments else "continuation",
                                            continuation_evidence.get((note.id, part.page), ("confirmed_note_start",))))
            else:
                segments[-1] = replace(segments[-1], lines=segments[-1].lines + (part,))
        last = content[-1]
        last_page = by_page[last.page]
        following = [l for l in last_page.lines if l.text.strip() and l.bbox[1] > last.bbox[1]
                     and _lane(content[0], l)]
        next_note = any(n.id != note.id and n.page == last.page
                        and n.content[0].bbox[1] > last.bbox[1]
                        and _lane(content[0], source[(n.page,n.content[0].block,n.content[0].line)])
                        and n.id in supported for n in current)
        terminal = last.text.rstrip().endswith((".", "!", "?", "»", '"'))
        footer = any(re.fullmatch(r"\s*\d+\s*", l.text) and l.bbox[1] > last.bbox[1]
                     for l in last_page.lines)
        short_tail = max((l.bbox[2] for l in last_page.lines if len(l.text.split()) >= 4),
                         default=last.bbox[2]) - last.bbox[2] > 2 * max(last.size,1)
        unowned_tail = any(key(l) not in owned and len(l.text.split()) >= 3
                           and _compatible(content[0], l) for l in following)
        # Look in native order up to the next independently supported note.
        # Short rows and rows claimed by a weak competing candidate can still
        # be an unresolved editorial tail; neither may certify completeness.
        last_index = next(j for j,l in enumerate(last_page.lines) if key(l) == key(last))
        possible_tail = next(possible_editorial_tails(content[0], last, last_page.lines[last_index + 1:],
                                                     starts.get(last.page, set())), None) is not None
        integrity, evidence = "undetermined", ["no_absolute_completeness_claim"]
        if i in uncertain:
            integrity, evidence = "potentially_partial", ["continuation_ownership_unresolved"]
        elif unowned_tail:
            integrity, evidence = "potentially_partial", ["unassigned_compatible_text_after_tail"]
        elif possible_tail:
            integrity, evidence = "potentially_partial", [EDITORIAL_TAIL_UNRESOLVED]
        elif any(l.native_start is None for l in content):
            evidence.append("native_mapping_unresolved")
        elif next_note:
            integrity, evidence = "bounded", ["next_editorial_note_boundary", "native_ranges_recorded"]
        elif terminal and short_tail and footer:
            integrity, evidence = "bounded", ["closed_short_tail", "following_page_footer", "native_ranges_recorded"]
        elif not terminal:
            integrity, evidence = "potentially_partial", ["unfinished_tail_without_confirmed_boundary"]
        if possible_tail and EDITORIAL_TAIL_UNRESOLVED not in evidence:
            evidence.append(EDITORIAL_TAIL_UNRESOLVED)
        result.append(replace(note, segments=tuple(segments), paragraph_starts=tuple(paragraphs),
                              internal_list_items=tuple(items), content_integrity=integrity,
                              integrity_evidence=tuple(evidence)))
    return result, tuple(hypotheses)
