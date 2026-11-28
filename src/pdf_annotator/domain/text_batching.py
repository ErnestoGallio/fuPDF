"""Offline M24.2 paragraphs over the unchanged M24.1d page/text contract.

All offsets are Python Unicode character indices, half-open [start, end).
SourceRange indexes original page text; Portion indexes reconstructed text.
LF is the only paragraph delimiter. Original whitespace is never normalized.
"""

from dataclasses import dataclass
from typing import Any
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .normalization_ledger import NormalizationLedger

from .structured_text import PageText

DEFAULT_BATCH_CHARACTERS = 12_000


@dataclass(frozen=True, slots=True)
class SourceRange:
    page: int
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Portion:
    source: SourceRange
    paragraph_start: int
    paragraph_end: int


@dataclass(frozen=True, slots=True)
class Paragraph:
    id: int
    text: str
    portions: tuple[Portion, ...]
    # Each offset marks one synthetic ASCII space, with no source character.
    separators: tuple[int, ...]

    @property
    def pages(self) -> tuple[int, ...]:
        return tuple(dict.fromkeys(part.source.page for part in self.portions))


@dataclass(frozen=True, slots=True)
class Reconstruction:
    paragraphs: tuple[Paragraph, ...]
    # Whitespace-only paragraphs are not sent; their source ranges remain auditable.
    omitted_whitespace: tuple[SourceRange, ...]


@dataclass(frozen=True, slots=True)
class TextBatch:
    id: int
    paragraphs: tuple[Paragraph, ...]

    @property
    def characters(self) -> int:
        return sum(len(paragraph.text) for paragraph in self.paragraphs)


def read_pages(payload: Any) -> tuple[PageText, ...]:
    """Reject missing/reordered physical pages instead of guessing continuations."""
    if not isinstance(payload, dict) or set(payload) != {"pages"} or not isinstance(payload["pages"], list):
        raise ValueError("Expected minimal pages/page/text JSON")
    pages = tuple(PageText.from_payload(page) for page in payload["pages"])
    if any(page.page != index for index, page in enumerate(pages, 1)):
        raise ValueError("Physical pages must be consecutive from 1, including empty pages")
    return pages


def reconstruct_paragraphs(pages: tuple[PageText, ...], *,
                           ledger: "NormalizationLedger | None" = None,
                           hyphen_pages: frozenset[int] = frozenset()) -> Reconstruction:
    """Join across empty pages until LF; add a space only if neither edge is whitespace.

    The normal M24 path preserves edge whitespace and uses no language
    heuristics. An opt-in layout may supply verified discretionary joins.
    """
    if any(page.page != index for index, page in enumerate(pages, 1)):
        raise ValueError("Physical pages must be consecutive from 1, including empty pages")
    if any(not 0 < number < len(pages) or not pages[number].text[:1].islower()
           or not pages[number-1].text.rstrip(" \t").endswith("\xad") for number in hyphen_pages):
        raise ValueError("Invalid discretionary cross-page join")
    paragraphs: list[Paragraph] = []
    omitted: list[SourceRange] = []
    chunks: list[str] = []
    portions: list[Portion] = []
    separators: list[int] = []
    length = 0
    trace = None
    if ledger is not None:
        from .normalization_trace import ParagraphReconstructionTrace
        trace = ParagraphReconstructionTrace(ledger,pages)

    def finish() -> None:
        nonlocal length
        text = "".join(chunks)
        if text.strip():
            paragraphs.append(Paragraph(len(paragraphs) + 1, text, tuple(portions), tuple(separators)))
        else:
            omitted.extend(part.source for part in portions)
        if trace is not None:
            trace.finish(text,paragraphs[-1].id if text.strip() else None)
        chunks.clear()
        portions.clear()
        separators.clear()
        length = 0

    for page in pages:
        start = 0
        for segment in page.text.split("\n"):
            if segment:
                raw_end = start + len(segment)
                kept = segment
                if page.page in hyphen_pages and raw_end == len(page.text):
                    stem = segment.rstrip(" \t")
                    if not stem.endswith("\xad") or len(stem) < 2:
                        raise ValueError("Proven discretionary page hyphen unavailable")
                    kept = stem[:-1]
                joins_word = start == 0 and page.page-1 in hyphen_pages
                synthetic = bool(chunks and not joins_word
                                 and not chunks[-1][-1].isspace() and not kept[0].isspace())
                if synthetic:
                    separators.append(length)
                    chunks.append(" ")
                    length += 1
                chunks.append(kept)
                end = start + len(kept)
                portions.append(Portion(SourceRange(page.page, start, end),
                                        length, length + len(kept)))
                length += len(kept)
                if trace is not None:
                    trace.segment(page.page,start,end,synthetic)
                    if end < raw_end:
                        trace.discretionary_hyphen(page.page, end, raw_end)
            start += len(segment)
            if start < len(page.text):
                if trace is not None:
                    trace.delimiter(page.page,start)
                finish()
                start += 1
    finish()
    if trace is not None:
        trace.close()
    return Reconstruction(tuple(paragraphs), tuple(omitted))


def build_batches(paragraphs: tuple[Paragraph, ...],
                  threshold: int = DEFAULT_BATCH_CHARACTERS) -> tuple[TextBatch, ...]:
    """Greedy consecutive packing by content characters, with no paragraph split."""
    if type(threshold) is not int or threshold <= 0:
        raise ValueError("Batch threshold must be a positive integer")
    batches: list[TextBatch] = []
    current: list[Paragraph] = []
    characters = 0
    for paragraph in paragraphs:
        if current and characters + len(paragraph.text) > threshold:
            batches.append(TextBatch(len(batches) + 1, tuple(current)))
            current = []
            characters = 0
        current.append(paragraph)
        characters += len(paragraph.text)
    if current:
        batches.append(TextBatch(len(batches) + 1, tuple(current)))
    return tuple(batches)


def batches_payload(batches: tuple[TextBatch, ...]) -> dict[str, Any]:
    """Only linguistic content goes to the preview; no internal mapping leaks."""
    return {"batches": [{"id": batch.id, "paragraphs": [
        {"id": paragraph.id, "text": paragraph.text} for paragraph in batch.paragraphs
    ]} for batch in batches]}


def audit_reconstruction(pages: tuple[PageText, ...], result: Reconstruction) -> tuple[str, ...]:
    """Check exact ordered source coverage (excluding LF) and synthetic positions."""
    errors: list[str] = []
    ranges: list[SourceRange] = []
    for expected_id, paragraph in enumerate(result.paragraphs, 1):
        if paragraph.id != expected_id or not paragraph.text.strip():
            errors.append(f"Invalid paragraph {expected_id}")
        cursor = 0
        synthetic = []
        for part in paragraph.portions:
            source = part.source
            if part.paragraph_start == cursor + 1 and paragraph.text[cursor:cursor + 1] == " ":
                synthetic.append(cursor)
                cursor += 1
            valid = (1 <= source.page <= len(pages)
                     and 0 <= source.start < source.end <= len(pages[source.page - 1].text)
                     and part.paragraph_start == cursor
                     and part.paragraph_end - part.paragraph_start == source.end - source.start
                     and paragraph.text[part.paragraph_start:part.paragraph_end]
                     == pages[source.page - 1].text[source.start:source.end])
            if not valid:
                errors.append(f"Invalid mapping in paragraph {paragraph.id}")
            cursor = part.paragraph_end
            ranges.append(source)
        if cursor != len(paragraph.text) or tuple(synthetic) != paragraph.separators:
            errors.append(f"Invalid synthetic coverage in paragraph {paragraph.id}")
    if ranges != sorted(ranges, key=lambda source: (source.page, source.start)):
        errors.append("Reordered source portions")
    for source in result.omitted_whitespace:
        if (not 1 <= source.page <= len(pages)
                or not 0 <= source.start < source.end <= len(pages[source.page - 1].text)
                or pages[source.page - 1].text[source.start:source.end].strip()):
            errors.append("Invalid omitted whitespace")
    ranges.extend(result.omitted_whitespace)
    ranges.sort(key=lambda source: (source.page, source.start))
    index = 0
    for page in pages:
        cursor = 0
        while index < len(ranges) and ranges[index].page == page.page:
            source = ranges[index]
            if source.start < cursor or page.text[cursor:source.start].strip("\n"):
                errors.append(f"Lost or duplicated source content on page {page.page}")
            cursor = source.end
            index += 1
        if page.text[cursor:].strip("\n"):
            errors.append(f"Unmapped source content on page {page.page}")
    if index != len(ranges):
        errors.append("Unknown source page")
    return tuple(errors)
