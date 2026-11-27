"""Explicit editorial wrapper reusing DocumentIR v1 and validated B2b objects."""

from dataclasses import dataclass, replace

from .document_ir import (
    Block, BlockKind, DocumentIR, Evidence, LinkState, NativeReference, Note,
    NoteKind, NoteReference, Provenance, Transformation, validate_document,
)
from .document_ir_m24 import from_m24
from .document_ir_projected_identity import ProjectedExtraction, validate_binding
from .note_evidence import Placement
from .note_projection import ProjectionDecision
from .normalization_ledger import Contribution
from .projected_reconstruction import (
    ParagraphProvenance, ProjectedReconstruction, ProjectedReference, validate_projected,
)
from .text_batching import Paragraph
from .structured_text import ExtractionIdentity


@dataclass(frozen=True, slots=True)
class BodyBinding:
    block_id: str
    original: ParagraphProvenance


@dataclass(frozen=True, slots=True)
class NoteFragment:
    start: int
    end: int
    original: Placement


@dataclass(frozen=True, slots=True)
class NoteParagraph:
    block_id: str
    first_line: int
    end_line: int
    # Indices in the original NoteCandidate.content, not invented list nesting.
    internal_list_items: tuple[int, ...]
    fragments: tuple[NoteFragment, ...]
    # LF positions in the existing M25 reading view, not native page characters.
    reading_separators: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class EditorialNote:
    note_id: str
    original: ProjectionDecision
    paragraphs: tuple[NoteParagraph, ...]
    reference_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EditorialReference:
    id: str
    original: ProjectedReference
    # None: no verified body position, hence no core NoteReference with a fake offset.
    ir_reference_id: str | None
    target_note_id: str | None
    usable: bool
    portion_indices: tuple[int, ...]
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EditorialDocumentIR:
    document: DocumentIR
    source: ProjectedReconstruction
    extraction: ProjectedExtraction
    body: tuple[BodyBinding, ...]
    notes: tuple[EditorialNote, ...]
    references: tuple[EditorialReference, ...]
    excluded: tuple[ProjectionDecision, ...]


def _native(placement: Placement, contract: str) -> NativeReference:
    if placement.native_range is None:
        raise ValueError("Admitted note fragment has no native range")
    return NativeReference(placement.page, placement.native_range, text_source=contract)


def _body_provenance(row: ParagraphProvenance) -> Provenance:
    def native(c: Contribution) -> tuple[NativeReference, ...]:
        return tuple(NativeReference(n.page, (n.start, n.end), text_source=n.text_source) for n in c.native)
    refs = tuple(dict.fromkeys(n for c in row.contributions for n in native(c)))
    unknown = any(c.unresolved for c in row.contributions)
    state = LinkState.UNCERTAIN if unknown and refs else LinkState.CONFIRMED if refs else LinkState.UNRESOLVED
    # The exact contexts and operation paths remain shared in BodyBinding.original.
    transformations = tuple(Transformation("ledger_synthetic" if c.synthetic else "ledger_composed",
        c.output.start, c.output.end, native(c)) for c in row.contributions)
    return Provenance(state, refs, transformations)


def _note_parts(document_id: str, decision: ProjectionDecision, contract: str,
                first_paragraph: int) -> tuple[Note, EditorialNote, tuple[Block, ...]]:
    note = decision.note
    starts = note.paragraph_starts
    if (not starts or starts[0] != 0 or starts != tuple(sorted(set(starts)))
            or any(type(i) is not int or not 0 <= i < len(note.content) for i in starts)
            or any(type(i) is not int or not 0 <= i < len(note.content) for i in note.internal_list_items)):
        raise ValueError("Invalid existing note paragraph/list subdivisions")
    note_id = f"{document_id}:note:{note.logical_id}"
    offsets, cursor = [], 0
    for line in note.content:
        offsets.append(cursor)
        cursor += line.native_range[1]-line.native_range[0]+1
    if cursor-1 != len(note.original_text):
        raise ValueError("Note reading view differs from original line subdivision")
    blocks, paragraphs = [], []
    for index, (a, b) in enumerate(zip(starts, (*starts[1:], len(note.content)))):
        begin = offsets[a]
        end = offsets[b]-1 if b < len(note.content) else len(note.original_text)
        text = note.original_text[begin:end]
        block_id = f"{document_id}:note-paragraph:{note.logical_id}:{index}"
        fragments = tuple(NoteFragment(offsets[i]-begin,
            offsets[i]-begin+note.content[i].native_range[1]-note.content[i].native_range[0], note.content[i])
            for i in range(a, b))
        separators = tuple(f.end for f in fragments[:-1])
        native = tuple(_native(f.original, contract) for f in fragments)
        # No M24 portions: this view indexes M25 original_text, not normalized pages.
        content = Paragraph(first_paragraph+index, text, (), ())
        blocks.append(Block(block_id, BlockKind.PARAGRAPH, content,
            classification=Evidence.DETERMINISTIC,
            provenance=Provenance(LinkState.CONFIRMED, native, None)))
        paragraphs.append(NoteParagraph(block_id, a, b,
            tuple(i for i in note.internal_list_items if a <= i < b), fragments, separators))
    label = note.original_text[slice(*note.label_placement.line_range)]
    core = Note(note_id, NoteKind(note.proposed_type), label, tuple(b.id for b in blocks),
                evidence=Evidence.DETERMINISTIC)
    return core, EditorialNote(note_id, decision, tuple(paragraphs), ()), tuple(blocks)


def _reference(document_id: str, original: ProjectedReference, source: ProjectedReconstruction,
               note_ids: dict[str, str]) -> tuple[EditorialReference, NoteReference | None]:
    semantic, reasons = original.original, set(original.reasons)
    r = semantic.reference
    identity = f"{document_id}:reference:{r.id}"
    mapped = original.status == "mapped" and len(original.locations) == 1
    if not mapped:
        reasons.add("verified_body_position_missing")
    target = semantic.target_note_id
    decision = next((d for d in source.projection.decisions if d.note.id == target), None)
    if not semantic.native_valid:
        reasons.add("native_reference_unverified")
    if r.status != "recognizable" or r.link_status != "recognizable":
        reasons.add("editorial_link_not_recognizable")
    if target is None or r.note_candidates != (target,):
        reasons.add("unique_original_target_missing")
    if not semantic.target_admitted or target not in note_ids or decision is None or not decision.admitted:
        reasons.add("separated_target_missing")
    elif r.id not in decision.reliable_reference_ids or r.id not in decision.note.reference_candidates:
        reasons.add("reciprocal_reliable_link_missing")
    reasons.update(semantic.reasons)
    usable = not reasons
    portion_indices = ()
    core = None
    if mapped:
        loc = original.locations[0]
        paragraph = next(p for p in source.body.paragraphs if p.id == loc.paragraph_id)
        portion_indices = tuple(i for i, p in enumerate(paragraph.portions)
            if max(loc.start, p.paragraph_start) < min(loc.end, p.paragraph_end))
        core = NoteReference(identity, f"{document_id}:projected-paragraph:{loc.paragraph_id}", loc.start,
            note_ids[target] if usable else None, LinkState.UNCERTAIN if usable else LinkState.UNRESOLVED, r.original_text)
    return EditorialReference(identity, original, identity if core else None,
        note_ids[target] if usable else None, usable, portion_indices, tuple(sorted(reasons))), core


def from_projected(source: ProjectedReconstruction, extraction: ProjectedExtraction) -> EditorialDocumentIR:
    """Explicit adapter; no extraction, recognition, normalization or reconstruction."""
    validate_projected(source)
    validate_binding(source, extraction)
    document_id = extraction.identity.document_id
    base = from_m24(document_id, source.pages, source.body)  # supplied reconstruction: audit only
    body = tuple(BodyBinding(f"{document_id}:projected-paragraph:{p.paragraph_id}", p) for p in source.provenance)
    blocks = tuple(replace(b, id=row.block_id, provenance=_body_provenance(row.original))
                   for b, row in zip(base.blocks, body))
    core_notes, notes, note_blocks = [], [], []
    next_paragraph = len(source.body.paragraphs)+1
    for decision in source.admitted:
        core, row, content = _note_parts(document_id, decision, extraction.native_contract, next_paragraph)
        core_notes.append(core)
        notes.append(row)
        note_blocks.extend(content)
        next_paragraph += len(content)
    note_ids = {n.original.note.id:n.note_id for n in notes}
    references, core_references = [], []
    for original in source.references:
        row, core = _reference(document_id, original, source, note_ids)
        references.append(row)
        if core is not None: core_references.append(core)
    notes = tuple(replace(n, reference_ids=tuple(r.id for r in references if r.usable and r.target_note_id == n.note_id))
                  for n in notes)
    pages = tuple(replace(p, width=n.width, height=n.height) for p,n in zip(base.pages, source.projection.original))
    document = replace(base, pages=pages, blocks=blocks+tuple(note_blocks), reading_order=tuple(b.block_id for b in body),
                       notes=tuple(core_notes), references=tuple(core_references))
    result = EditorialDocumentIR(document, source, extraction, body, notes, tuple(references), source.excluded)
    validate_editorial(result)
    return result


def validate_editorial(result: EditorialDocumentIR, *, expected_extraction: ExtractionIdentity | None = None) -> dict:
    """Validate enriched semantics in addition to, never instead of, B1/B2b replay."""
    source, doc = result.source, result.document
    proof = validate_projected(source)
    validate_binding(source, result.extraction)
    if expected_extraction is not None and result.extraction.identity != expected_extraction:
        raise ValueError("Unexpected extraction identity")
    validate_document(doc)
    document_id = result.extraction.identity.document_id
    if doc.id != document_id:
        raise ValueError("Document and extraction identity differ")
    if (len(doc.pages) != len(source.pages) or any(
            (p.number,p.normalized_characters,p.width,p.height) != (n.page,len(s.text),n.width,n.height)
            for p,s,n in zip(doc.pages,source.pages,source.projection.original))):
        raise ValueError("IR physical pages differ from projected extraction")
    blocks = {b.id:b for b in doc.blocks}
    if (tuple(b.block_id for b in result.body) != doc.reading_order
            or len(result.body) != len(source.body.paragraphs)
            or doc.omitted_whitespace != source.body.omitted_whitespace or doc.metadata):
        raise ValueError("IR body order or metadata differs")
    for row, paragraph, provenance in zip(result.body, source.body.paragraphs, source.provenance):
        block = blocks.get(row.block_id)
        if (row.block_id != f"{document_id}:projected-paragraph:{paragraph.id}" or row.original is not provenance
                or block is None or block.content is not paragraph or block.kind != BlockKind.PARAGRAPH
                or block.classification != Evidence.DETERMINISTIC or block.runs or block.children
                or block.provenance != _body_provenance(provenance)):
            raise ValueError("IR body text, attributes or provenance differs")
    if (len(result.notes) != len(source.admitted) or len(doc.notes) != len(result.notes)
            or len({n.original.note.logical_id for n in result.notes}) != len(result.notes)
            or len(result.excluded) != len(source.excluded)
            or any(a is not b for a,b in zip(result.excluded,source.excluded))):
        raise ValueError("IR admitted/excluded candidates differ or duplicate")
    note_ids = {}
    expected_blocks = list(doc.reading_order)
    next_paragraph = len(source.body.paragraphs)+1
    for row, decision, core in zip(result.notes, source.admitted, doc.notes):
        expected, description, content = _note_parts(document_id,decision,result.extraction.native_contract,next_paragraph)
        if (row.original is not decision or row.note_id != expected.id or core != expected
                or row.paragraphs != description.paragraphs or any(blocks.get(b.id) != b for b in content)):
            raise ValueError("IR note content, subdivisions or native provenance differs")
        if tuple(p.original for part in row.paragraphs for p in part.fragments) != decision.note.content:
            raise ValueError("IR note physical segments lost or reordered")
        expected_blocks.extend(b.id for b in content)
        next_paragraph += len(content)
        note_ids[decision.note.id] = row.note_id
        for part in row.paragraphs:
            paragraph = blocks[part.block_id].content
            for fragment in part.fragments:
                p = fragment.original
                native = source.ledger.sources[p.page].text[slice(*p.native_range)]
                if paragraph.text[fragment.start:fragment.end] != native:
                    raise ValueError("IR note reading fragment differs from native source")
    if set(expected_blocks) != set(blocks) or len(expected_blocks) != len(blocks):
        raise ValueError("Extra or duplicated IR content")
    if len(result.references) != len(source.references):
        raise ValueError("Missing editorial references")
    expected_core = []
    for row, original in zip(result.references,source.references):
        expected, core = _reference(document_id,original,source,note_ids)
        if row != expected or row.original is not original:
            raise ValueError("IR reference target, position or uncertainty differs")
        if core is not None: expected_core.append(core)
    if doc.references != tuple(expected_core):
        raise ValueError("Dangling or altered IR reference")
    for note in result.notes:
        if note.reference_ids != tuple(r.id for r in result.references if r.usable and r.target_note_id == note.note_id):
            raise ValueError("IR note/reference backlinks differ")
    return {"pages":len(doc.pages), "body_paragraphs":len(result.body), "notes":len(result.notes),
        "excluded":len(result.excluded), "references":len(result.references),
        "positioned_references":len(doc.references), "usable_links":sum(r.usable for r in result.references),
        "unpositioned_references":sum(r.ir_reference_id is None for r in result.references),
        "body_note_overlap":proof["body_note_overlap"], "native_characters":proof["native_characters"],
        "note_characters":proof["note_characters"], "integrity_failures":0}
