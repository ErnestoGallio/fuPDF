"""Minimal page text and internal export binding; no paragraph model."""

from dataclasses import asdict, dataclass
import json
import re
from typing import Any
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .normalization_trace import PageNormalizationTrace

MAX_PAGE_JSON_BYTES = 64 * 1024 * 1024

_LINE_BREAK = r"\r\n|[\r\n\v\f\x85\u2028\u2029]"


def alphabetic_hyphenation(left: str, right: str, hyphens: str = "-") -> bool:
    """The M24 letter boundary rule, with a caller-selected hyphen alphabet."""
    return (len(left) >= 2 and left[-1] in hyphens and left[-2].isalpha() and right[:1].isalpha())


def normalize_page_text(text: str, *, paragraph_breaks: frozenset[int] = frozenset(),
                        protected_breaks: frozenset[int] = frozenset(),
                        trace: "PageNormalizationTrace | None" = None) -> str:
    """M24 only: protect confirmed paragraph LF, join and flatten other lines.

    A genuine compound broken after its hyphen is indistinguishable here.
    Every decision uses original newline offsets, even after earlier joins.
    """
    if any(type(offset) is not int or not 0 <= offset < len(text) or text[offset] != "\n"
           for offset in paragraph_breaks):
        raise ValueError("Invalid native paragraph offset")
    breaks = list(re.finditer(_LINE_BREAK, text))
    lines = re.split(_LINE_BREAK, text)
    parts = []
    if trace is not None:
        trace.begin(text,tuple((b.start(),b.end()) for b in breaks))
    for index, boundary in enumerate(breaks):
        left, right = lines[index], lines[index + 1]
        if boundary.start() in paragraph_breaks:
            kept, following = left.rstrip(" \t"), right.lstrip(" \t")
            parts.extend((kept, "\n"))
            if trace is not None:
                trace.line(index,kept,(boundary.start(),boundary.end()),len(right)-len(following),
                           "keep","confirmed_boundary_whitespace_removed")
            lines[index + 1] = following
            continue
        # Keep M24.1c's alphabetic-only rule, including successive line joins.
        trimmed_left, trimmed_right = left.rstrip(" \t"), right.lstrip(" \t")
        if alphabetic_hyphenation(trimmed_left, trimmed_right):
            parts.append(trimmed_left[:-1])
            if trace is not None:
                trace.line(index,trimmed_left[:-1],(boundary.start(),boundary.end()),len(right)-len(trimmed_right),
                           "drop","hyphen_and_boundary_whitespace_removed")
            lines[index + 1] = trimmed_right
            continue
        # Touch only trailing ASCII spaces at an ordinary native line boundary.
        # Leading indentation, tabs, wide expressive runs and dash-edge spacing
        # keep the historical flattening; geometry can also protect a boundary.
        ordinary = (boundary.start() not in protected_breaks
                    and all(not re.search(r"^[ \t]+|\t| {3,}", line.rstrip(" "))
                            for line in (left, right))
                    and not trimmed_left.endswith(("—", "–"))
                    and not trimmed_right.startswith(("—", "–")))
        if ordinary:
            left = left.rstrip(" ")
        parts.extend((left, " "))
        if trace is not None:
            trace.line(index,left,(boundary.start(),boundary.end()),0,"space","ordinary_trailing_space_removed")
    parts.append(lines[-1])
    result = "".join(parts)
    if trace is not None:
        trace.end_lines(lines[-1],result)
    if paragraph_breaks:
        # Preserve existing paragraph-edge trimming, including flattened blank
        # native rows around a confirmed LF, without touching interior spacing.
        paragraphs = result.split("\n")
        if trace is not None:
            trace.begin_cleanup()
        cleaned = []
        for i, original in enumerate(paragraphs):
            part, left_trim = original, 0
            if i == 0:
                part = part.rstrip(" \t")
            if i == len(paragraphs)-1:
                following = part.lstrip(" \t")
                left_trim = len(part)-len(following)
                part = following
            if 0 < i < len(paragraphs)-1:
                if trace is not None:
                    left_trim = len(part)-len(part.lstrip(" \t"))
                part = part.strip(" \t")
            cleaned.append(part)
            if trace is not None:
                trace.cleanup_part(len(original),left_trim,part,i < len(paragraphs)-1)
        result = "\n".join(cleaned)
        if trace is not None:
            trace.end_cleanup(result)
    output = result if result.strip() else ""
    if trace is not None:
        trace.finish(result,output)
    return output


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def integer(value: Any, minimum: int = 0) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError("Invalid extraction integer")


@dataclass(frozen=True, slots=True)
class ExtractionIdentity:
    """Transport precondition only; never written in the user's JSON."""
    document_id: str
    document_generation: int
    document_revision: int

    def __post_init__(self) -> None:
        if not isinstance(self.document_id, str) or not 0 < len(self.document_id) <= 128:
            raise ValueError("Invalid extraction document")
        integer(self.document_generation, 1)
        integer(self.document_revision)


@dataclass(frozen=True, slots=True)
class PageText:
    page: int
    text: str

    def __post_init__(self) -> None:
        integer(self.page, 1)
        if not isinstance(self.text, str) or "\r" in self.text:
            raise ValueError("Invalid page text")
        if self.text and not self.text.strip():
            raise ValueError("Whitespace-only page must be empty")

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "PageText":
        if not isinstance(payload, dict) or set(payload) != {"page", "text"}:
            raise ValueError("Invalid page text fields")
        return cls(**payload)
