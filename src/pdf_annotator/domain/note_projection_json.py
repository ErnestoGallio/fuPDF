"""Version 1 projection diagnostic: source text once, views contain locators."""

from dataclasses import asdict
from collections import Counter
import json

from .note_evidence import NativeLine, Placement, TEXT_SOURCE
from .note_projection import POLICY_VERSION, NoteProjection, validate_projection


SCHEMA_VERSION = 1


def _locator(loc: Placement, lines: dict[tuple[int, int, int], NativeLine]) -> dict:
    value = {"page": loc.page, "block": loc.block, "line": loc.line,
            "line_range": loc.line_range, "native_range": loc.native_range,
            "geometry_exact": loc.geometry_exact}
    line = lines.get((loc.page,loc.block,loc.line))
    interval = loc.line_range
    if (line is None or not isinstance(interval, tuple) or len(interval) != 2
            or any(type(i) is not int for i in interval)
            or not 0 <= interval[0] < interval[1] <= len(line.text)
            or loc.bbox != line.bbox or loc.quads != line.quads[slice(*interval)]):
        # Preserve inconsistent candidate facts for later review; do not replace
        # them with geometry inferred from a different source line.
        value["unverified_geometry"] = {"bbox":loc.bbox, "quads":loc.quads}
    return value


def projection_payload(projection: NoteProjection, *, schema_version: int = 1) -> dict:
    if type(schema_version) is not int or schema_version != SCHEMA_VERSION:
        raise ValueError("Unsupported note projection schema version")
    if projection.policy != POLICY_VERSION:
        raise ValueError("M25 diagnostics require the M25 projection policy")
    coverage = validate_projection(projection)
    counts = Counter((l.page,l.block,l.line) for p in projection.original for l in p.lines)
    source_lines = {(l.page,l.block,l.line):l for p in projection.original for l in p.lines
                    if counts[(l.page,l.block,l.line)] == 1}
    def locate(loc: Placement) -> dict:
        return _locator(loc,source_lines)
    pages = []
    for p in projection.original:
        lines = []
        for l in p.lines:
            bound = (type(l.native_start) is int and l.native_start >= 0
                     and p.native_text[l.native_start:l.native_start+len(l.text)] == l.text)
            value = {"page": l.page, "block": l.block, "line": l.line,
                "native_range": (l.native_start,l.native_start+len(l.text)) if bound else None,
                "native_start": l.native_start, "characters": len(l.text), "bbox": l.bbox,
                "size": l.size, "spans": [asdict(s) for s in l.spans], "quads": l.quads,
                "horizontal": l.horizontal}
            if not bound:
                value["unmapped_layout_text"] = l.text
            lines.append(value)
        pages.append({"page":p.page, "width":p.width, "height":p.height,
            "native_text":p.native_text, "mapping_exact":p.mapping_exact,
            "lines":lines, "separators":p.separators})
    notes = []
    for d in projection.decisions:
        n = d.note
        notes.append({"id":n.id, "logical_id":n.logical_id, "label":n.label,
            "proposed_type":n.proposed_type, "page":n.page, "scope":n.scope, "section":n.section,
            "status":n.status, "content_integrity":n.content_integrity,
            "evidence":n.evidence, "integrity_evidence":n.integrity_evidence,
            "label_placement":locate(n.label_placement),
            "content":[locate(p) for p in n.content],
            "paragraph_starts":n.paragraph_starts, "internal_list_items":n.internal_list_items,
            "segments":[{"index":i, "page":s.page, "relation":s.relation,
                "text_source":s.text_source, "evidence":s.evidence,
                "lines":[locate(p) for p in s.lines]} for i,s in enumerate(n.segments)],
            "reference_candidates":sorted(n.reference_candidates),
            "decision":"admitted" if d.admitted else "unresolved",
            "reasons":d.reasons, "favorable":d.favorable, "negative":d.negative,
            "reliable_reference_ids":d.reliable_reference_ids})
        if {"content_provenance_invalid", "content_text_mismatch"}.intersection(d.reasons):
            notes[-1]["unmapped_candidate_text"] = n.original_text
    references = []
    for value in projection.references:
        r = value.reference
        references.append({"id":r.id, "label":r.label, "page":r.page, "scope":r.scope,
            "status":r.status, "link_status":r.link_status, "evidence":r.evidence,
            "visible_label":locate(r.visible_label), "insertion_offset":r.insertion_offset,
            "insertion_point":r.insertion_point, "note_candidates":sorted(r.note_candidates),
            "native_valid":value.native_valid, "target_note_id":value.target_note_id,
            "target_admitted":value.target_admitted, "reasons":value.reasons,
            "text_owner":"residual", "adds_text":False})
        if not value.native_valid:
            references[-1]["unmapped_original_text"] = r.original_text
    return {"kind":"native-note-projection", "schema_version":SCHEMA_VERSION, "policy_version":projection.policy,
        "text_source":TEXT_SOURCE, "offset_contract":"Unicode code points [start,end), local to native physical page; before M24",
        "separator_contract":"Only verified line text is assigned to notes; external separators, LF/CRLF and gaps remain residual",
        "geometry_contract":"Canonical unrotated PyMuPDF page points; locator geometry is a slice of the original line quads",
        "certainty_contract":"Admission is a conservative reversible hypothesis, not certification of an authentic note",
        "source":{"pages":pages}, "structured":{"intervals":[asdict(p) for p in projection.intervals],
            "notes":notes, "references":references,
            "conflicts":[asdict(c) for c in projection.conflicts],
            "sections":[{"id":s.id,"proposed_type":s.proposed_type,"page":s.page,
                "location":locate(s.location),"evidence":s.evidence,"status":s.status,
                "note_candidates":sorted(s.note_candidates)}
                for s in sorted(projection.evidence.sections,key=lambda s:s.id)],
            "continuations":[{"page":c.page, "lines":[locate(p) for p in c.lines],
                "note_candidates":sorted(c.note_candidates), "evidence":c.evidence, "status":c.status}
                for c in sorted(projection.evidence.continuations,
                                key=lambda c:(c.page,tuple((p.block,p.line) for p in c.lines),c.note_candidates))]},
        "coverage":[asdict(c) for c in coverage],
        "statistics":{"candidates":len(notes), "admitted":sum(d.admitted for d in projection.decisions),
            "excluded":sum(not d.admitted for d in projection.decisions), "conflicts":len(projection.conflicts),
            "native_characters":sum(c.characters for c in coverage),
            "residual_characters":sum(c.residual_characters for c in coverage),
            "note_characters":sum(c.note_characters for c in coverage), "integrity_failures":0}}


def projection_json(projection: NoteProjection, *, schema_version: int = 1) -> str:
    return json.dumps(projection_payload(projection, schema_version=schema_version),
                      ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n"
