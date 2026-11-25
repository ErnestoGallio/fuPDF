"""Transient line-break evidence; never orders or rebuilds PDF text."""

from dataclasses import dataclass
from statistics import median
from typing import Literal
import re


@dataclass(frozen=True, slots=True)
class LineEvidence:
    end: int
    block: int
    left: float
    right: float
    top: float
    bottom: float
    size: float
    text: str
    first_word_width: float | None = None
    horizontal: bool = True


@dataclass(frozen=True, slots=True)
class Alignment:
    kind: Literal["justified", "left", "uncertain"] = "uncertain"
    left: float = 0
    right: float = 0
    size: float = 0
    leading: float = 0
    right_tolerance: float = 0


def reliable(line: LineEvidence) -> bool:
    # Literal indentation/wide space runs make a line bbox a poor estimate of
    # prose margins (expressive typography and preformatted listings).
    return (line.horizontal and bool(line.text.strip()) and "\t" not in line.text
            and not re.search(r"^[ \t]+|[ \t]{3,}", line.text.rstrip(" \t")))


def alignment(lines: list[LineEvidence]) -> Alignment:
    ordinary = [line for line in lines if reliable(line) and line.size > 0
                and len(line.text.split()) >= 4 and line.right - line.left >= 8 * line.size]
    if len(ordinary) < 6:
        return Alignment()
    size = median(line.size for line in ordinary)
    ordinary = [line for line in ordinary if abs(line.size - size) <= .1 * size]
    if len(ordinary) < 6:
        return Alignment()
    left = median(line.left for line in ordinary)
    right = median(line.right for line in ordinary)
    stable = sum(abs(line.left - left) <= .4 * size for line in ordinary) / len(ordinary)
    steps = [b.top - a.top for a, b in zip(lines, lines[1:])
             if a.horizontal and b.horizontal and .8 * size < b.top - a.top < 2 * size]
    if stable < .75 or len(steps) < 3:
        return Alignment()
    leading = median(steps)
    full = sum(abs(line.right - right) <= .4 * size for line in ordinary) / len(ordinary)
    if full >= .65:
        kind = "justified"
        # Estimate noise only from the already established full-line cohort.
        # MAD prevents a final line a few points short from widening its own
        # threshold. Three robust standard deviations plus a small font-relative
        # floor tolerate coordinate/font rounding without a page-width cutoff.
        full_rights = [line.right for line in ordinary if abs(line.right - right) <= .4 * size]
        right = median(full_rights)
        mad = median(abs(edge - right) for edge in full_rights)
        tolerance = max(.1 * size, 3 * 1.4826 * mad)
    elif full < .5 and max(line.right for line in ordinary) - min(line.right for line in ordinary) > 3 * size:
        kind = "left"
        right = max(line.right for line in ordinary)
    else:
        kind = "uncertain"
    return Alignment(kind, left, right, size, leading,
                     tolerance if kind == "justified" else 0)


def supported_ending(lines: list[LineEvidence], index: int, profile: Alignment) -> bool:
    """Do not carry a prose margin across unrelated expressive typography.

    A short candidate needs no minimum width or word count, but its reference
    must be supported nearby in native order. Blank rows are allowed around
    headings; incompatible nonblank rows stop the local evidence.
    """
    for direction in (-1, 1):
        previous = lines[index]
        for distance in range(1, 9):
            position = index + direction * distance
            if not 0 <= position < len(lines):
                break
            line = lines[position]
            if direction * (line.top - previous.top) <= .5 * profile.size:
                break
            if not line.text.strip():
                previous = line
                continue
            if (not reliable(line) or abs(line.size - profile.size) > .1 * profile.size
                    or abs(line.left - profile.left) > 4 * profile.size):
                break
            if (len(line.text.split()) >= 4 and abs(line.left - profile.left) <= .4 * profile.size
                    and abs(line.right - profile.right) <= .4 * profile.size):
                return True
            previous = line
    return False


def classify_breaks(lines: list[LineEvidence]) -> frozenset[int]:
    """Return only native newline offsets supported by local typography.

    Native blocks provide local sampling, not automatic paragraph boundaries.
    Same-baseline fragments and backwards jumps (columns/footer order) never
    supply evidence. Uncertain profiles deliberately miss some paragraphs.
    """
    blocks: dict[int, list[LineEvidence]] = {}
    for line in lines:
        blocks.setdefault(line.block, []).append(line)
    profiles = {block: alignment(group) for block, group in blocks.items()}
    tabulated = {block for block, group in blocks.items() if any("\t" in line.text for line in group)}
    local = []
    for index, line in enumerate(lines):
        profile = profiles[line.block]
        if profile.kind == "uncertain" and line.size > 0:
            # PDF block splits are not paragraph evidence. Sample a bounded
            # native-order neighbourhood when a block alone is too small.
            window = lines[max(0, index - 8):index + 9]
            compatible = [other for other in window if abs(other.size - line.size) <= .1 * line.size
                          and abs(other.left - line.left) <= 4 * line.size]
            profile = alignment(compatible)
        local.append(profile)
    result = set()
    for index, current in enumerate(lines):
        profile = local[index]
        following = lines[index + 1] if index + 1 < len(lines) else None
        if not reliable(current):
            continue
        if current.block in tabulated:
            continue
        same = following is not None and following.block == current.block
        short = (profile.kind == "justified"
                 and abs(current.size - profile.size) <= .1 * profile.size
                 and abs(current.left - profile.left) <= .4 * profile.size
                 and profile.right - current.right > profile.right_tolerance
                 and not current.text.rstrip(" \t").endswith("-")
                 and supported_ending(lines, index, profile))
        if following is None:
            if short:
                result.add(current.end)
            continue
        if not reliable(following):
            # A native blank line must not suppress an independently proven
            # justified ending (e.g. a short heading surrounded by blank rows).
            if short and not following.text.strip() and following.top - current.top > .5 * current.size:
                result.add(current.end)
            continue
        if following.block in tabulated:
            continue
        # Do not mistake PDF line fragments on the same baseline for paragraphs.
        step = following.top - current.top
        if step <= .5 * max(current.size, following.size):
            continue
        # No word count, minimum overlap or next-line indentation is required
        # for a justified ending; even a single syllable may finish it.
        if short:
            result.add(current.end)
            continue
        next_profile = local[index + 1]
        reference = profile if profile.kind != "uncertain" else next_profile
        if reference.kind == "uncertain":
            continue
        lane = min(current.right, following.right) - max(current.left, following.left)
        if lane <= 2 * reference.size:
            continue
        prose_pair = len(current.text.split()) >= 3 and len(following.text.split()) >= 3
        ordinary_next = following.right - following.left >= .35 * (reference.right - reference.left)
        indent = (ordinary_next and abs(current.left - reference.left) <= .4 * reference.size
                  and 1.5 * reference.size <= following.left - reference.left <= 4 * reference.size)
        gap = (1.75 * reference.leading < step < 6 * reference.leading
               and len(current.text.strip()) >= 8 and len(following.text.strip()) >= 8)
        fit = (same and prose_pair and profile.kind == "left" and following.first_word_width is not None
               and abs(following.size - profile.size) <= .1 * profile.size
               and abs(following.left - profile.left) <= .4 * profile.size
               and profile.right - current.right > .25 * (profile.right - profile.left)
               and profile.right - current.right > following.first_word_width + profile.size)
        if (prose_pair and indent) or gap or fit:
            result.add(current.end)
    return frozenset(result)
