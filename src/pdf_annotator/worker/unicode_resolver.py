"""Sparse snapshot-local Unicode evidence acquired with M26.1."""

from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from math import floor
import re
from time import perf_counter
from unicodedata import category

from ..domain.editorial_unicode import (
    GlyphEvidence, STANDARD_LIGATURES, UnicodeReading, expand_standard, usable_recovery,
)
from ..domain.note_evidence import PageEvidence


_ANOMALIES = re.compile(r"[\ufffd\ufb00-\ufb06]")
MAX_RECOVERIES = 8192
MAX_PARSED_PROGRAMS = 24
MAX_ANOMALOUS_PAGES = 1024
MAX_GLYPH_CACHE = 4096


class UnicodeResolver:
    def __init__(self) -> None:
        self.readings: dict[int, tuple[UnicodeReading, ...]] = {}
        self.times: Counter[str] = Counter()
        self.counts: Counter[str] = Counter()
        self._fonts = {}
        self._font_programs = {}
        self._programs = {}
        self._candidates = lru_cache(maxsize=MAX_GLYPH_CACHE)(self._resolve_candidate)

    def detect(self, evidence: PageEvidence) -> bool:
        started = perf_counter()
        need_raw = "\ufffd" in evidence.native_text
        standards = []
        for match in _ANOMALIES.finditer(evidence.native_text):
            if len(standards) + self.counts["recovered"] >= MAX_RECOVERIES:
                break
            if match[0] == "\ufffd":
                continue
            standards.append((match.start(), match[0]))
        if standards and evidence.mapping_exact:
            items = []
            lines = iter(evidence.lines)
            line = next(lines, None)
            for offset, char in standards:
                while line is not None and offset >= line.native_start + len(line.text):
                    line = next(lines, None)
                if line is not None and offset >= line.native_start:
                    items.append(UnicodeReading(evidence.page, line.block, line.line, offset, char,
                                                STANDARD_LIGATURES[char]))
            self.readings[evidence.page] = tuple(items)
            self.counts["standard"] += len(items)
            self.counts["recovered"] += len(items)
        self.times["detection"] += perf_counter() - started
        return need_raw and self.counts["raw_pages"] < MAX_ANOMALOUS_PAGES and self.counts["recovered"] < MAX_RECOVERIES

    def collect(self, page, evidence: PageEvidence, layouts: dict[tuple[int, int], dict]) -> None:
        # Both parsers are imported only after an actual U+FFFD was detected.
        from pypdf.errors import PdfReadError
        from zlib import error as ZlibError
        from .unicode_pdf import UnsupportedUnicodeEvidence, painted_glyphs

        self.counts["raw_pages"] += 1
        started = perf_counter()
        try:
            painted = painted_glyphs(page, self._fonts)
            content = perf_counter()
            self.times["content_stream"] += content - started
            traced, positions = _trace(page, painted)
            self.times["trace"] += perf_counter() - content
        except (UnsupportedUnicodeEvidence, PdfReadError, KeyError, ValueError, RuntimeError, TypeError,
                IndexError, AttributeError, OverflowError, RecursionError, ZlibError):
            self.counts["unbound_pages"] += 1
            self.times["binding"] += perf_counter() - started
            return
        observations = []
        for line in evidence.lines:
            if "\ufffd" not in line.text or not line.horizontal or line.native_start is None:
                continue
            layout = layouts.get((line.block, line.line))
            if layout is None:
                continue
            chars = [(span, ch) for span in layout["spans"] for ch in span["chars"]]
            if len(chars) != len(line.text):
                continue
            for offset, (span, char) in enumerate(chars):
                if char["c"] != "\ufffd" or char.get("synthetic"):
                    continue
                index = _trace_slot(char, traced, positions)
                if index is None:
                    continue
                item = painted[index]
                before, after, neighbor_text = _neighbors(index, item, offset, chars, painted, traced)
                observations.append((line, offset, span, char, item, before, after, neighbor_text))
        self.times["binding"] += perf_counter() - started
        prior = self.readings.get(evidence.page, ())
        resolved = []
        for line, offset, span, char, item, before, after, neighbors in observations:
            if self.counts["recovered"] >= MAX_RECOVERIES:
                break
            got = self._answer(page.parent, item, before, after, neighbors)
            if got is None:
                continue
            value, program, rules = got
            # Marks can borrow base geometry only with both a shaping
            # backtrack and the matching adjacent glyph on the same raw row.
            cluster_base = None
            if (len(value) == 1 and category(value).startswith("M") and before and offset and
                    any(rule.startswith("GSUB:chain_backtrack:") for rule in rules) and neighbors[:1].isalpha()):
                cluster_base = line.native_start + offset - 1
            glyph = GlyphEvidence(item.font.xref, item.font.generation, item.resource, program,
                                  item.code, item.code, item.gid, item.operator, item.byte_offset,
                                  tuple(char["origin"]), rules)
            resolved.append(UnicodeReading(evidence.page, line.block, line.line, line.native_start + offset,
                                           "\ufffd", value, glyph, cluster_base))
            self.counts["recovered"] += 1
            self.counts["font_recovered"] += 1
        if resolved:
            self.readings[evidence.page] = tuple(sorted((*prior, *resolved), key=lambda r: r.offset))

    def _answer(self, doc, item, before, after, neighbors):
        explicit = item.font.unicode.get(item.code, ())
        if explicit and explicit != frozenset({"\ufffd"}):
            if len(explicit) != 1 or not usable_recovery(value := next(iter(explicit))):
                return None
            return expand_standard(value), "", ("ToUnicode",)
        if item.font.program_xref not in self._font_programs:
            started = perf_counter()
            self._font_programs[item.font.program_xref] = self._load_program(doc, item.font.program_xref)
            self.times["font_parsing"] += perf_counter() - started
        program = self._font_programs[item.font.program_xref]
        if program is None:
            return None
        started = perf_counter()
        try:
            answer = self._candidates(program, item.font.xref, item.font.generation, item.resource, item.code,
                                      item.gid, before, after, neighbors)
        except (ValueError, KeyError, IndexError, RecursionError):
            return None
        finally:
            self.times["recovery"] += perf_counter() - started
        return (answer[0], program, answer[1]) if answer else None

    def _load_program(self, doc, xref):
        from struct import error as StructError
        from zlib import error as ZlibError
        from fontTools.ttLib import TTLibError
        from .unicode_font import FontEvidence
        from .unicode_pdf import MAX_FONT, bounded_stream

        if not xref or len(self._programs) >= MAX_PARSED_PROGRAMS:
            return None
        try:
            data = bounded_stream(doc, xref, MAX_FONT)
            digest = sha256(data).hexdigest()
            if digest not in self._programs:
                self._programs[digest] = None
                self._programs[digest] = FontEvidence(data)
            return digest if self._programs[digest] is not None else None
        except (TTLibError, StructError, ZlibError, OSError, ValueError, KeyError, IndexError,
                TypeError, AttributeError, AssertionError, RecursionError, OverflowError, RuntimeError):
            self.counts["unsupported_programs"] += 1
            return None

    def _resolve_candidate(self, program, xref, generation, resource, code, gid, before, after, neighbors):
        return self._programs[program].resolve(gid, before, after, neighbors)

    def metrics(self) -> dict:
        cache = self._candidates.cache_info()
        return dict(self.counts, cache_hits=cache.hits, cache_misses=cache.misses,
                    programs=len(self._programs), milliseconds={k: 1000*v for k, v in self.times.items()})

    def clear(self) -> None:
        self._candidates.cache_clear()
        self._programs.clear()
        self._font_programs.clear()
        self._fonts.clear()

    def reset(self) -> None:
        self.clear()
        self.readings.clear()
        self.counts.clear()
        self.times.clear()


def _trace(page, painted):
    from .unicode_pdf import UnsupportedUnicodeEvidence

    traced = []
    name_key = lambda name: name.replace(" ", "").replace("-", "")
    actual_font_names = {}
    for span in page.get_texttrace():
        name = name_key(span["font"])
        for cp, gid, origin, _ in span["chars"]:
            if gid < 0:
                continue
            index = len(traced)
            if index >= len(painted):
                raise UnsupportedUnicodeEvidence("trace_count_mismatch")
            item = painted[index]
            if item.font.xref not in actual_font_names:
                actual_font_names[item.font.xref] = name_key(item.font.base)
            if gid != item.gid or name != actual_font_names[item.font.xref]:
                raise UnsupportedUnicodeEvidence("trace_font_or_gid_mismatch")
            mapped = item.font.unicode.get(item.code, ())
            if len(mapped) == 1 and (value := next(iter(mapped))) != "\ufffd" and len(value) == 1 and cp != ord(value) and cp != 0xfffd:
                raise UnsupportedUnicodeEvidence("trace_unicode_mismatch")
            traced.append((cp, origin, span["dir"][0] > .99 and abs(span["dir"][1]) < .05 and not span["wmode"]))
    if len(traced) != len(painted):
        raise UnsupportedUnicodeEvidence("trace_count_mismatch")
    positions = defaultdict(list)
    for i, (cp, (x, y), horizontal) in enumerate(traced):
        if cp == 0xfffd and horizontal:
            positions[floor(x), floor(y)].append(i)
    return traced, positions


def _same_position(first, second) -> bool:
    return abs(first[0] - second[0]) <= .02 and abs(first[1] - second[1]) <= .02


def _trace_slot(char, traced, positions):
    x, y = char["origin"]
    hits = [i for dx in (-1, 0, 1) for dy in (-1, 0, 1)
            for i in positions.get((floor(x)+dx, floor(y)+dy), ()) if _same_position((x, y), traced[i][1])]
    return hits[0] if len(hits) == 1 else None


def _neighbors(index, item, start, chars, painted, traced):
    """Require matching raw-row and paint-order neighbors, including font identity."""
    def follow(step):
        for delta in range(1, 5):
            raw_index = start + step*delta
            paint_index = index + step*delta
            if not 0 <= raw_index < len(chars) or not 0 <= paint_index < len(painted):
                break
            glyph = painted[paint_index]
            _, char = chars[raw_index]
            cp, origin, horizontal = traced[paint_index]
            if (glyph.font is not item.font or glyph.resource != item.resource or not horizontal or
                    char["c"] != chr(cp) or not _same_position(char["origin"], origin)):
                break
            yield glyph.gid, char["c"]

    before, after = tuple(follow(-1)), tuple(follow(1))
    neighbors = "".join(c for _, c in (*before[:1], *after[:1]))
    return tuple(g for g, _ in before), tuple(g for g, _ in after), neighbors
