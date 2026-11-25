"""Destination-independent document contract; diagnostic schema version 1.

Text lives once in M24 Paragraph objects. Their portions refer ONLY to the
normalized page JSON, never implicitly to PDF glyphs. All text offsets are
Unicode character [start, end); reference offsets are insertion boundaries.
Missing attributes are unknown, not false. Evidence expresses origin, not a
statistical confidence score. Native geometry uses canonical unrotated points.
"""

from dataclasses import asdict, dataclass
from enum import StrEnum
import json

from .geometry import PdfQuad
from .text_batching import Paragraph, SourceRange

SCHEMA_VERSION = 1


class Evidence(StrEnum):
    EXPLICIT = "explicit"
    DETERMINISTIC = "deterministic"
    UNRESOLVED = "unresolved"


class LinkState(StrEnum):
    CONFIRMED = "confirmed"
    UNCERTAIN = "uncertain"
    UNRESOLVED = "unresolved"


class BlockKind(StrEnum):
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    SECTION = "section"
    LIST = "list"
    LIST_ITEM = "list_item"
    UNCLASSIFIED = "unclassified"


class NoteKind(StrEnum):
    FOOTNOTE = "footnote"
    ENDNOTE = "endnote"


@dataclass(frozen=True, slots=True)
class Attribute:
    """Named fact: absent/unresolved is unknown; explicit False/None is known.

    E.g. bold/italic booleans, baseline normal/superscript/subscript, link URL
    or explicit None (no link), font name/size. No arbitrary rich-text markup.
    """
    name: str
    value: str | bool | int | float | None = None
    evidence: Evidence = Evidence.UNRESOLVED

    def __post_init__(self) -> None:
        if not self.name or self.evidence == Evidence.UNRESOLVED and self.value is not None:
            raise ValueError("Invalid attribute fact")


@dataclass(frozen=True, slots=True)
class TextRun:
    start: int
    end: int
    attributes: tuple[Attribute, ...] = ()


@dataclass(frozen=True, slots=True)
class NativeReference:
    page: int
    # Character indices require a future declared native extraction contract.
    character_range: tuple[int, int] | None = None
    quads: tuple[PdfQuad, ...] = ()
    text_source: str | None = None


@dataclass(frozen=True, slots=True)
class Transformation:
    """Future normalization ledger, not reconstructed from normalized text.

    kind can record dehyphenation, line flattening or boundary-space removal.
    Result offsets belong to this block's text; native inputs may be unresolved.
    """
    kind: str
    result_start: int
    result_end: int
    native_inputs: tuple[NativeReference, ...] = ()


@dataclass(frozen=True, slots=True)
class Provenance:
    native_state: LinkState = LinkState.UNRESOLVED
    native: tuple[NativeReference, ...] = ()
    # None = not recorded; () = recorded, no transformations.
    transformations: tuple[Transformation, ...] | None = None


@dataclass(frozen=True, slots=True)
class PhysicalPage:
    number: int
    normalized_characters: int
    # M24 minimal JSON has no dimensions; do not infer them.
    width: float | None = None
    height: float | None = None


@dataclass(frozen=True, slots=True)
class Block:
    id: str
    kind: BlockKind
    content: Paragraph | None = None
    children: tuple[str, ...] = ()
    classification: Evidence = Evidence.UNRESOLVED
    runs: tuple[TextRun, ...] = ()
    provenance: Provenance = Provenance()


@dataclass(frozen=True, slots=True)
class Note:
    id: str
    kind: NoteKind
    label: str | None
    content: tuple[str, ...]
    # None means document scope, otherwise a section block ID, not a page.
    section_id: str | None = None
    evidence: Evidence = Evidence.UNRESOLVED


@dataclass(frozen=True, slots=True)
class NoteReference:
    id: str
    block_id: str
    offset: int
    note_id: str | None = None
    state: LinkState = LinkState.UNRESOLVED
    label: str | None = None


@dataclass(frozen=True, slots=True)
class DocumentIR:
    id: str
    pages: tuple[PhysicalPage, ...]
    blocks: tuple[Block, ...]
    # Logical body order, independent of storage order and source-page order.
    # Note paragraphs are stored in blocks but ordered only by Note.content.
    reading_order: tuple[str, ...]
    notes: tuple[Note, ...] = ()
    references: tuple[NoteReference, ...] = ()
    metadata: tuple[Attribute, ...] = ()
    omitted_whitespace: tuple[SourceRange, ...] = ()

    def __post_init__(self) -> None:
        validate_document(self)


def validate_document(document: DocumentIR) -> None:
    """Reject dangling/contradictory structure without guessing missing links."""
    blocks = {block.id: block for block in document.blocks}
    notes = {note.id: note for note in document.notes}
    ids = [document.id, *[b.id for b in document.blocks], *[n.id for n in document.notes],
           *[r.id for r in document.references]]
    if any(not item for item in ids) or len(set(ids)) != len(ids):
        raise ValueError("Duplicate or empty IR ID")
    if any(p.number != i or p.normalized_characters < 0 for i, p in enumerate(document.pages, 1)):
        raise ValueError("Invalid physical pages")
    if len(set(document.reading_order)) != len(document.reading_order) or any(
            item not in blocks for item in document.reading_order):
        raise ValueError("Invalid reading order")
    parents: dict[str, str] = {}
    for block in document.blocks:
        for child in block.children:
            if child not in blocks or child in parents:
                raise ValueError("Invalid structural child")
            parents[child] = block.id
        length = len(block.content.text) if block.content else 0
        if block.content:
            cursor = 0
            synthetic = []
            for portion in block.content.portions:
                if portion.paragraph_start == cursor + 1 and block.content.text[cursor:cursor + 1] == " ":
                    synthetic.append(cursor)
                    cursor += 1
                source = portion.source
                if (not 1 <= source.page <= len(document.pages)
                        or not 0 <= source.start < source.end <= document.pages[source.page - 1].normalized_characters
                        or portion.paragraph_start != cursor
                        or portion.paragraph_end - cursor != source.end - source.start):
                    raise ValueError("Invalid normalized provenance")
                cursor = portion.paragraph_end
            # Synthetic fixtures may have no source mapping at all.
            if block.content.portions and (cursor != length or tuple(synthetic) != block.content.separators):
                raise ValueError("Incomplete normalized provenance")
        end = 0
        for run in block.runs:
            if not end <= run.start < run.end <= length or len({a.name for a in run.attributes}) != len(run.attributes):
                raise ValueError("Invalid text run")
            end = run.end
        provenance = block.provenance
        if ((provenance.native_state == LinkState.CONFIRMED and not provenance.native)
                or provenance.native_state == LinkState.UNRESOLVED and provenance.native):
            raise ValueError("Invalid native provenance state")
        native = list(provenance.native)
        for event in provenance.transformations or ():
            if not event.kind or not 0 <= event.result_start <= event.result_end <= length:
                raise ValueError("Invalid transformation range")
            native.extend(event.native_inputs)
        for ref in native:
            if (not 1 <= ref.page <= len(document.pages)
                    or ref.character_range is not None and (
                        not ref.text_source or not 0 <= ref.character_range[0] < ref.character_range[1])):
                raise ValueError("Invalid native reference")
    for block in document.blocks:
        seen = set()
        item = block.id
        while item in parents:
            if item in seen:
                raise ValueError("Cyclic structure")
            seen.add(item)
            item = parents[item]
    note_blocks = set()
    for note in document.notes:
        if (not note.content or len(set(note.content)) != len(note.content)
                or any(item not in blocks or blocks[item].content is None for item in note.content)
                or note.section_id is not None and (
                    note.section_id not in blocks or blocks[note.section_id].kind != BlockKind.SECTION)):
            raise ValueError("Invalid note content or scope")
        if note_blocks.intersection(note.content) or set(note.content).intersection(document.reading_order):
            raise ValueError("Note content duplicated in body or another note")
        note_blocks.update(note.content)
    for ref in document.references:
        block = blocks.get(ref.block_id)
        if (block is None or block.content is None or not 0 <= ref.offset <= len(block.content.text)
                or ref.note_id is not None and ref.note_id not in notes
                or ref.state == LinkState.CONFIRMED and ref.note_id is None
                or ref.state == LinkState.UNRESOLVED and ref.note_id is not None):
            raise ValueError("Invalid note reference")


def diagnostic_json(document: DocumentIR) -> str:
    """Versioned diagnostics, not a public interchange or persistence promise."""
    validate_document(document)
    return json.dumps({"schema_version": SCHEMA_VERSION, **asdict(document)},
                      ensure_ascii=False, allow_nan=False, indent=2, sort_keys=True) + "\n"
