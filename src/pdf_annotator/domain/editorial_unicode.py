"""Immutable evidence for a one-slot reading projection."""

from dataclasses import dataclass
from unicodedata import category

STANDARD_LIGATURES = dict(zip("ﬀﬁﬂﬃﬄﬅﬆ", ("ff", "fi", "fl", "ffi", "ffl", "st", "st"), strict=True))
UNICODE_READING = "editorial_unicode_reading"
MAX_SEQUENCE = 16


def usable_recovery(text: str) -> bool:
    return bool(text) and len(text) <= MAX_SEQUENCE and all(
        c != "\ufffd" and category(c)[0] not in "C" and not c.isspace() for c in text)


def expand_standard(text: str) -> str:
    return "".join(STANDARD_LIGATURES.get(c, c) for c in text)


@dataclass(frozen=True, slots=True)
class GlyphEvidence:
    font_xref: int
    font_generation: int
    font_resource: str
    program_sha256: str
    code: int
    cid: int
    gid: int
    operator: int
    byte_offset: int
    origin: tuple[float, float]
    rules: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class UnicodeReading:
    page: int
    block: int
    line: int
    offset: int
    source: str
    text: str
    glyph: GlyphEvidence | None = None
    cluster_base: int | None = None
