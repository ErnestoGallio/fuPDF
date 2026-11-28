"""Extraction-local binding for the explicit editorial IR; no PDF access."""

from dataclasses import dataclass, fields, is_dataclass
from hashlib import sha256
import json

from .note_evidence import TEXT_SOURCE
from .note_projection import POLICY_VERSION
from .normalization_ledger import text_hash
from .projected_reconstruction import ProjectedReconstruction, validate_projected
from .structured_text import ExtractionIdentity


def _object(value: object) -> dict:
    if not is_dataclass(value) or isinstance(value, type):
        raise TypeError("Unsupported identity record")
    return {f.name: getattr(value, f.name) for f in fields(value)}


def projected_fingerprint(source: ProjectedReconstruction) -> str:
    """Stream compact records; do not copy roots, glyph geometry or the graph."""
    if source.projection.policy != POLICY_VERSION:
        raise ValueError("EditorialDocumentIR requires the M25 projection policy")
    digest = sha256()

    def record(value: object) -> None:
        encoded = json.dumps(value, default=_object, ensure_ascii=False, allow_nan=False,
                             sort_keys=True, separators=(",", ":")).encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)

    record(("m25.2b.3-projected-binding-v1", TEXT_SOURCE, source.projection.policy))
    for page in source.projection.original:
        record((page.page, page.width, page.height, len(page.native_text), text_hash(page.native_text),
                page.mapping_exact, [(l.block, l.line, l.native_start, len(l.text)) for l in page.lines]))
    for interval in source.projection.intervals:
        record(interval)
    for decision in source.projection.decisions:
        note = decision.note
        record((note.id, note.logical_id, note.proposed_type, note.label, text_hash(note.original_text),
                note.paragraph_starts, note.internal_list_items, decision.admitted, decision.reasons,
                decision.reliable_reference_ids))
    for page in source.pages:
        record((page.page, text_hash(page.text)))
    for paragraph in source.body.paragraphs:
        record((paragraph.id, text_hash(paragraph.text), paragraph.portions, paragraph.separators))
    record(source.body.omitted_whitespace)
    record(source.boundaries)
    record(source.coverage)
    for row in source.provenance:
        record(row)
    for reference in source.references:
        r = reference.original.reference
        record((r.id, r.original_text, r.page, r.visible_label.native_range, r.note_candidates,
                r.status, r.link_status, reference.original.native_valid, reference.original.target_note_id,
                reference.original.target_admitted, reference.original.reasons,
                reference.locations, reference.status, reference.reasons))
    ledger = source.ledger
    for page, native in sorted(ledger.sources.items()):
        record((page, native.text_source, text_hash(native.text), native.lines, native.layout_warning))
    for identity, unit in sorted(ledger.units.items()):
        record((identity, unit.kind, unit.length, unit.sha256_utf8, unit.page, unit.paragraph_id,
                unit.native, unit.unresolved, unit.root_text is not None))
    for stage in ledger.stages.values():
        record(stage)
    for operation in ledger.operations:
        record(operation)
    record((sorted(ledger.page_units.items()), sorted(ledger.paragraph_units.items()),
            [(b.id, [p.id for p in b.paragraphs]) for b in source.batches]))
    return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class ProjectedExtraction:
    identity: ExtractionIdentity
    source: ProjectedReconstruction
    native_contract: str
    native_page_hashes: tuple[tuple[int, str], ...]
    projected_sha256: str
    # Optional caller evidence, not a PDF hash independently verified by this adapter.
    source_pdf_sha256: str | None = None

    def __post_init__(self) -> None:
        if (not isinstance(self.identity, ExtractionIdentity) or self.source_pdf_sha256 is not None and (
                not isinstance(self.source_pdf_sha256, str) or len(self.source_pdf_sha256) != 64
                or any(c not in "0123456789abcdef" for c in self.source_pdf_sha256))):
            raise ValueError("Invalid extraction identity or declared PDF hash")


def bind_projected(source: ProjectedReconstruction, identity: ExtractionIdentity, *,
                   source_pdf_sha256: str | None = None) -> ProjectedExtraction:
    validate_projected(source)
    if not isinstance(identity, ExtractionIdentity):
        raise ValueError("Missing extraction identity")
    if source_pdf_sha256 is not None and (not isinstance(source_pdf_sha256, str)
            or len(source_pdf_sha256) != 64 or any(c not in "0123456789abcdef" for c in source_pdf_sha256)):
        raise ValueError("Invalid declared source PDF hash")
    return ProjectedExtraction(identity, source, TEXT_SOURCE,
        tuple((p.page, text_hash(p.native_text)) for p in source.projection.original),
        projected_fingerprint(source), source_pdf_sha256)


def validate_binding(source: ProjectedReconstruction, binding: ProjectedExtraction) -> None:
    if (binding.source is not source or binding.native_contract != TEXT_SOURCE
            or not isinstance(binding.identity, ExtractionIdentity)
            or binding.native_page_hashes != tuple((p.page, text_hash(p.native_text)) for p in source.projection.original)
            or binding.projected_sha256 != projected_fingerprint(source)):
        raise ValueError("Editorial IR extraction binding differs from projected source")
