"""Explicit compact experiment diagnostic. No native glyph geometry dump."""
from dataclasses import asdict
from .note_projection import POLICY_VERSION
from .normalization_ledger import ledger_diagnostic
from .projected_reconstruction import ProjectedReconstruction, validate_projected


def projected_payload(result: ProjectedReconstruction) -> dict:
    if result.projection.policy != POLICY_VERSION:
        raise ValueError("M25 diagnostics require the M25 projection policy")
    proof = validate_projected(result)
    notes = []
    for d in result.projection.decisions:
        n = d.note
        notes.append({"id":n.id,"logical_id":n.logical_id,"label":n.label,"page":n.page,
            "admitted":d.admitted,"reasons":d.reasons,"status":n.status,"content_integrity":n.content_integrity,
            "diagnostic_text":n.original_text if d.admitted else None,
            "segments":[{"index":i,"page":s.page,"relation":s.relation,
                "ranges":[p.native_range for p in s.lines]} for i,s in enumerate(n.segments)],
            "reference_candidates":n.reference_candidates})
    return {"kind":"m24-projected-reconstruction","schema_version":1,
        "native_contract":"content-only-text-sort-false-unicode-v1; physical page Unicode [start,end)",
        "paragraph_contract":"M24.2 Unicode offsets; sequential IDs belong to this reconstruction only",
        "residual_contract":"unclassified residual; no automatic heading/footer/bibliography removal",
        "note_text_contract":"diagnostic text is existing M25.2a native lines joined by LF; physical ranges are authoritative",
        "coverage":[asdict(p) for p in result.coverage], "validation":proof,
        "native_exclusions":[{"kind":o.kind,"native_page":result.ledger.units[s.unit].page,
            "native_range":[s.start,s.end],"destination":o.output.unit}
            for o in result.ledger.operations if o.mode=="exclude" and o.stage.endswith(":selection") for s in o.inputs],
        "notes":notes, "boundaries":[asdict(b) for b in result.boundaries],
        "paragraphs":[{"id":p.id,"text":p.text,"pages":p.pages,"portions":[asdict(s) for s in p.portions],
            "synthetic_offsets":p.separators,
            "provenance":[asdict(c) for c in result.provenance[i].contributions]}
            for i,p in enumerate(result.body.paragraphs)],
        "references":[{"id":r.original.reference.id,"native_page":r.original.reference.page,
            "original_text":r.original.reference.original_text,"native_range":r.original.reference.visible_label.native_range,
            "target_note_id":r.original.target_note_id,"target_admitted":r.original.target_admitted,
            "link_status":r.original.reference.link_status,"status":r.original.reference.status,
            "note_candidates":r.original.reference.note_candidates,"evidence":r.original.reference.evidence,
            "projection_reasons":r.original.reasons,
            "normalized_status":r.status,"locations":[asdict(p) for p in r.locations],"reasons":r.reasons}
            for r in result.references],
        "batches":[{"id":b.id,"paragraph_ids":[p.id for p in b.paragraphs]} for b in result.batches],
        "ledger":ledger_diagnostic(result.ledger)}
