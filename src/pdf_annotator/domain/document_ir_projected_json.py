"""Separate versioned editorial diagnostic; never serialize its retained source graph."""

from dataclasses import asdict
import json

from .document_ir import diagnostic_json, SCHEMA_VERSION
from .document_ir_projected import EditorialDocumentIR, validate_editorial

EDITORIAL_SCHEMA_VERSION = 1


def editorial_payload(result: EditorialDocumentIR, *, schema_version: int = EDITORIAL_SCHEMA_VERSION) -> dict:
    if type(schema_version) is not int or schema_version != EDITORIAL_SCHEMA_VERSION:
        raise ValueError("Unsupported editorial DocumentIR schema")
    proof = validate_editorial(result)
    binding = result.extraction
    ledger = result.source.ledger
    return {"kind":"editorial-document-ir", "schema_version":schema_version,
        "document_schema_version":SCHEMA_VERSION,
        "identity":{"extraction":asdict(binding.identity), "native_contract":binding.native_contract,
            "native_page_hashes":binding.native_page_hashes, "projected_sha256":binding.projected_sha256,
            "source_pdf_sha256":binding.source_pdf_sha256,
            "source_pdf_hash_contract":"optional caller evidence; adapter does not read or authenticate PDF bytes",
            "id_contract":"local to this immutable extraction; not permanent across revisions"},
        "contracts":{"body":"actual B2b paragraphs and M24 normalized page portions; no new normalization",
            "note_text":"existing M25 original_text slices at paragraph_starts; LF line reading view includes initial label; physical native ranges authoritative",
            "note_portions":"no normalized-page portions for note reading views; native fragments below",
            "note_scope":"original recognizer scope/section are diagnostic hypotheses, not invented IR sections",
            "links":"usable automatic links are uncertain deterministic hypotheses, never human-confirmed",
            "provenance":"exact body contributions and transformation paths remain in the shared B2b ledger; no full graph or glyph geometry dump"},
        "document":json.loads(diagnostic_json(result.document)),
        "body_bindings":[{"block_id":b.block_id,"paragraph_id":b.original.paragraph_id,"ledger_unit":b.original.unit,
            "synthetic":[{"start":c.output.start,"end":c.output.end,"context":[asdict(r) for r in c.context]}
                for c in b.original.contributions if c.synthetic],
            "uncertainties":sorted({r for c in b.original.contributions for r in c.unresolved})} for b in result.body],
        "notes":[{"note_id":n.note_id,"candidate_id":n.original.note.id,"logical_id":n.original.note.logical_id,
            "canonical_label":n.original.note.label,
            "status":n.original.note.status,"admitted":n.original.admitted,"content_integrity":n.original.note.content_integrity,
            "admission_reasons":n.original.reasons,"evidence":n.original.note.evidence,
            "integrity_evidence":n.original.note.integrity_evidence,"scope_hypothesis":n.original.note.scope,
            "section_hypothesis":n.original.note.section,"pages":tuple(s.page for s in n.original.note.segments),
            "segments":[{"index":i,"page":s.page,"relation":s.relation,"evidence":s.evidence,
                "native_ranges":[p.native_range for p in s.lines]} for i,s in enumerate(n.original.note.segments)],
            "paragraphs":[{"block_id":p.block_id,"first_line":p.first_line,"end_line":p.end_line,
                "internal_list_items":p.internal_list_items,"reading_separators":p.reading_separators,
                "fragments":[{"start":f.start,"end":f.end,"page":f.original.page,
                    "block":f.original.block,"line":f.original.line,"native_range":f.original.native_range}
                    for f in p.fragments]} for p in n.paragraphs],
            "reference_ids":n.reference_ids,"original_reference_candidates":n.original.note.reference_candidates}
            for n in result.notes],
        "references":[{"id":r.id,"candidate_id":r.original.original.reference.id,
            "original_text":r.original.original.reference.original_text,
            "native_page":r.original.original.reference.page,
            "native_range":r.original.original.reference.visible_label.native_range,
            "native_valid":r.original.original.native_valid,
            "status":r.original.original.reference.status,"link_status":r.original.original.reference.link_status,
            "original_target":r.original.original.target_note_id,"original_target_admitted":r.original.original.target_admitted,
            "competing_candidates":r.original.original.reference.note_candidates,
            "projection_reasons":r.original.original.reasons,"normalized_status":r.original.status,
            "locations":[asdict(p) for p in r.original.locations],"portion_indices":r.portion_indices,
            "ir_reference_id":r.ir_reference_id,"target_note_id":r.target_note_id,"usable":r.usable,"reasons":r.reasons}
            for r in result.references],
        "excluded":[{"candidate_id":d.note.id,"logical_id":d.note.logical_id,"label":d.note.label,
            "page":d.note.page,"status":d.note.status,"content_integrity":d.note.content_integrity,
            "reasons":d.reasons,"negative_evidence":d.negative,"favorable_evidence":d.favorable,
            "reference_candidates":d.note.reference_candidates,
            "ranges":[{"page":p.page,"native_range":p.native_range} for p in d.note.content]}
            for d in result.excluded],
        "boundaries":[asdict(b) for b in result.source.boundaries],
        "ledger_summary":{"units":len(ledger.units),"stages":len(ledger.stages),"operations":len(ledger.operations)},
        "validation":proof}


def editorial_json(result: EditorialDocumentIR) -> str:
    return json.dumps(editorial_payload(result),ensure_ascii=False,allow_nan=False,sort_keys=True,
                      separators=(",", ":"))+"\n"
