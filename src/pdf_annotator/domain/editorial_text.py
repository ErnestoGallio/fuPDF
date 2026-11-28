"""Source-bound normalization of the reading slices prepared for M26 batches."""

from collections import Counter, defaultdict
from copy import copy
from dataclasses import dataclass
import re

from .normalization_ledger import NativeOriginResolver, NormalizationLedger, TextRange
from .normalization_trace import _Writer
from .structured_text import alphabetic_hyphenation


_SPACES = re.compile(r"[ \t]+")
_WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
_PREFIX = re.compile(r"[^\W\d_]+$")
_SUFFIX = re.compile(r"[^\W\d_]+")


@dataclass(frozen=True, slots=True)
class Deletion:
    start: int
    end: int
    kind: str


@dataclass(frozen=True, slots=True)
class ReadingEdits:
    source: TextRange
    removed: tuple[Deletion, ...]

    def map_offset(self, offset: int) -> int:
        return offset-sum(max(0,min(offset,d.end)-d.start) for d in self.removed)

    def copies(self, length: int) -> tuple[tuple[int, int, int], ...]:
        cursor = start = 0
        pieces = []
        for edit in self.removed:
            if start < edit.start:
                size = edit.start-start
                pieces.append((cursor,cursor+size,self.source.start+start))
                cursor += size
            start = edit.end
        if start < length:
            pieces.append((cursor,cursor+length-start,self.source.start+start))
        return tuple(pieces)


class EditorialNormalizer:
    def __init__(self, ledger: NormalizationLedger) -> None:
        self.ledger = ledger
        self.resolver: NativeOriginResolver | None = None
        self.words: Counter[str] | None = None
        self.lines = {}

    def _wrapped(self, span: TextRange, hyphen: int, following: int) -> bool:
        if self.resolver is None:
            self.resolver = NativeOriginResolver(self.ledger)
            self.lines = {(p,l.block,l.line):l for p, source in self.ledger.sources.items() for l in source.lines}
        origins = []
        for i in (hyphen,following):
            parts = self.resolver.origins(TextRange(span.unit,span.start+i,span.start+i+1))
            if len(parts)!=1 or len(parts[0].native)!=1 or parts[0].synthetic or parts[0].unresolved:
                return False
            origins.append(parts[0].native[0])
        left,right = origins
        before = self.lines.get((left.page,left.block,left.line))
        after = self.lines.get((right.page,right.block,right.line))
        if before is None or after is None or before == after and left.page == right.page:
            return False
        a,b = self.ledger.sources[left.page].text,self.ledger.sources[right.page].text
        return (not a[left.end:before.end].strip(" \t") and not b[after.start:right.start].strip(" \t")
                and (right.page==left.page+1 or right.page==left.page and left.end<right.start
                     and not a[left.end:right.start].strip()))

    def _attested_join(self, left: str, right: str) -> bool:
        prefix = _PREFIX.search(left)
        suffix = _SUFFIX.match(right)
        if prefix is None or suffix is None:
            return False
        a,b = prefix.group(),suffix.group()
        if self.words is None:
            self.words = Counter(m.group().casefold() for source in self.ledger.sources.values()
                                 for m in _WORD.finditer(source.text))
        return self.words[(a+b).casefold()]>=2 and not self.words[(a+"-"+b).casefold()]

    def edits(self, text: str, span: TextRange, separators: tuple[tuple[int, int], ...],
              protected: tuple[tuple[int, int], ...] = ()) -> ReadingEdits:
        removed = []
        separator_index = 0
        for match in _SPACES.finditer(text):
            a,b = match.span()
            if a==0 or b==len(text):
                removed.append(Deletion(a,b,"editorial_edge_space"))
                continue
            while separator_index<len(separators) and separators[separator_index][1]<=a:
                separator_index+=1
            if separator_index==len(separators) or b<=separators[separator_index][0]:
                continue
            if (alphabetic_hyphenation(text[max(0,a-2):a],text[b:b+1],"-\xad")
                    and self._wrapped(span,a-1,b)):
                drop = text[a-1]=="\xad" or self._attested_join(text[:a-1],text[b:])
                removed.append(Deletion(a-1 if drop else a,b,
                                        "editorial_wrapped_hyphen" if drop else "editorial_wrapped_space"))
            elif b-a>1:
                # Prefer the native ASCII space when the join already had one.
                keep = next((i for i in range(a,b) if text[i]==" " and
                             all(not x<=i<y for x,y in separators[separator_index:] if x<b)),None)
                if keep is None:
                    keep = text.find(" ",a,b)
                if a<keep:
                    removed.append(Deletion(a,keep,"editorial_join_space"))
                if keep+1<b and keep>=0:
                    removed.append(Deletion(keep+1,b,"editorial_join_space"))
        return ReadingEdits(span,tuple(d for d in removed if not any(a<d.end and d.start<b for a,b in protected)))


def record_readings(ledger: NormalizationLedger, readings: dict[str, tuple[str, ReadingEdits]]) -> tuple[
    NormalizationLedger, dict[str, str],
]:
    if not readings:
        return ledger, {}
    # A second consumer operates on the same bound units. It does not modify
    # their provenance or the original reconstruction.
    ledger = copy(ledger)
    ledger.units = ledger.units.copy()
    ledger.operations = ledger.operations.copy()
    ledger.stages = ledger.stages.copy()
    grouped = defaultdict(list)
    for identity,(text,edits) in readings.items():
        grouped[edits.source.unit].append((identity,text,edits))
    stage,sink = "m26:payload-reading","m26:payload-reading:unused"
    ledger.unit(sink,"reading_slice_complement", "")
    names = {identity:f"{stage}:{identity}" for identity in readings}
    ledger.stage(stage,"m26.payload_reading",inputs=tuple(grouped),outputs=(sink,*names.values()))
    skip = _Writer(ledger,stage,sink)
    normalized = {}
    for unit,items in grouped.items():
        cursor = 0
        for identity,text,edits in sorted(items,key=lambda item:item[2].source.start):
            start,end = edits.source.start,edits.source.end
            skip.remove(unit,cursor,start,"outside_normalized_view",excluded=True)
            writer = _Writer(ledger,stage,names[identity])
            chars = []
            previous = 0
            for d in edits.removed:
                writer.copy(unit,start+previous,start+d.start)
                writer.remove(unit,start+d.start,start+d.end,d.kind)
                chars.append(text[previous:d.start])
                previous = d.end
            writer.copy(unit,start+previous,end)
            chars.append(text[previous:])
            normalized[identity] = "".join(chars)
            ledger.unit(names[identity],"editorial_payload_reading",normalized[identity])
            cursor = end
        skip.remove(unit,cursor,ledger.units[unit].length,"outside_normalized_view",excluded=True)
    return ledger, normalized
