"""Offline M26.4 payloads and their separate, local ledger binding."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from copy import copy
from dataclasses import asdict, dataclass, field, replace
from hashlib import sha256
import re
from time import perf_counter
from typing import Iterator

from .editorial_classification import EditorialClassification, EditorialElement
from .editorial_text import EditorialNormalizer, record_readings
from .editorial_unicode import UNICODE_READING, UnicodeReading
from .normalization_ledger import NormalizationLedger, TextRange
from .normalization_trace import _Writer
from .structured_text import canonical_json
from .text_batching import DEFAULT_BATCH_CHARACTERS


DEFAULT_MAX_PAYLOAD_BYTES = 64 * 1024
_ACCESSORY = frozenset({"running_header", "page_number"})
_BLOCKS_BYTES = len(b'{"blocks":[]}')
_NOTES_BYTES = len(b',"notes":[]')


@dataclass(frozen=True, slots=True)
class BatchPolicy:
    characters: int = DEFAULT_BATCH_CHARACTERS
    max_bytes: int = DEFAULT_MAX_PAYLOAD_BYTES
    include_accessories: bool = False

    def __post_init__(self) -> None:
        if (type(self.characters) is not int or self.characters <= 0
                or type(self.max_bytes) is not int or self.max_bytes <= _BLOCKS_BYTES):
            raise ValueError("Invalid editorial batch budget")


@dataclass(frozen=True, slots=True)
class BatchOrigin:
    element_id: str
    span: TextRange
    pages: tuple[int, ...]
    note_id: str | None = None


@dataclass(frozen=True, slots=True)
class EditorialBatch:
    id: int
    payload: bytes
    characters: int
    blocks: tuple[str, ...]
    notes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EditorialBatchSet:
    session_id: str
    extraction_id: str
    policy: BatchPolicy
    batches: tuple[EditorialBatch, ...]
    origins: dict[str, BatchOrigin]
    ledger: NormalizationLedger
    unresolved_unicode: dict[str, tuple[int, ...]]

    def manifest(self) -> dict:
        data = {
            "format": "fuPDF-m26.4-local-v1",
            "session_id": self.session_id,
            "extraction_id": self.extraction_id,
            "policy": asdict(self.policy),
            "batches": [{"id": b.id, "blocks": b.blocks, "notes": b.notes,
                         "sha256_utf8": sha256(b.payload).hexdigest()} for b in self.batches],
            "origins": {key: asdict(origin) for key, origin in self.origins.items()},
        }
        if self.unresolved_unicode:
            data["unresolved_unicode"] = self.unresolved_unicode
        if self.ledger.unicode_readings:
            records = [(i, asdict(r)) for i, r in sorted(self.ledger.unicode_readings.items())]
            data["unicode_recovery"] = {"count": len(records),
                                        "sha256_utf8": sha256(canonical_json(records).encode()).hexdigest()}
        return data

    def ledger_range(self, item_id: str, start: int, end: int) -> TextRange:
        """Translate item-relative Python offsets to the existing ledger unit."""
        span = self.origins[item_id].span
        if not 0 <= start <= end <= span.end - span.start:
            raise ValueError("Range outside the transmitted text")
        return TextRange(span.unit, span.start + start, span.start + end)


@dataclass(frozen=True, slots=True)
class _Entry:
    id: str
    origin: BatchOrigin
    encoded: bytes
    refs: tuple[str, ...] = ()
    role: str = "note"
    source_range: tuple[int, int] | None = None
    unresolved_unicode: tuple[int, ...] = ()

    @property
    def characters(self) -> int:
        return self.origin.span.end - self.origin.span.start


@dataclass(frozen=True, slots=True)
class _Reading:
    element: EditorialElement
    id: str
    text: str
    unit: str
    offset: int
    lanes: tuple[tuple[int, int, int], ...]
    references: tuple[tuple[int, int, str], ...] = ()
    source_copies: tuple[tuple[int, int, int], ...] = ()
    source_anchor: int | None = None
    # Each tuple binds a one-slot source to the complete projected span.
    unicode_spans: tuple[tuple[int, int, int], ...] = ()
    atomic: tuple[tuple[int, int], ...] = ()

    def projected_offset(self, offset: int) -> int:
        return offset + sum(b-a-1 for old, a, b in self.unicode_spans if old < offset)

    def original_offset(self, offset: int) -> int:
        if self.source_anchor is None:
            return offset
        return self.source_anchor + offset - sum(max(0, min(offset, b) - a - 1)
                                                   for _, a, b in self.unicode_spans)

    def entry(self, start: int, end: int, part: int = 1, *, fragment: bool = False) -> _Entry:
        key = self.id if part == 1 else f"{self.id}.{part}"
        pages = tuple(dict.fromkeys(page for page, a, b in self.lanes if a < end and start < b))
        refs = tuple(dict.fromkeys(n for a, b, n in self.references if start <= a and b <= end))
        role = self.element.role
        note_id = self.element.note_intervals[0].note_id if role == "note" else None
        data = {"id": key}
        if role != "note":
            data["type"] = role
        data.update(pages=pages, text=self.text[start:end])
        if refs:
            data["refs"] = refs
        if note_id is not None and self.element.incomplete:
            data["partial"] = True
        if fragment and note_id is not None:
            data["fragment"] = True
        origin = BatchOrigin(self.element.id, TextRange(self.unit, self.offset+start, self.offset+end), pages, note_id)
        source_range = None
        if role != "note":
            ranges = [(max(a,start)-a+old,min(b,end)-a+old) for a,b,old in self.source_copies
                      if a<end and start<b]
            source_range = (ranges[0][0],ranges[-1][1]) if ranges else (self.offset+start,self.offset+end)
            source_range = tuple(self.original_offset(p) for p in source_range)
        unknown = tuple(m.start() for m in re.finditer("\ufffd",data["text"])) if "\ufffd" in data["text"] else ()
        return _Entry(key, origin, canonical_json(data).encode("utf-8"), refs, role, source_range,unknown)


@dataclass(slots=True)
class _Draft:
    blocks: list[_Entry] = field(default_factory=list)
    notes: dict[str, _Entry] = field(default_factory=dict)
    characters: int = 0
    size: int = _BLOCKS_BYTES

    def cost(self, blocks: tuple[_Entry, ...], notes: tuple[_Entry, ...]) -> tuple[int, int]:
        chars = self.characters + sum(e.characters for e in (*blocks, *notes))
        size = self.size + sum(len(e.encoded) + 1 for e in (*blocks, *notes))
        if blocks and not self.blocks:
            size -= 1
        if notes and not self.notes:
            size += _NOTES_BYTES - 1
        return chars, size

    def fits(self, policy: BatchPolicy, blocks: tuple[_Entry, ...] = (),
             notes: tuple[_Entry, ...] = ()) -> bool:
        chars, size = self.cost(blocks, notes)
        return size <= policy.max_bytes and chars <= policy.characters

    def add(self, blocks: tuple[_Entry, ...] = (), notes: tuple[_Entry, ...] = ()) -> None:
        self.characters, self.size = self.cost(blocks, notes)
        self.blocks.extend(blocks)
        self.notes.update((e.id, e) for e in notes)

    def finish(self, identity: int) -> EditorialBatch:
        payload = b'{"blocks":[' + b','.join(b.encoded for b in self.blocks) + b']'
        if self.notes:
            payload += b',"notes":[' + b','.join(n.encoded for n in self.notes.values()) + b']'
        return EditorialBatch(identity, payload + b'}', self.characters,
                              tuple(b.id for b in self.blocks), tuple(self.notes))


def _note_readings(classified: EditorialClassification, notes: list[EditorialElement]) -> tuple[
    NormalizationLedger, dict[str, tuple[str, tuple[tuple[int, int, int], ...]]],
]:
    """Copy only B1-owned text, replacing M26.3 inter-line LF with traced spaces."""
    source = classified.source
    if not notes:
        return source.ledger, {}
    # Extend a local branch using the actual native root units. The reconstruction
    # and its ledger stay intact. A second consumer must partition each root.
    ledger = copy(source.ledger)
    ledger.units = ledger.units.copy()
    ledger.operations = ledger.operations.copy()
    ledger.stages = ledger.stages.copy()
    stage, sink = "m26:note-reading", "m26:note-reading:residual"
    pages = {owned.source.page for e in notes for owned in e.note_intervals}
    ledger.unit(sink, "note_reading_unselected", "")
    ledger.stage(stage, "m26.note_reading", inputs=tuple(f"page:{p}:native" for p in sorted(pages)),
                 outputs=(sink, *(e.id for e in notes)))
    skipped = _Writer(ledger, stage, sink)
    for owned in source.projection.intervals:
        r = owned.source
        if r.page in pages and owned.note_id is None:
            skipped.remove(f"page:{r.page}:native", r.start, r.end, "outside_owned_notes", excluded=True)

    readings = {}
    for element in notes:
        writer = _Writer(ledger, stage, element.id)
        previous = None
        parts, lanes = [], []
        for owned in element.note_intervals:
            r = owned.source
            root = f"page:{r.page}:native"
            if previous is not None:
                writer.insert(" ", "note_layout_separator", (previous, TextRange(root, r.start, r.start)))
                parts.append(" ")
            lanes.append((r.page, writer.cursor, writer.cursor + r.end-r.start))
            writer.copy(root, r.start, r.end, "owned_note_text")
            parts.append(ledger.sources[r.page].text[r.start:r.end])
            previous = TextRange(root, r.end, r.end)
        text = "".join(parts)
        ledger.unit(element.id, "editorial_note_reading", text)
        readings[element.id] = (text, tuple(lanes))
    return ledger, readings


def _boundaries(text: str) -> tuple[list[int], list[int], list[int]]:
    from PySide6.QtCore import QTextBoundaryFinder

    # Qt boundary positions index UTF-16. Payload and ledger offsets index Python text.
    surrogate_ends = []
    for i, char in enumerate(text, 1):
        if ord(char) > 0xFFFF:
            surrogate_ends.append(i + len(surrogate_ends) + 1)
    result = []
    for kind in (QTextBoundaryFinder.Grapheme, QTextBoundaryFinder.Word, QTextBoundaryFinder.Sentence):
        finder = QTextBoundaryFinder(kind, text)
        boundaries = []
        while (offset := finder.toNextBoundary()) >= 0:
            boundaries.append(offset - bisect_right(surrogate_ends, offset))
        result.append(boundaries)
    return result[0], result[1], result[2]


def _safe_boundaries(reading: _Reading) -> tuple[list[int], list[int], list[int]]:
    graphemes, words, sentences = _boundaries(reading.text)
    # Keep a usable marker together. Word/sentence candidates must themselves
    # be safe grapheme boundaries according to the same Unicode version.
    blocked = set()
    for a, b, _ in reading.references:
        blocked.update(range(a + 1, b))
    for a, b in reading.atomic:
        blocked.update(range(a + 1, b))
    graphemes = [p for p in graphemes if p not in blocked]
    safe = set(graphemes)
    return graphemes, [p for p in words if p in safe], [p for p in sentences if p in safe]


def _pieces(reading: _Reading, whole: _Entry, characters: int, max_bytes: int,
            leads: dict[str, _Entry], lead_limit: int | None = None) -> list[_Entry]:
    text = reading.text
    is_note = whole.role == "note"
    overhead = _BLOCKS_BYTES + (_NOTES_BYTES if is_note else 0)

    def fits(entry: _Entry, part: int) -> bool:
        if is_note:
            limit = lead_limit if part == 1 and lead_limit is not None else max_bytes-overhead
            return len(entry.encoded) <= limit
        size = len(entry.encoded) + overhead
        if entry.refs:
            size += _NOTES_BYTES-1 + sum(len(leads[n].encoded)+1 for n in entry.refs)
        return size <= max_bytes

    if (is_note or len(text) <= characters) and fits(whole, 1):
        return [whole]
    graphemes, words, sentences = _safe_boundaries(reading)
    pieces = []
    start = 0
    visible = re.compile(r"\S")
    last_visible = len(text.rstrip()) - 1
    while start < len(text):
        first = bisect_right(graphemes, start)
        first_visible = visible.search(text, start).start()
        # If a single indivisible cluster/marker exceeds the character target,
        # or a whitespace run must stay with its neighbor, allow that unit only
        # when it fits the hard byte budget.
        minimum = bisect_right(graphemes, first_visible) + 1
        upper = len(graphemes) if is_note else max(minimum, bisect_right(graphemes, start+characters))
        lo, hi = first, upper
        part = len(pieces) + 1
        while lo < hi:
            mid = (lo + hi) // 2
            candidate = reading.entry(start, graphemes[mid], part, fragment=is_note)
            if fits(candidate, part):
                lo = mid + 1
            else:
                hi = mid
        if lo < minimum:
            raise ValueError(f"An indivisible editorial span and its notes exceed the payload byte limit: {reading.id}")
        end = graphemes[lo - 1]
        if end < len(text):
            # Prefer a reasonably full sentence, then a word. A suffix made
            # only of whitespace stays with the visible text when possible.
            minimum = start + (end-start)//2
            for preferred in (sentences, words):
                index = bisect_right(preferred, end) - 1
                if index >= 0 and max(minimum, first_visible) < preferred[index] <= last_visible:
                    end = preferred[index]
                    break
            if end > last_visible:
                if fits(reading.entry(start, len(text), part, fragment=is_note), part):
                    end = len(text)
                else:
                    end = graphemes[bisect_right(graphemes, last_visible) - 1]
                    if end <= first_visible:
                        raise ValueError(f"Whitespace cannot fit with adjacent editorial text: {reading.id}")
        pieces.append(reading.entry(start, end, part, fragment=is_note))
        start = end
    return pieces


def _note_limits(body: list[tuple[_Reading, _Entry]], notes: dict[str, tuple[_Reading, _Entry]],
                 max_bytes: int) -> dict[str, int]:
    """Reserve a stable lead size only where a complete note cannot fit with its marker."""
    per_note = max_bytes - _BLOCKS_BYTES - _NOTES_BYTES
    limits = {key: per_note for key in notes}
    for reading, whole in body:
        if not whole.refs or (_BLOCKS_BYTES + _NOTES_BYTES - 1 + len(whole.encoded)
                              + sum(len(notes[n][1].encoded)+1 for n in whole.refs) <= max_bytes):
            continue
        graphemes, _, _ = _safe_boundaries(reading)
        anchors = {(graphemes[i-1] if (i := bisect_right(graphemes,a)) else 0,
                    graphemes[bisect_left(graphemes,b)]) for a,b,_ in reading.references}
        for start, end in sorted(anchors):
            block = reading.entry(start, end, len(graphemes))
            available = per_note-len(block.encoded)-len(block.refs)+1
            sizes = {n: min(limits[n],len(notes[n][1].encoded)) for n in block.refs}
            if sum(sizes.values()) <= available:
                continue
            minimum = {}
            for n in block.refs:
                note, whole_note = notes[n]
                boundaries, _, _ = _safe_boundaries(note)
                first_text = re.search(r"\S",note.text).start()
                stop = boundaries[bisect_right(boundaries,first_text)]
                minimum[n] = min(len(whole_note.encoded),len(note.entry(0,stop,fragment=True).encoded))
            spare = available-sum(minimum.values())
            if spare < 0:
                raise ValueError(f"An indivisible marker and its note fragments exceed the payload byte limit: {reading.id}")
            # Give context and note text room where possible. Small complete notes
            # keep their full space, and the largest notes absorb the reduction.
            spare = max(0, spare-min(spare//2, len(block.encoded)))
            for index,n in enumerate(sorted(sizes, key=lambda n: (sizes[n]-minimum[n],n))):
                extra = min(max(0,sizes[n]-minimum[n]),spare//(len(sizes)-index))
                limits[n] = min(limits[n], minimum[n]+extra)
                spare -= extra
    return limits


def _native_spans(element: EditorialElement, start: int, end: int) -> Iterator[tuple[int, int, int]]:
    for c in element.provenance.contributions:
        if c.output.start < end and start < c.output.end:
            for n in c.native:
                a, b = n.start, n.end
                if b-a == c.output.end-c.output.start:
                    a += max(start-c.output.start, 0)
                    b -= max(c.output.end-end, 0)
                yield n.page, a, b


def _unicode_sites(reading: _Reading, recovery: dict[int, tuple[UnicodeReading, ...]],
                   offsets: dict[int, tuple[int, ...]]) -> dict[int, UnicodeReading]:
    if not any(page in recovery for page, _, _ in reading.lanes):
        return {}
    if reading.element.role == "note":
        ranges = ((owned.source, a) for owned, (_, a, _) in zip(reading.element.note_intervals, reading.lanes, strict=True))
    else:
        ranges = ((n, c.output.start-reading.offset) for c in reading.element.provenance.contributions
                  if len(c.native) == 1 and not c.synthetic and not c.unresolved for n in c.native
                  if n.end-n.start == c.output.end-c.output.start)
    result = {}
    for native, into in ranges:
        page_offsets = offsets.get(native.page, ())
        for proof in recovery.get(native.page, ())[bisect_left(page_offsets, native.start):
                                                     bisect_left(page_offsets, native.end)]:
            p = into + proof.offset - native.start
            if (0 <= p < len(reading.text) and reading.text[p] == proof.source
                    and (getattr(native, "block", None) is None or
                         (native.block, native.line) == (proof.block, proof.line))):
                result[p] = proof
    return result


def _project_unicode(ledger: NormalizationLedger, readings: list[_Reading],
                     recovery: dict[int, tuple[UnicodeReading, ...]]) -> tuple[NormalizationLedger, list[_Reading]]:
    if not recovery:
        return ledger, readings
    offsets = {page: tuple(row.offset for row in values) for page, values in recovery.items()}
    sites = {r.id: found for r in readings if (found := _unicode_sites(r, recovery, offsets))}
    if not sites:
        return ledger, readings
    ledger = copy(ledger)
    for name in ("units", "stages", "operations", "unicode_readings"):
        setattr(ledger, name, getattr(ledger, name).copy())
    stage, sink = "m27:unicode-reading", "m27:unicode-reading:unused"
    by_unit = defaultdict(list)
    for reading in readings:
        if reading.id in sites:
            by_unit[reading.unit].append(reading)
    ledger.unit(sink, "reading_slice_complement", "")
    ledger.stage(stage, "m27.unicode_reading", inputs=tuple(by_unit),
                 outputs=(sink, *(f"{stage}:{identity}" for identity in sites)))
    skipped = _Writer(ledger, stage, sink)
    result = {}
    for unit, items in by_unit.items():
        end = 0
        for reading in sorted(items, key=lambda r: r.offset):
            start = reading.offset
            skipped.remove(unit, end, start, "outside_unicode_view", excluded=True)
            identity = f"{stage}:{reading.id}"
            writer = _Writer(ledger, stage, identity)
            pieces, spans = [], []
            cursor = 0
            for offset, proof in sorted(sites[reading.id].items()):
                writer.copy(unit, start+cursor, start+offset)
                a, b = writer.cursor, writer.cursor + len(proof.text)
                ledger.emit(stage, UNICODE_READING, (TextRange(unit, start+offset, start+offset+1),),
                            TextRange(identity, a, b), "replace", generated=proof.text)
                ledger.unicode_readings[len(ledger.operations)] = proof
                writer.cursor = b
                pieces.extend((reading.text[cursor:offset], proof.text))
                spans.append((offset, a, b))
                cursor = offset+1
            end = start+len(reading.text)
            writer.copy(unit, start+cursor, end)
            pieces.append(reading.text[cursor:])
            text = "".join(pieces)
            ledger.unit(identity, "editorial_unicode_reading", text)
            projected = replace(reading, text=text, unit=identity, offset=0,
                                source_anchor=start, unicode_spans=tuple(spans),
                                atomic=tuple((a,b) for _,a,b in spans if b-a > 1))
            map_offset = projected.projected_offset
            result[reading.id] = replace(projected,
                                         lanes=tuple((p,map_offset(a),map_offset(b)) for p,a,b in reading.lanes),
                                         references=tuple((map_offset(a),map_offset(b),n) for a,b,n in reading.references))
        skipped.remove(unit, end, ledger.units[unit].length, "outside_unicode_view", excluded=True)
    return ledger, [result.get(r.id, r) for r in readings]


def _normalized_readings(ledger: NormalizationLedger, readings: list[_Reading],
                         uncertain: dict[int, list[tuple[int, int]]],
                         recovery: dict[int, tuple[UnicodeReading, ...]], timing: dict | None) -> tuple[
    NormalizationLedger, list[_Reading],
]:
    original = readings
    started = perf_counter()
    ledger, readings = _project_unicode(ledger, original, recovery)
    if timing is not None:
        timing["projection"] = (perf_counter()-started)*1000
    normalizer = EditorialNormalizer(ledger)
    changed = {}
    for raw, reading in zip(original, readings, strict=True):
        start,end = raw.offset,raw.offset+len(raw.text)
        protected = [(a,b) for a,b,_ in raw.references]
        if reading.element.role == "note":
            separators = [(b,c) for (_,_,b),(_,c,_) in zip(raw.lanes,raw.lanes[1:]) if b<c]
        else:
            separators = []
            for c in reading.element.provenance.contributions:
                if c.output.start>=end or start>=c.output.end:
                    continue
                if c.synthetic:
                    separators.append((max(c.output.start,start)-start,min(c.output.end,end)-start))
                for n in c.native:
                    for a,b in uncertain.get(n.page,()):
                        if a<n.end and n.start<b:
                            delta = c.output.start-n.start-start
                            protected.append((delta+max(a,n.start),delta+min(b,n.end)))
        if reading.unicode_spans:
            map_offset = reading.projected_offset
            separators = [(map_offset(a),map_offset(b)) for a,b in separators]
            protected = [(map_offset(a),map_offset(b)) for a,b in protected]
            protected.extend((a,b) for _,a,b in reading.unicode_spans)
        span = TextRange(reading.unit,reading.offset,reading.offset+len(reading.text))
        edits = normalizer.edits(reading.text,span,tuple(separators),tuple(protected))
        if edits.removed:
            changed[reading.id] = (reading.text,edits)
    ledger,normalized = record_readings(ledger,changed)
    result = []
    for reading in readings:
        if reading.id in changed:
            _,edits = changed[reading.id]
            cuts = {p for _,a,b in reading.lanes for p in (a,b)}
            cuts.update(p for a,b,_ in reading.references for p in (a,b))
            boundaries = {p:edits.map_offset(p) for p in cuts}
            lanes = tuple((page,boundaries[a],boundaries[b]) for page,a,b in reading.lanes
                          if boundaries[a]<boundaries[b])
            refs = tuple((boundaries[a],boundaries[b],n) for a,b,n in reading.references)
            reading = replace(reading,text=normalized[reading.id],unit=f"m26:payload-reading:{reading.id}",offset=0,
                              lanes=lanes,references=refs,source_copies=edits.copies(len(reading.text)),
                              atomic=tuple((edits.map_offset(a),edits.map_offset(b)) for a,b in reading.atomic))
        result.append(reading)
    return ledger,result


def build_editorial_batches(classified: EditorialClassification, extraction_id: str,
                            policy: BatchPolicy = BatchPolicy(), *,
                            session_id: str | None = None, pages: range | None = None,
                            unicode_readings: dict[int, tuple[UnicodeReading, ...]] | None = None,
                            unicode_timing: dict | None = None) -> EditorialBatchSet:
    if not extraction_id or session_id == "":
        raise ValueError("Missing local session or extraction identity")
    note_elements = [e for e in classified.elements if e.role == "note"]
    ledger, readings = _note_readings(classified, note_elements)
    note_ids, note_readings = {}, []
    for index, element in enumerate(note_elements, 1):
        text, lanes = readings[element.id]
        if text.strip():
            reading = _Reading(element, f"n{index}", text, element.id, 0, lanes)
            note_ids[element.note_intervals[0].note_id] = reading.id
            note_readings.append(reading)

    references = defaultdict(list)
    for ref in classified.source.references:
        if ref.usable:
            if ref.original.target_note_id not in note_ids:
                raise ValueError("A usable editorial reference has no readable note")
            loc, = ref.locations
            references[loc.paragraph_id].append((loc.start, loc.end, note_ids[ref.original.target_note_id]))

    uncertain = defaultdict(list)
    for unresolved in classified.source.projection.uncertain:
        r = unresolved.source
        uncertain[r.page].append((r.start, r.end))
    body_readings = []
    next_id = 0
    placed_references = 0
    for element in classified.elements:
        if element.role == "note":
            continue
        next_id += 1
        start, end = element.output_range
        para = element.paragraph
        refs = tuple((a-start, b-start, n) for a,b,n in sorted(references.get(para.id, ())) if start <= a and b <= end)
        if (not policy.include_accessories and element.role in _ACCESSORY and not refs
                and not any(a < right and left < b for page, a, b in _native_spans(element, start, end)
                            for left, right in uncertain.get(page, ()))):
            continue
        lanes = tuple((p.source.page, max(p.paragraph_start, start)-start,
                       min(p.paragraph_end, end)-start)
                      for p in para.portions if p.paragraph_start < end and start < p.paragraph_end)
        text = classified.text(element)
        if text.strip():
            placed_references += len(refs)
            reading = _Reading(element, f"b{next_id}", text, element.provenance.unit, start, lanes, refs)
            body_readings.append(reading)
    if placed_references != sum(map(len,references.values())):
        raise ValueError("A usable editorial reference crosses editorial views or has no readable block")

    ledger,prepared = _normalized_readings(ledger,[*note_readings,*body_readings],uncertain,unicode_readings or {},
                                          unicode_timing)
    normalized_notes = prepared[:len(note_readings)]
    normalized_body = prepared[len(note_readings):]
    if pages is not None:
        # Select whole readings before packing, including notes whose
        # references are retained but whose physical pages are outside.
        selected_body = {r.id for r in body_readings if any(page in pages for page, _, _ in r.lanes)}
        normalized_body = [r for r in normalized_body if r.id in selected_body]
        linked = {note for r in normalized_body for _, _, note in r.references}
        selected_notes = {r.id for r in note_readings if any(page in pages for page, _, _ in r.lanes)}
        normalized_notes = [r for r in normalized_notes if r.id in linked or r.id in selected_notes]
    note_units = {r.id:(r,r.entry(0,len(r.text))) for r in normalized_notes}
    body_units = [(r,r.entry(0,len(r.text))) for r in normalized_body]
    limits = _note_limits(body_units, note_units, policy.max_bytes)
    notes = {entry.id: entry for key,(reading,whole) in note_units.items()
             for entry in _pieces(reading, whole, policy.characters, policy.max_bytes, {}, limits[key])}
    blocks = [entry for reading,whole in body_units
              for entry in _pieces(reading, whole, policy.characters, policy.max_bytes, notes)]

    drafts = _pack(blocks, notes, policy)
    _place_remaining_notes(drafts, notes, note_elements, classified, policy)
    origins = {e.id: e.origin for e in (*blocks, *notes.values())}
    unresolved = {e.id:e.unresolved_unicode for e in (*blocks,*notes.values()) if e.unresolved_unicode}
    return EditorialBatchSet(session_id if session_id is not None else extraction_id, extraction_id,
                             policy, tuple(d.finish(i) for i,d in enumerate(drafts, 1)), origins, ledger, unresolved)


def _pack(blocks: list[_Entry], notes: dict[str, _Entry], policy: BatchPolicy) -> list[_Draft]:
    """M24-style greedy packing with exact serialized costs and note unions."""
    drafts = []
    current = _Draft()
    empty = _Draft()

    def needed(draft: _Draft, group: tuple[_Entry, ...]) -> tuple[_Entry, ...]:
        return tuple(notes[n] for n in dict.fromkeys(n for b in group for n in b.refs) if n not in draft.notes)

    for i, block in enumerate(blocks):
        group = (block,)
        prospective = group + tuple(blocks[i+1:i+2]) if block.role == "heading" else group
        if not empty.fits(policy, prospective, needed(empty, prospective)):
            prospective = group
        if current.blocks and not current.fits(policy, prospective, needed(current, prospective)):
            drafts.append(current)
            current = _Draft()
        pertinent = needed(current, group)
        _, size = current.cost(group, pertinent)
        if size > policy.max_bytes:
            raise ValueError(f"An indivisible editorial span and its notes exceed the payload byte limit: {block.id}")
        current.add(group, pertinent)
    if current.blocks:
        drafts.append(current)
    return drafts


def _place_remaining_notes(drafts: list[_Draft], notes: dict[str, _Entry], elements: list[EditorialElement],
                           classified: EditorialClassification, policy: BatchPolicy) -> None:
    by_element = {e.id: e for e in elements}
    body = {e.id: e for e in classified.elements if e.paragraph is not None}
    present = {n for draft in drafts for n in draft.notes}
    locally_referenced = {n for draft in drafts for block in draft.blocks for n in block.refs}
    by_page = defaultdict(list)
    for i, draft in enumerate(drafts):
        for block in draft.blocks:
            start,end = block.source_range
            for page, a, b in _native_spans(body[block.origin.element_id], start, end):
                by_page[page].append((i, a, b))
    dedicated = _Draft()
    for note in notes.values():
        if note.id in present:
            continue
        element = by_element[note.origin.element_id]
        if note.id not in locally_referenced and "." not in note.id:
            overlap = defaultdict(set)
            distance = {}
            for owned in element.note_intervals:
                r = owned.source
                if r.page not in note.origin.pages:
                    continue
                for index, start, end in by_page[r.page]:
                    overlap[index].add(r.page)
                    gap = max(r.start-end, start-r.end, 0)
                    distance[index] = min(distance.get(index, gap), gap)
            order = sorted(overlap, key=lambda i: (-len(overlap[i]), distance[i], i))
            match = next((i for i in order if drafts[i].fits(policy, notes=(note,))), None)
            if match is not None:
                drafts[match].add(notes=(note,))
                continue
        if dedicated.notes and not dedicated.fits(policy, notes=(note,)):
            drafts.append(dedicated)
            dedicated = _Draft()
        dedicated.add(notes=(note,))
    if dedicated.notes:
        drafts.append(dedicated)
