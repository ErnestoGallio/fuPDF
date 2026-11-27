"""Editorial-IR scenarios built from unchanged native B1/B2b fixtures."""
from dataclasses import replace

from pdf_annotator.domain.note_evidence import SectionCandidate, placement
from pdf_annotator.domain.note_projection import project_notes
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected
from tests.m25_projected_reconstruction_fixtures import case


def projected(name):
    alias = "paragraphs" if name=="internal_list" else "simple" if name in (
        "ambiguous_link","unpositioned","false_candidate","endnote","original_label") else "head_carry" if name=="discontinuous" else name
    projection,contexts=case(alias)
    diagnostic=projection.evidence
    if name in ("internal_list","original_label"):
        # Author native text at already declared offsets; keep range lengths and
        # existing geometry stable. The adapter must never recognize the list.
        note=diagnostic.notes[0]
        location=note.content[1 if name=="internal_list" else 0]
        page=projection.original[location.page-1]
        line=next(l for l in page.lines if (l.block,l.line)==(location.block,location.line))
        prefix="1. " if name=="internal_list" else "¹"
        changed=prefix+line.text[len(prefix):]
        start=line.native_start
        raw=page.native_text[:start]+changed+page.native_text[start+len(changed):]
        page=replace(page,native_text=raw,lines=tuple(replace(l,text=changed) if l is line else l for l in page.lines))
        pages=tuple(page if p.page==page.page else p for p in projection.original)
        view_start=sum(p.native_range[1]-p.native_range[0]+1 for p in note.content[:1 if name=="internal_list" else 0])
        text=note.original_text[:view_start]+prefix+note.original_text[view_start+len(prefix):]
        diagnostic=replace(diagnostic,notes=(replace(note,original_text=text),))
        contexts=tuple(replace(c,source=replace(c.source,text=raw)) if c.source.page==page.page else c for c in contexts)
        projection=replace(projection,original=pages)
    if name=="internal_list":
        diagnostic=replace(diagnostic,notes=(replace(diagnostic.notes[0],internal_list_items=(1,)),))
    if name=="ambiguous_link":
        r=replace(diagnostic.references[0],note_candidates=("n1","unknown"),link_status="ambiguous")
        diagnostic=replace(diagnostic,references=(r,))
    if name=="unpositioned":
        r=diagnostic.references[0]
        r=replace(r,visible_label=replace(r.visible_label,native_range=None),insertion_offset=None)
        diagnostic=replace(diagnostic,references=(r,))
    if name=="false_candidate":
        diagnostic=replace(diagnostic,notes=(replace(diagnostic.notes[0],status="unresolved",
            evidence=diagnostic.notes[0].evidence+("possible_formula",)),))
    if name=="endnote":
        n=replace(diagnostic.notes[0],proposed_type="endnote",section="section",
                  evidence=diagnostic.notes[0].evidence+("progressive_numbered_entries",))
        section=SectionCandidate("section","endnote_section",1,"",placement(projection.original[0].lines[0]),
                                 (),"recognizable",(n.id,))
        diagnostic=replace(diagnostic,notes=(n,),sections=(section,))
    if diagnostic is not projection.evidence:
        projection=project_notes(projection.original,diagnostic)
    return reconstruct_projected(projection,contexts)
