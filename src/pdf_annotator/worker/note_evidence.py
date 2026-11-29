"""Read-only native evidence; called synchronously only by the PDF owner."""

from dataclasses import replace
from statistics import median
from typing import Any

import pymupdf

from ..domain.note_evidence import NativeLine, NativeSpan, PageEvidence
from ..domain.text import MAX_PATHOLOGICAL_PAGE_CHARACTERS
from .review_localization_text import (
    EXTRACTION_FLAGS, base_textpage, character_quad, page_bounds,
)


def extract_note_evidence(document: Any, page_index: int, *, unicode_resolver=None) -> PageEvidence:
    if type(page_index) is not int or not 0 <= page_index < document.page_count:
        raise ValueError("Page outside document")
    page = document.load_page(page_index)
    bounds = page_bounds(page)
    textpage = base_textpage(page, EXTRACTION_FLAGS)
    native = textpage.extractText(sort=False)
    if len(native) > MAX_PATHOLOGICAL_PAGE_CHARACTERS:
        raise ValueError("Page exceeds native text diagnostic limit")
    lines = []
    parts = []
    cursor = 0
    layouts = {}
    for block_index, block in enumerate(textpage.extractRAWDICT(sort=False)["blocks"]):
        if block.get("type") != 0:
            continue
        for line_index, line in enumerate(block["lines"]):
            text, spans, quads, sizes = [], [], [], []
            offset = 0
            for span in line["spans"]:
                start = offset
                for char in span["chars"]:
                    value = char["c"]
                    text.append(value)
                    quad = character_quad(tuple(line["dir"]), span, char, bounds)
                    points = tuple((p.x, p.y) for p in quad.points) if quad else None
                    # A native glyph expanding to several code points has no
                    # exact per-character geometry. Do not pretend otherwise.
                    quads.extend([points if len(value) == 1 else None] * len(value))
                    offset += len(value)
                    if value.strip():
                        sizes.extend([span["size"]] * len(value))
                spans.append(NativeSpan(start, offset, span["size"], span["font"],
                                        span["flags"], span["origin"][1]))
            value = "".join(text)
            if unicode_resolver is not None and "\ufffd" in value:
                layouts[block.get("number", block_index), line_index] = line
            direction = line.get("dir", (1, 0))
            lines.append(NativeLine(page_index + 1, block.get("number", block_index), line_index,
                                    value, tuple(line["bbox"]), median(sizes) if sizes else 0,
                                    tuple(spans), tuple(quads), cursor,
                                    direction[0] > .99 and abs(direction[1]) < .05 and not line.get("wmode")))
            parts.append(value + "\n")
            cursor += len(value) + 1
    exact = "".join(parts) == native
    if not exact:
        lines = [replace(line, native_start=None) for line in lines]
    evidence = PageEvidence(page_index + 1, bounds.width, bounds.height, native,
                            tuple(lines), note_separators(page), exact)
    if unicode_resolver is not None and unicode_resolver.detect(evidence) and exact:
        unicode_resolver.collect(page, evidence, layouts)
    return evidence


def note_separators(page: pymupdf.Page) -> tuple[tuple[float, float, float, float], ...]:
    # get_drawings() in the pinned binding temporarily calls set_rotation(0)
    # and runs annotation appearances too. Use the existing contents-only
    # device with native vector collection instead. Keep its block numbers
    # separate from the unchanged native text-source contract above.
    vectors = base_textpage(page, EXTRACTION_FLAGS | pymupdf.TEXT_COLLECT_VECTORS)
    return tuple(tuple(block["bbox"]) for block in vectors.extractDICT(sort=False)["blocks"]
                 if block.get("type") == 3 and block.get("stroked")
                 and block.get("alpha", 255) > 0
                 and block["bbox"][2] - block["bbox"][0] >= 18
                 and block["bbox"][3] - block["bbox"][1] <= 2)
