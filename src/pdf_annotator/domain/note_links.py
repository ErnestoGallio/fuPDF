"""Convergent editorial evidence, after content ownership is fixed. No PDF I/O."""

from dataclasses import replace
import re

from .note_content import raised_label
from .note_evidence import NativeLine, NoteCandidate, PageEvidence, ReferenceCandidate


_MATH = re.compile(r"[=+^×÷<>]|\b(?:sin|cos|log|sqrt|formula|equazione|potenz[ae]|quadrato|esponente|elevamento|calcolo|power|squared|exponent)\b", re.I)
_LEGAL = re.compile(r"\b(?:legge|decreto|direttiva|regolamento|articolo|law|statute|act|regulation)\b", re.I)
_YEAR = r"(?:1[5-9]\d{2}|20\d{2})"
_DATED = re.compile(rf"\b(?:nel|del|dal|anno|anni|in|since|year|dated|gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)\s+{_YEAR}$", re.I)
_LAW_NUMBER = re.compile(rf"\b\d{{1,4}}/{_YEAR}$")
_BIBLIOGRAPHY = re.compile(r"^\s*(?:bibliografia(?:\s+(?:essenziale|generale|selezionata))?|bibliography|references|riferimenti bibliografici|opere citate|works cited)\s*[:.]?\s*$", re.I)
_CHAPTER = re.compile(r"^\s*(?:capitolo|chapter|parte|part|appendice|appendix|note|notes|endnotes)\b", re.I)
_HARD = {"repeated_text_possible_footer", "possible_formula", "possible_monospaced_listing",
         "possible_exercise_placeholder", "native_text_mapping_unresolved"}


def key(line: NativeLine) -> tuple[int, int, int]:
    return line.page, line.block, line.line


def footnote_supported(note: NoteCandidate, source: dict[tuple, NativeLine]) -> bool:
    first = source[(note.page, note.content[0].block, note.content[0].line)]
    return (note.proposed_type == "footnote" and
            "smaller_than_body" in note.evidence and
            "below_body_in_overlapping_lane" in note.evidence and
            raised_label(first, note.label_placement.line_range[1]) and
            note.label_placement.native_range is not None and not _HARD.intersection(note.evidence))


def eligible_note(ref: ReferenceCandidate, note: NoteCandidate, order: dict[tuple, int]) -> bool:
    if ref.label != note.label or "candidate_within_bibliography_section" in note.evidence:
        return False
    if note.proposed_type == "endnote":
        return (ref.scope == note.scope and order[(ref.page, ref.visible_label.block, ref.visible_label.line)]
                < order[(note.page, note.content[0].block, note.content[0].line)])
    # Native chapter headings may follow their body text in the content stream.
    # Footnotes use physical-page/lane evidence; an inferred scope is not a veto.
    return (ref.page == note.page and
            ref.visible_label.bbox[3] < note.content[0].bbox[1] and
            max(ref.visible_label.bbox[0], note.content[0].bbox[0]) <
            min(ref.visible_label.bbox[2], note.content[0].bbox[2]))


def allows_link(ref: ReferenceCandidate) -> bool:
    return ("mathematical_context_veto" not in ref.evidence and
            ("possible_math_exponent" not in ref.evidence or
             "supported_numeric_citation_marker" in ref.evidence))


def _raised(ref: ReferenceCandidate, line: NativeLine) -> bool:
    start, end = ref.visible_label.line_range
    selected = [s for s in line.spans if s.start < end and s.end > start]
    other = [s for s in line.spans if s.end <= start or s.start >= end]
    return ("unicode_superscript" in ref.evidence or any(
        s.size <= .85 * n.size and n.baseline - s.baseline >= .12 * n.size
        for s in selected for n in other))


def _context(ref: ReferenceCandidate, page: PageEvidence,
             owned: set[tuple]) -> tuple[str, tuple[str, ...]]:
    index = next(i for i,l in enumerate(page.lines) if key(l) ==
                 (ref.page, ref.visible_label.block, ref.visible_label.line))
    line = page.lines[index]
    preceding, evidence = [], []
    current = line
    for previous in reversed(page.lines[max(0,index-2):index]):
        step = current.bbox[1] - previous.bbox[1]
        if (key(previous) in owned or not previous.horizontal or not previous.text.strip()
                or abs(previous.size - line.size) > .1 * max(line.size,1)
                or not .5 * line.size <= step <= 2.2 * line.size
                or abs(previous.bbox[0] - line.bbox[0]) > line.size
                or previous.text.rstrip().endswith((".", "!", "?", ":"))):
            break
        preceding.append(previous.text)
        evidence.append(f"adjacent_native_prose:p{previous.page}:b{previous.block}:l{previous.line}")
        current = previous
    return " ".join(list(reversed(preceding)) + [line.text]), tuple(evidence)


def refine_editorial_evidence(notes: list[NoteCandidate], references: list[ReferenceCandidate],
                              pages: tuple[PageEvidence, ...]
                              ) -> tuple[list[NoteCandidate], list[ReferenceCandidate]]:
    """Refine certainty without changing placements, content, segments or integrity."""
    source = {key(line):line for page in pages for line in page.lines}
    order = {identity:index for index,identity in enumerate(source)}
    by_page = {p.page:p for p in pages}
    owned = {(part.page,part.block,part.line) for n in notes for part in n.content}
    bibliography = set()
    active, previous_page = False, None
    for page in pages:
        if previous_page is not None and page.page != previous_page + 1:
            active = False  # an unobserved interval cannot establish scope
        for line in page.lines:
            if _BIBLIOGRAPHY.fullmatch(line.text) and key(line) not in owned:
                active = True
            elif _CHAPTER.match(line.text.strip()) and len(line.text.split()) <= 12:
                active = False
            if active:
                bibliography.add(key(line))
        previous_page = page.page

    refined_refs = []
    for ref in references:
        line = source[(ref.page,ref.visible_label.block,ref.visible_label.line)]
        context, neighbours = _context(ref, by_page[ref.page], owned)
        start, _ = ref.visible_label.line_range
        prefix = line.text[:start].rstrip()
        words = re.findall(r"[^\W\d_]{2,}", context)
        evidence, status = list(ref.evidence), ref.status
        if any(n.proposed_type == "footnote" and eligible_note(ref,n,order)
               and ref.scope is not None and n.scope is not None and ref.scope != n.scope
               for n in notes):
            evidence.append("native_heading_scope_mismatch_same_page_footnote")
        in_bibliography = key(line) in bibliography
        strong_targets = [n for n in notes if eligible_note(ref,n,order) and
                          (n.page,n.content[0].block,n.content[0].line) not in bibliography
                          and (footnote_supported(n,source) or
                               (n.proposed_type == "endnote" and n.status == "recognizable"
                                and "progressive_numbered_entries" in n.evidence))]
        math = bool(_MATH.search(context))
        if math:
            evidence.append("mathematical_context_veto")
            status = "ambiguous"
        elif in_bibliography:
            evidence.append("marker_within_bibliography_section")
            status = "ambiguous"
        elif (ref.visible_label.native_range is not None and ref.visible_label.geometry_exact
              and _raised(ref,line) and len(words) >= 3 and strong_targets):
            legal = bool(_LAW_NUMBER.search(prefix) and _LEGAL.search(context))
            dated = bool(_DATED.search(prefix))
            if "possible_math_exponent" in ref.evidence:
                if legal or dated:
                    evidence.extend(("supported_numeric_citation_marker",
                                     "legal_identifier_context" if legal else "dated_prose_context"))
                    evidence.extend(neighbours)
                    status = "recognizable"
            elif ref.status == "ambiguous" and "bracketed_marker" not in ref.evidence and neighbours:
                evidence.extend(neighbours)
                evidence.append("raised_marker_with_adjacent_prose_and_note")
                status = "recognizable"
        elif ("possible_math_exponent" in ref.evidence and _raised(ref,line)
              and (_DATED.search(prefix) or (_LAW_NUMBER.search(prefix) and _LEGAL.search(context)))):
            evidence.append("citation_context_without_supported_note")
        refined_refs.append(replace(ref,status=status,evidence=tuple(dict.fromkeys(evidence))))

    refined_notes = []
    for note in notes:
        identity = (note.page,note.content[0].block,note.content[0].line)
        evidence, status = list(note.evidence), note.status
        if identity in bibliography:
            evidence.append("candidate_within_bibliography_section")
            status = "ambiguous"
        elif footnote_supported(note,source):
            corroborating = [r for r in refined_refs if r.status == "recognizable"
                             and allows_link(r) and eligible_note(r,note,order)]
            if corroborating:
                evidence.append("editorial_label_corroborated_by_body_marker")
                if "possible_bibliographic_entry" in evidence:
                    evidence.append("bibliographic_or_legal_citation_inside_note")
                if "possible_numbered_list" in evidence:
                    evidence.append("editorial_label_distinct_from_internal_numbering")
                status = "recognizable"
        refined_notes.append(replace(note,status=status,evidence=tuple(evidence)))
    return refined_notes, refined_refs
