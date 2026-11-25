"""Minimal page text and internal export binding; no paragraph model."""

from dataclasses import asdict, dataclass
import json
import re
from typing import Any

MAX_PAGE_JSON_BYTES = 64 * 1024 * 1024

_LINE_BREAK = r"\r\n|[\r\n\v\f\x85\u2028\u2029]"


def normalize_page_text(text: str, *, paragraph_breaks: frozenset[int] = frozenset(),
                        protected_breaks: frozenset[int] = frozenset()) -> str:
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
    for index, boundary in enumerate(breaks):
        left, right = lines[index], lines[index + 1]
        if boundary.start() in paragraph_breaks:
            parts.extend((left.rstrip(" \t"), "\n"))
            lines[index + 1] = right.lstrip(" \t")
            continue
        # Keep M24.1c's alphabetic-only rule, including successive line joins.
        trimmed_left, trimmed_right = left.rstrip(" \t"), right.lstrip(" \t")
        if (len(trimmed_left) >= 2 and trimmed_left[-1] == "-"
                and trimmed_left[-2].isalpha() and trimmed_right[:1].isalpha()):
            parts.append(trimmed_left[:-1])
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
    parts.append(lines[-1])
    result = "".join(parts)
    if paragraph_breaks:
        # Preserve existing paragraph-edge trimming, including flattened blank
        # native rows around a confirmed LF, without touching interior spacing.
        paragraphs = result.split("\n")
        paragraphs[0] = paragraphs[0].rstrip(" \t")
        paragraphs[-1] = paragraphs[-1].lstrip(" \t")
        result = "\n".join(part.strip(" \t") if 0 < i < len(paragraphs) - 1 else part
                           for i, part in enumerate(paragraphs))
    return result if result.strip() else ""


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
