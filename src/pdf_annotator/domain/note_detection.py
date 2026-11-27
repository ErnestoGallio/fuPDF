"""Conservative note hypotheses over native order. Never rewrites body text."""

from collections import Counter
from dataclasses import replace
import re
import unicodedata

from .note_evidence import (
    NativeLine, NoteCandidate, NoteDiagnostics, PageEvidence, ReferenceCandidate,
    SectionCandidate, placement,
)
from .note_content import internal_start, paragraph_boundary, reconstruct_content
from .note_links import allows_link, eligible_note, refine_editorial_evidence


_LABEL = r"(?:\d{1,3}|[A-Za-z]|[ivxlcdmIVXLCDM]{1,6}|[*†‡§¶]{1,3})"
_START = re.compile(rf"^\s*(?:\[(?P<bracket>{_LABEL})\]|\((?P<parenthesis>{_LABEL})\)|(?P<plain>{_LABEL})(?P<delimiter>[.)]?))\s+")
_MARK = re.compile(rf"\[(?:\d{{1,3}}|[A-Za-z]|[*†‡])\]|\((?:\d{{1,3}}|[A-Za-z]|[*†‡])\)|[⁰¹²³⁴⁵⁶⁷⁸⁹]+|(?<!\w){_LABEL}(?!\w)")
_HEADING = re.compile(r"^(?:note(?:s)?(?:\s+(?:al|del|di|to|on)\b.*)?|endnotes|footnotes)\s*[:.]?$", re.I)
_CHAPTER = re.compile(r"^(?:capitolo|chapter|parte|part)\s+(?:\d+|[IVXLCDM]+)\b", re.I)
_OTHER_SECTION = re.compile(r"^(?:bibliografia|bibliography|references|riferimenti|indice|index)\b", re.I)
_CAPTION = re.compile(r"^\s*(?:fig(?:ura|ure)?\.?|tab(?:ella|le)?\.?|tavola|equazione)\b", re.I)


def _key(line: NativeLine) -> tuple[int, int, int]:
    return line.page, line.block, line.line


def _label(text: str) -> str:
    return unicodedata.normalize("NFKC", text.strip("[](). ")).casefold()


def _start(line: NativeLine) -> re.Match | None:
    match = _START.match(line.text)
    if (not line.horizontal or not match or
            sum(c.isalpha() for c in line.text[match.end():]) < 4):
        return None
    # Bare alphabetic words such as Italian "il", "di", "e" are not
    # labels. Letters/Roman labels require punctuation or a separate elevated
    # label span; this intentionally leaves some unmarked labels unresolved.
    if match.group("plain") and match.group("plain").isalpha() and not match.group("delimiter"):
        start, end = match.span("plain")
        label_spans = [s for s in line.spans if s.start == start and s.end == end]
        if not any(s.flags & 1 or s.size < .85 * line.size for s in label_spans):
            return None
    return match


def _label_range(match: re.Match) -> tuple[int, int]:
    return match.span(next(name for name in ("bracket", "parenthesis", "plain") if match.group(name)))


def _overlap(a: tuple, b: tuple) -> bool:
    return max(a[0], b[0]) < min(a[2], b[2])


def _body_size(lines: tuple[NativeLine, ...]) -> float:
    weights: Counter = Counter()
    for line in lines:
        if line.horizontal and not _start(line) and len(line.text.split()) >= 4:
            for span in line.spans:
                weights[round(span.size * 2) / 2] += span.end - span.start
    return weights.most_common(1)[0][0] if weights else 0


def _references(line: NativeLine, scope: str | None) -> list[ReferenceCandidate]:
    if not line.horizontal or _start(line) or _HEADING.fullmatch(line.text.strip()):
        return []
    ranges = {(m.start(), m.end()) for m in _MARK.finditer(line.text)}
    # Small elevated spans may touch the preceding word (ordinary digit/letter
    # glyphs, rather than Unicode superscript code points).
    for span in line.spans:
        if re.fullmatch(_LABEL, line.text[span.start:span.end].strip()):
            ranges.add((span.start, span.end))
    found = []
    for start, end in sorted(ranges):  # text offsets only; never geometry sorting
        text = line.text[start:end]
        spans = [s for s in line.spans if s.start < end and s.end > start]
        neighbours = [s for s in line.spans if s.end <= start or s.start >= end]
        elevated = any(s.flags & 1 for s in spans) or any(
            s.size <= .85 * n.size and n.baseline - s.baseline >= .15 * n.size
            for s in spans for n in neighbours)
        unicode_super = any(c in "⁰¹²³⁴⁵⁶⁷⁸⁹" for c in text)
        bracket = text.startswith(("[", "("))
        if not (elevated or unicode_super or bracket):
            continue
        # Overlapping regex and span hypotheses represent one visible marker.
        if any(start < r.visible_label.line_range[1] and end > r.visible_label.line_range[0]
               for r in found):
            continue
        evidence = ["label_character"]
        if elevated:
            evidence.append("small_elevated_span")
        if unicode_super:
            evidence.append("unicode_superscript")
        if bracket:
            evidence.append("bracketed_marker")
        before, after = line.text[:start], line.text[end:]
        words = re.findall(r"[^\W\d_]{2,}", before + " " + after)
        math = bool(re.search(r"[=+^×÷<>]|\b(?:sin|cos|log)\b", line.text)) or (
            bool(before) and before[-1:].isalnum() and not re.search(r"[^\W\d_]{2,}$", before))
        if math:
            evidence.append("possible_math_exponent")
        if len(words) >= 3:
            evidence.append("prose_context")
        location = placement(line, start, end)
        previous = line.quads[start - 1] if 0 < start <= len(line.quads) else None
        first = line.quads[start] if start < len(line.quads) else None
        point = previous[3] if previous else first[2] if first else None
        found.append(ReferenceCandidate(
            f"ref:p{line.page}:b{line.block}:l{line.line}:c{start}", line.page, text,
            _label(text), location, None if line.native_start is None else line.native_start + start,
            point, line.text, tuple(evidence),
            "ambiguous" if math or len(words) < 3 or bracket else "recognizable", scope=scope))
    return found


def _continuation(previous: NativeLine, current: NativeLine, first: NativeLine,
                  *, internal: bool = False) -> bool:
    if (not current.horizontal or not current.text.strip() or (_start(current) and not internal)
            or _HEADING.fullmatch(current.text.strip()) or _CHAPTER.match(current.text.strip())
            or _OTHER_SECTION.match(current.text.strip()) or _CAPTION.match(current.text)):
        return False
    step = current.bbox[1] - previous.bbox[1]
    return (current.page == first.page and .5 * first.size <= step <= 3.2 * first.size
            and abs(current.size - first.size) <= .15 * first.size
            and abs(current.bbox[0] - first.bbox[0]) <= 2.5 * first.size
            and _overlap(current.bbox, first.bbox))


def detect_notes(pages: tuple[PageEvidence, ...]) -> NoteDiagnostics:
    """Combine independent evidence; certainty is categorical, never a score.

    All iteration and grouping follow native order. Geometry only supports or
    rejects adjacency/lane hypotheses. No native offsets are reverse-inferred
    from M24. A link needs one supported target; ties remain explicit.
    """
    lines = tuple(line for page in pages for line in page.lines)
    native_order = {_key(line): index for index, line in enumerate(lines)}
    chapter = None
    scopes = {}
    references = []
    for line in lines:
        if _CHAPTER.match(line.text.strip()):
            chapter = f"chapter:p{line.page}:b{line.block}:l{line.line}"
        scopes[_key(line)] = chapter
        references.extend(_references(line, chapter))

    # A title alone remains an ambiguous section hypothesis. Numbered runs,
    # actual markers and bibliographic conflicts are recorded separately.
    end_members = {}
    section_data = []
    for index, heading in enumerate(lines):
        if not _HEADING.fullmatch(heading.text.strip()):
            continue
        section_id = f"endnotes:p{heading.page}:b{heading.block}:l{heading.line}"
        entries = []
        for following in lines[index + 1:]:
            if (_CHAPTER.match(following.text.strip()) or _OTHER_SECTION.match(following.text.strip())
                    or _HEADING.fullmatch(following.text.strip())):
                break
            # A different prominent heading closes the tentative section.
            if following.size >= heading.size and len(following.text.split()) <= 8 and not _start(following):
                break
            if _start(following):
                entries.append(following)
        labels = [_label(line.text[slice(*_label_range(_start(line)))]) for line in entries]
        numeric = [int(label) for label in labels if label.isdecimal()]
        sequence = len(numeric) == len(labels) and len(numeric) >= 2 and all(
            b == a + 1 for a, b in zip(numeric, numeric[1:]))
        for entry in entries:
            end_members[_key(entry)] = (section_id, sequence, index)
        section_data.append((section_id, heading, entries, sequence))

    notes = []
    consumed = set()
    all_text_counts: Counter = Counter()
    for page in pages:
        all_text_counts.update(set(line.text for line in page.lines))
    for page in pages:
        page_size = _body_size(page.lines) or _body_size(lines)
        numbered = [line for line in page.lines if _start(line)]
        for index, line in enumerate(page.lines):
            match = _start(line)
            if not match or _key(line) in consumed:
                continue
            label_start, label_end = _label_range(match)
            label = _label(line.text[label_start:label_end])
            evidence = ["leading_label_and_prose"]
            # Local body evidence is lane-specific, even when native column
            # order is reversed. A fixed bottom-of-page band is never used.
            body = tuple(other for other in page.lines
                         if other.bbox[3] < line.bbox[1] and _overlap(other.bbox, line.bbox)
                         and len(other.text.split()) >= 4 and not _start(other))
            size = _body_size(body) or page_size
            smaller = size > 0 and line.size <= .85 * size
            below = bool(body) and any(other.size >= line.size / .85 for other in body)
            separator = any(_overlap(box, line.bbox) and
                            0 <= line.bbox[1] - box[3] <= 4 * max(line.size, 1)
                            for box in page.separators)
            ref_matches = [r for r in references if r.page == line.page and r.label == label
                           and "possible_math_exponent" not in r.evidence
                           and r.visible_label.bbox[3] < line.bbox[1]
                           and _overlap(r.visible_label.bbox, line.bbox)]
            if smaller:
                evidence.append("smaller_than_body")
            if below:
                evidence.append("below_body_in_overlapping_lane")
            if separator:
                evidence.append("near_horizontal_separator")
            if ref_matches:
                evidence.append("matching_body_marker")
            end_info = end_members.get(_key(line))
            if end_info:
                evidence.append("within_notes_heading_section")
                if end_info[1]:
                    evidence.append("progressive_numbered_entries")
                same_scope_refs = [r for r in references if r.label == label
                                   and r.scope == scopes[_key(line)]
                                   and native_order[(r.page, r.visible_label.block, r.visible_label.line)] < end_info[2]
                                   and "possible_math_exponent" not in r.evidence]
                if same_scope_refs:
                    evidence.append("matching_section_marker")
                strong = end_info[1] or bool(same_scope_refs)
            else:
                # Prefix + font difference alone is diagnostic but ambiguous.
                if not (smaller or separator or (below and ref_matches)):
                    continue
                strong = (smaller and below) or (separator and (below or bool(ref_matches)))
            conflicts = []
            if all_text_counts[line.text] > 1 and not end_info:
                conflicts.append("repeated_text_possible_footer")
            if re.search(r"\b(?:doi|isbn)\b|https?://|\b(?:18|19|20)\d{2}\b.*[:;,]", line.text, re.I):
                conflicts.append("possible_bibliographic_entry")
            if re.search(r"[=×÷<>]", line.text):
                conflicts.append("possible_formula")
            if any(s.flags & 8 for s in line.spans):
                conflicts.append("possible_monospaced_listing")
            if re.search(r"(?:…{3,}|\.{6,}|_{4,})", line.text):
                conflicts.append("possible_exercise_placeholder")
            if (not end_info and not ref_matches and not separator and
                    sum(abs(other.size - line.size) <= .1 * max(line.size, 1)
                        and _overlap(other.bbox, line.bbox) for other in numbered) >= 3):
                conflicts.append("possible_numbered_list")
            evidence.extend(conflicts)
            content = [line]
            paragraphs = [0]
            for following in page.lines[index + 1:]:
                following_match = _start(following)
                role = None
                if following_match:
                    a, b = _label_range(following_match)
                    marker = _label(following.text[a:b])
                    has_marker = any(r.page == line.page and r.label == marker
                                     and r.visible_label.bbox[3] < following.bbox[1]
                                     and "possible_math_exponent" not in r.evidence for r in references)
                    role = internal_start(line, content[-1], following, content, b, label_end, has_marker)
                if not _continuation(content[-1], following, line, internal=role is not None):
                    break
                if paragraph_boundary(content[-1], following, line, role == "internal_numbered_item"):
                    paragraphs.append(len(content))
                if role and role not in evidence:
                    evidence.append(role)
                content.append(following)
                consumed.add(_key(following))
            if len(content) > 1:
                evidence.append("native_adjacent_continuation_lines")
            if len(paragraphs) > 1:
                evidence.append("paragraph_gap_hypothesis")
            if line.native_start is None:
                evidence.append("native_text_mapping_unresolved")
            if any(part.geometry_acquired and not placement(part).geometry_exact for part in content):
                evidence.append("partial_character_geometry")
            notes.append(NoteCandidate(
                f"note:p{line.page}:b{line.block}:l{line.line}", "endnote" if end_info else "footnote",
                line.page, "\n".join(part.text for part in content), label,
                placement(line, label_start, label_end), tuple(placement(part) for part in content),
                tuple(paragraphs), tuple(evidence), "recognizable" if strong and not conflicts else "ambiguous",
                scopes[_key(line)], end_info[0] if end_info else None))

    notes, continuations = reconstruct_content(notes, pages)
    # Markers inside any note are labels/content, never body references.
    note_lines = {(part.page, part.block, part.line) for note in notes for part in note.content}
    references = [r for r in references if (r.page, r.visible_label.block, r.visible_label.line) not in note_lines]
    notes, references = refine_editorial_evidence(notes, references, pages)
    linked = []
    for ref in references:
        candidates = []
        if allows_link(ref):
            for note in notes:
                if eligible_note(ref, note, native_order):
                    candidates.append(note)
        status = "unresolved"
        if candidates:
            status = "recognizable" if (len(candidates) == 1 and ref.status == "recognizable"
                                       and candidates[0].status == "recognizable"
                                       and ref.visible_label.native_range is not None
                                       and candidates[0].label_placement.native_range is not None) else "ambiguous"
        linked.append(replace(ref, note_candidates=tuple(n.id for n in candidates), link_status=status))
    notes = [replace(note, reference_candidates=tuple(r.id for r in linked if note.id in r.note_candidates))
             for note in notes]
    sections = []
    for section_id, heading, entries, sequence in section_data:
        members = tuple(n for n in notes if n.section == section_id)
        evidence = ["notes_section_title"]
        if sequence:
            evidence.append("progressive_numbered_entries")
        if any(n.reference_candidates for n in members):
            evidence.append("matching_reference_candidates")
        sections.append(SectionCandidate(section_id, "endnote_section", heading.page, heading.text,
                                         placement(heading), tuple(evidence),
                                         "recognizable" if members and all(n.status == "recognizable" for n in members)
                                         else "ambiguous", tuple(n.id for n in members)))
    return NoteDiagnostics(tuple(notes), tuple(linked), tuple(sections), continuations)
