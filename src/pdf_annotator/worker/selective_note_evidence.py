"""Two-pass native note evidence on the caller's PDF owner thread."""

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, replace
from itertools import chain
from statistics import median
from time import perf_counter
from typing import Literal

import pymupdf

from ..domain.note_detection import detect_notes
from ..domain.note_evidence import NativeLine, NativeSpan, NoteDiagnostics, PageEvidence, Quad
from ..domain.text import MAX_PATHOLOGICAL_PAGE_CHARACTERS
from .note_evidence import extract_note_evidence, note_separators
from .review_localization_text import EXTRACTION_FLAGS, base_textpage, character_quad, page_bounds


GeometryMode = Literal["selective", "full"]
LineKey = tuple[int, int]


@dataclass(frozen=True, slots=True)
class NoteGeometryScan:
    pages: tuple[PageEvidence, ...]
    diagnostics: NoteDiagnostics
    mode: GeometryMode
    raw_pages: int  # pages submitted to RAWDICT, including a retry on fallback
    requested_offsets: int  # distinct code-point slots acquired in returned pages
    total_offsets: int
    phases: tuple[tuple[str, float], ...]
    fallback: str | None = None


class _ExtractionMismatch(ValueError):
    pass


def _layouts(extraction: dict) -> Iterator[tuple[int, int, dict]]:
    for index, block in enumerate(extraction["blocks"]):
        if block.get("type") == 0:
            for line_index, line in enumerate(block["lines"]):
                yield block.get("number", index), line_index, line


def _native_lines(extraction: dict, page: int, *, raw: bool) -> Iterator[tuple[NativeLine, dict]]:
    cursor = 0
    for block, line_index, layout in _layouts(extraction):
        parts, spans, sizes = [], [], []
        offset = 0
        for span in layout["spans"]:
            if raw:
                chars = [char["c"] for char in span["chars"]]
                value = "".join(chars)
                weight = sum(len(char) for char in chars if char.strip())
            else:
                value = span["text"]
                weight = sum(not char.isspace() for char in value)
            end = offset + len(value)
            parts.append(value)
            sizes.extend([span["size"]] * weight)
            spans.append(NativeSpan(offset, end, span["size"], span["font"],
                                    span["flags"], span["origin"][1]))
            offset = end
        direction = layout["dir"]
        yield NativeLine(
            page, block, line_index, "".join(parts), tuple(layout["bbox"]),
            median(sizes) if sizes else 0, tuple(spans), (), cursor,
            direction[0] > .99 and abs(direction[1]) < .05 and not layout.get("wmode"),
            geometry_acquired=False,
        ), layout
        cursor += offset + 1


def _light_page(page: pymupdf.Page) -> PageEvidence:
    bounds = page_bounds(page)
    textpage = base_textpage(page, EXTRACTION_FLAGS)
    native = textpage.extractText(sort=False)
    if len(native) > MAX_PATHOLOGICAL_PAGE_CHARACTERS:
        raise ValueError("Page exceeds native text diagnostic limit")
    number = page.number + 1
    lines = tuple(line for line, _ in _native_lines(textpage.extractDICT(sort=False), number, raw=False))
    if native != "".join(line.text + "\n" for line in lines):
        raise _ExtractionMismatch(f"DICT native text mismatch on page {number}")
    return PageEvidence(number, bounds.width, bounds.height, native, lines, note_separators(page))


def _requested_lines(diagnostics: NoteDiagnostics) -> dict[int, set[LineKey]]:
    requested: dict[int, set[LineKey]] = defaultdict(set)
    placements = chain(
        (location for note in diagnostics.notes for location in note.content),
        (location for note in diagnostics.notes for segment in note.segments for location in segment.lines),
        (note.label_placement for note in diagnostics.notes),
        (reference.visible_label for reference in diagnostics.references),
        (section.location for section in diagnostics.sections),
        (location for hypothesis in diagnostics.continuations for location in hypothesis.lines),
    )
    for location in placements:
        requested[location.page].add((location.block, location.line))
    return requested


def _line_quads(layout: dict, bounds: pymupdf.Rect) -> tuple[Quad | None, ...]:
    quads = []
    direction = tuple(layout["dir"])
    for span in layout["spans"]:
        for char in span["chars"]:
            length = len(char["c"])
            quad = character_quad(direction, span, char, bounds) if length == 1 else None
            points = tuple((point.x, point.y) for point in quad.points) if quad else None
            quads.extend([points] * length)
    return tuple(quads)


def _bound_raw_layouts(page: pymupdf.Page, light: PageEvidence) -> dict[LineKey,dict]:
    textpage = base_textpage(page, EXTRACTION_FLAGS)
    extraction = textpage.extractRAWDICT(sort=False)
    if textpage.extractText(sort=False) != light.native_text:
        raise _ExtractionMismatch(f"RAWDICT native text mismatch on page {light.page}")
    raw = _native_lines(extraction, light.page, raw=True)
    matched = {}
    for original in light.lines:
        row = next(raw, None)
        key = (original.block, original.line)
        expected = replace(original,quads=(),geometry_acquired=False) if original.geometry_acquired else original
        if row is None or expected != row[0] or key in matched:
            raise _ExtractionMismatch(f"DICT/RAWDICT line mismatch on page {light.page}")
        matched[key] = row[1]
    if next(raw, None) is not None:
        raise _ExtractionMismatch(f"DICT/RAWDICT line inventory mismatch on page {light.page}")
    return matched


def _hydrate_page(page: pymupdf.Page, light: PageEvidence, wanted: set[LineKey], receive=None) -> PageEvidence:
    matched = _bound_raw_layouts(page,light)
    if not wanted <= matched.keys():
        raise _ExtractionMismatch(f"DICT/RAWDICT line inventory mismatch on page {light.page}")
    if receive is not None:
        receive(page, light, matched)
    bounds = page_bounds(page)
    lines = tuple(
        replace(original, quads=_line_quads(matched[original.block,original.line], bounds), geometry_acquired=True)
        if (original.block, original.line) in wanted else original for original in light.lines
    )
    return replace(light, lines=lines)


def scan_note_geometry(
    document: pymupdf.Document, *, mode: GeometryMode = "selective", unicode_resolver=None,
) -> NoteGeometryScan:
    """Acquire native evidence and run the existing detector on one PDF owner."""
    if mode not in ("selective", "full"):
        raise ValueError("Unknown note geometry mode")
    phases = []
    raw_pages = 0

    def selective() -> tuple[tuple[PageEvidence, ...], NoteDiagnostics]:
        nonlocal raw_pages
        start = perf_counter()
        light = tuple(_light_page(page) for page in document)
        phases.append(("dict", perf_counter() - start))
        start = perf_counter()
        wanted = _requested_lines(detect_notes(light))
        phases.append(("preselection", perf_counter() - start))
        start = perf_counter()
        hydrated = []
        for evidence in light:
            recover = unicode_resolver is not None and unicode_resolver.detect(evidence)
            if evidence.page in wanted:
                raw_pages += 1
                evidence = _hydrate_page(document[evidence.page - 1], evidence, wanted[evidence.page],
                                         unicode_resolver.collect if recover else None)
            elif recover:
                try:
                    page = document[evidence.page - 1]
                    started = perf_counter()
                    layouts = _bound_raw_layouts(page, evidence)
                    unicode_resolver.times["additional_rawdict"] += perf_counter() - started
                    unicode_resolver.collect(page, evidence, layouts)
                except _ExtractionMismatch:
                    unicode_resolver.counts["unbound_pages"] += 1
            hydrated.append(evidence)
        pages = tuple(hydrated)
        phases.append(("selective_rawdict", perf_counter() - start))
        start = perf_counter()
        diagnostics = detect_notes(pages)
        # Geometry may refine editorial certainty but must never expose a new
        # output placement outside the preliminary selection.
        if any(not keys <= wanted.get(page, set())
               for page, keys in _requested_lines(diagnostics).items()):
            raise _ExtractionMismatch("Final diagnostics require additional lines")
        phases.append(("detector", perf_counter() - start))
        return pages, diagnostics

    fallback = None
    if mode == "selective":
        start = perf_counter()
        try:
            pages, diagnostics = selective()
        except _ExtractionMismatch as error:
            fallback = str(error)
            phases = [("discarded_selective", perf_counter() - start)]
            mode = "full"
            if unicode_resolver is not None:
                unicode_resolver.reset()
    if mode == "full":
        start = perf_counter()
        pages = tuple(extract_note_evidence(document, i, unicode_resolver=unicode_resolver)
                      for i in range(document.page_count))
        raw_pages += len(pages)
        phases.append(("full_rawdict", perf_counter() - start))
        start = perf_counter()
        diagnostics = detect_notes(pages)
        phases.append(("detector", perf_counter() - start))

    total = requested = 0
    for page in pages:
        for line in page.lines:
            total += len(line.text)
            if line.geometry_acquired:
                requested += len(line.text)
    return NoteGeometryScan(pages, diagnostics, mode, raw_pages, requested, total, tuple(phases), fallback)
