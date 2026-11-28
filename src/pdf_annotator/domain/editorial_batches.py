"""Offline M26.4 payloads and their separate, local ledger binding."""

from bisect import bisect_right
from collections import defaultdict
from copy import copy
from dataclasses import asdict, dataclass, field
from hashlib import sha256
import re
from typing import Iterator

from .editorial_classification import EditorialClassification, EditorialElement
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

    def manifest(self) -> dict:
        return {
            "format": "fuPDF-m26.4-local-v1",
            "session_id": self.session_id,
            "extraction_id": self.extraction_id,
            "policy": asdict(self.policy),
            "batches": [{"id": b.id, "blocks": b.blocks, "notes": b.notes,
                         "sha256_utf8": sha256(b.payload).hexdigest()} for b in self.batches],
            "origins": {key: asdict(origin) for key, origin in self.origins.items()},
        }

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

    @property
    def characters(self) -> int:
        return self.origin.span.end - self.origin.span.start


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


def _pieces(element: EditorialElement, identity: str, text: str, unit: str, offset: int,
            lanes: tuple[tuple[int, int, int], ...], references: tuple[tuple[int, int, str], ...],
            policy: BatchPolicy) -> list[_Entry]:
    if not text.strip():
        return []
    is_note = element.role == "note"
    note_id = element.note_intervals[0].note_id if is_note else None
    overhead = _BLOCKS_BYTES + (_NOTES_BYTES if is_note else 0)

    def entry(start: int, end: int, part: int) -> _Entry:
        key = identity if part == 1 else f"{identity}.{part}"
        pages = tuple(dict.fromkeys(page for page, a, b in lanes if a < end and start < b))
        refs = tuple(dict.fromkeys(n for a, b, n in references if start <= a and b <= end))
        data = {"id": key}
        if not is_note:
            data["type"] = element.role
        data.update(pages=pages, text=text[start:end])
        if refs:
            data["refs"] = refs
        if element.incomplete and is_note:
            data["partial"] = True
        origin = BatchOrigin(element.id, TextRange(unit, offset + start, offset + end), pages, note_id)
        return _Entry(key, origin, canonical_json(data).encode("utf-8"), refs, element.role)

    if len(text) <= policy.characters:
        whole = entry(0, len(text), 1)
        if len(whole.encoded) + overhead <= policy.max_bytes:
            return [whole]
    graphemes, words, sentences = _boundaries(text)
    # Keep a usable marker together. Word/sentence candidates must themselves
    # be safe grapheme boundaries according to the same Unicode version.
    blocked = set()
    for a, b, _ in references:
        blocked.update(range(a + 1, b))
    graphemes = [p for p in graphemes if p not in blocked]
    safe = set(graphemes)
    words = [p for p in words if p in safe]
    sentences = [p for p in sentences if p in safe]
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
        upper = max(minimum, bisect_right(graphemes, start + policy.characters))
        lo, hi = first, upper
        part = len(pieces) + 1
        while lo < hi:
            mid = (lo + hi) // 2
            candidate = entry(start, graphemes[mid], part)
            if len(candidate.encoded) + overhead <= policy.max_bytes:
                lo = mid + 1
            else:
                hi = mid
        if lo < minimum:
            raise ValueError(f"An indivisible editorial span exceeds the payload byte limit: {identity}")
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
                if len(entry(start, len(text), part).encoded) + overhead <= policy.max_bytes:
                    end = len(text)
                else:
                    end = graphemes[bisect_right(graphemes, last_visible) - 1]
                    if end <= first_visible:
                        raise ValueError(f"Whitespace cannot fit with adjacent editorial text: {identity}")
        pieces.append(entry(start, end, part))
        start = end
    return pieces


def _native_spans(element: EditorialElement, start: int, end: int) -> Iterator[tuple[int, int, int]]:
    for c in element.provenance.contributions:
        if c.output.start < end and start < c.output.end:
            for n in c.native:
                a, b = n.start, n.end
                if b-a == c.output.end-c.output.start:
                    a += max(start-c.output.start, 0)
                    b -= max(c.output.end-end, 0)
                yield n.page, a, b


def build_editorial_batches(classified: EditorialClassification, extraction_id: str,
                            policy: BatchPolicy = BatchPolicy(), *,
                            session_id: str | None = None) -> EditorialBatchSet:
    if not extraction_id or session_id == "":
        raise ValueError("Missing local session or extraction identity")
    note_elements = [e for e in classified.elements if e.role == "note"]
    ledger, readings = _note_readings(classified, note_elements)
    note_ids, notes = {}, {}
    for index, element in enumerate(note_elements, 1):
        text, lanes = readings[element.id]
        parts = _pieces(element, f"n{index}", text, element.id, 0, lanes, (), policy)
        if parts:
            note_ids[parts[0].origin.note_id] = parts[0].id
            notes.update((n.id, n) for n in parts)

    references = defaultdict(list)
    for ref in classified.source.references:
        if ref.usable and ref.original.target_note_id in note_ids:
            loc, = ref.locations
            references[loc.paragraph_id].append((loc.start, loc.end, note_ids[ref.original.target_note_id]))

    uncertain = defaultdict(list)
    for unresolved in classified.source.projection.uncertain:
        r = unresolved.source
        uncertain[r.page].append((r.start, r.end))
    blocks = []
    next_id = 0
    for element in classified.elements:
        if element.role == "note":
            continue
        next_id += 1
        start, end = element.output_range
        if (not policy.include_accessories and element.role in _ACCESSORY
                and not any(a < right and left < b for page, a, b in _native_spans(element, start, end)
                            for left, right in uncertain.get(page, ()))):
            continue
        para = element.paragraph
        lanes = tuple((p.source.page, max(p.paragraph_start, start)-start,
                       min(p.paragraph_end, end)-start)
                      for p in para.portions if p.paragraph_start < end and start < p.paragraph_end)
        refs = tuple((a-start, b-start, n) for a,b,n in sorted(references[para.id]) if start <= a and b <= end)
        blocks.extend(_pieces(element, f"b{next_id}", classified.text(element), element.provenance.unit,
                              start, lanes, refs, policy))

    drafts = _pack(blocks, notes, policy)
    _place_remaining_notes(drafts, notes, note_elements, classified, policy)
    origins = {e.id: e.origin for e in (*blocks, *notes.values())}
    return EditorialBatchSet(session_id if session_id is not None else extraction_id, extraction_id,
                             policy, tuple(d.finish(i) for i,d in enumerate(drafts, 1)), origins, ledger)


def _pack(blocks: list[_Entry], notes: dict[str, _Entry], policy: BatchPolicy) -> list[_Draft]:
    """M24-style greedy packing with exact serialized costs and note unions."""
    drafts = []
    current = _Draft()
    empty = _Draft()

    def attachable(draft: _Draft, block: _Entry) -> tuple[_Entry, ...]:
        attached = []
        for note_id in block.refs:
            note = notes[note_id]
            if note_id not in draft.notes and draft.fits(policy, (block,), (*attached, note)):
                attached.append(note)
        return tuple(attached)

    for i, block in enumerate(blocks):
        group = (block,)
        adjacent = blocks[i+1:i+2] if block.role == "heading" else []
        for lookahead in (group + tuple(adjacent), group) if adjacent else (group,):
            pertinent = tuple(notes[n] for n in dict.fromkeys(n for b in lookahead for n in b.refs))
            if empty.fits(policy, lookahead, pertinent):
                pending = tuple(n for n in pertinent if n.id not in current.notes)
                if current.blocks and not current.fits(policy, lookahead, pending):
                    drafts.append(current)
                    current = _Draft()
                break
        else:
            # An intact block outranks its optional colocated copy. A genuine
            # ref can point outside this batch when nothing will fit together.
            already_present = sum(n in current.notes for n in block.refs)
            if current.blocks and (not current.fits(policy, group) or
                                   len(attachable(empty, block)) > already_present + len(attachable(current, block))):
                drafts.append(current)
                current = _Draft()
        current.add(group, attachable(current, block))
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
            span = block.origin.span
            for page, a, b in _native_spans(body[block.origin.element_id], span.start, span.end):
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
