from dataclasses import replace
import json
import subprocess
import sys

import pytest

from pdf_annotator.domain.note_content import EDITORIAL_TAIL_UNRESOLVED
from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_projection import project_notes,reconstruct_native
from pdf_annotator.domain.normalization_ledger import NativeLineOrigin,NativeTextSource
from pdf_annotator.domain.projected_boundaries import NativeM24Context
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected
from pdf_annotator.domain.document_ir_projected import from_projected,validate_editorial
from pdf_annotator.domain.document_ir_projected_identity import bind_projected
from pdf_annotator.domain.structured_text import ExtractionIdentity
from tests.m25_note_delimitation_fixtures import CASES,native_case


def run(name):
    pages=native_case(name)
    diagnostic=detect_notes(pages)
    return pages,diagnostic,project_notes(pages,diagnostic)


@pytest.mark.parametrize("name",CASES)
def test_exclusive_native_ownership_reversibility_and_negative_provenance(name):
    pages,diagnostic,projection=run(name)
    assert reconstruct_native(projection)==tuple((p.page,p.native_text) for p in pages)
    ownership=[]
    for note in diagnostic.notes:
        assert tuple(p for s in note.segments for p in s.lines)==note.content
        for loc in note.content:
            key=(loc.page,loc.block,loc.line)
            assert key not in ownership
            ownership.append(key)
    # Body lines, numbers and headings must never become note content.
    for page in pages:
        for line in page.lines:
            if line.block<5 or line.block==99 or line.text.startswith(('Figura','Bibliografia')):
                assert (line.page,line.block,line.line) not in ownership


@pytest.mark.parametrize("name,lines",[("bibliographic_wrap",3),("dotted_initial",3),
    ("final_bibliography",3),("roman_page",2),("false_competitor",2),("short_continuation",2)])
def test_supported_bibliographic_continuations_do_not_create_false_note_starts(name,lines):
    _,diagnostic,projection=run(name)
    n=diagnostic.notes[0]
    assert n.label=='17' and len(n.content)==lines
    assert not any(n.label in ('q','p') for n in diagnostic.notes)
    assert projection.decisions[0].admitted
    assert n.content_integrity=='bounded'


@pytest.mark.parametrize("name",["short_new_note","consecutive_notes","genuine_letter_note","repeated_numbering"])
def test_authentic_markers_are_independent_boundaries(name):
    _,diagnostic,_=run(name)
    assert len(diagnostic.notes)==2
    assert all(len(n.content)==1 for n in diagnostic.notes)


@pytest.mark.parametrize("name",["multipage","changed_indent"])
def test_multipage_continuation_retains_one_identity_and_native_segments(name):
    _,diagnostic,_=run(name)
    n=diagnostic.notes[0]
    assert len(diagnostic.notes)==1 and [s.page for s in n.segments]==[1,2]
    assert n.paragraph_starts==(0,)


def test_internal_numbered_items_do_not_open_editorial_notes():
    _,diagnostic,_=run('internal_list')
    assert len(diagnostic.notes)==1
    assert diagnostic.notes[0].internal_list_items==(1,2)


@pytest.mark.parametrize("name",["uncertain_tail","possible_residual_tail"])
def test_possible_orphan_tail_is_not_certified_or_automatically_absorbed(name):
    pages,diagnostic,projection=run(name)
    n=diagnostic.notes[0]
    assert len(n.content)==1
    assert EDITORIAL_TAIL_UNRESOLVED in n.integrity_evidence
    assert not projection.decisions[0].admitted
    assert 'editorial_completeness_unresolved' in projection.decisions[0].reasons
    assert all(i.note_id is None for i in projection.intervals)


def test_editorial_uncertainty_veto_is_distinct_from_bounded_formal_integrity():
    pages,diagnostic,_=run('short_new_note')
    note=replace(diagnostic.notes[0],content_integrity='bounded',
        integrity_evidence=diagnostic.notes[0].integrity_evidence+(EDITORIAL_TAIL_UNRESOLVED,))
    projected=project_notes(pages,replace(diagnostic,notes=(note,*diagnostic.notes[1:])))
    d=next(d for d in projected.decisions if d.note.id==note.id)
    assert d.note.content_integrity=='bounded' and not d.admitted
    assert 'editorial_completeness_unresolved' in d.reasons


@pytest.mark.parametrize("name",["similar_body","different_font","outside_lane","separate_bibliography"])
def test_small_body_or_standalone_citation_never_acquires_admitted_note_ownership(name):
    pages,_,projection=run(name)
    foreign=[l for p in pages for l in p.lines if 11<=l.block<99]
    assert foreign
    for line in foreign:
        assert not any(i.note_id and i.source.page==line.page
            and max(i.source.start,line.native_start)<min(i.source.end,line.native_start+len(line.text))
            for i in projection.intervals)


@pytest.mark.parametrize("name",["bibliographic_wrap","roman_page","uncertain_tail","multipage"])
def test_boundary_changes_propagate_through_ledger_and_ir_without_local_repairs(name):
    pages,diagnostic,projection=run(name)
    contexts=tuple(NativeM24Context(NativeTextSource(p.page,p.native_text,tuple(
        NativeLineOrigin(l.block,l.line,l.native_start,l.native_start+len(l.text)) for l in p.lines)),
        frozenset(),frozenset()) for p in pages)
    source=reconstruct_projected(projection,contexts)
    ir=from_projected(source,bind_projected(source,ExtractionIdentity('boundary',1,0)))
    assert validate_editorial(ir)['body_note_overlap']==0
    assert len(ir.notes)==len(source.admitted)
    assert all(n.original.note is next(n0 for n0 in diagnostic.notes if n0.id==n.original.note.id) for n in ir.notes)


def test_line_diagnostic_explains_raw_false_start_and_actual_owner_without_geometry_dump():
    from pdf_annotator.domain.note_boundary_diagnostics import boundary_payload
    pages,diagnostic,projection=run('bibliographic_wrap')
    payload=boundary_payload(pages,diagnostic,projection=projection,selected_pages=(1,))
    row=next(r for r in payload['rows'] if r['raw_start_label']=='q')
    assert row['recognized_note_owners']==[diagnostic.notes[0].id]
    assert row['admitted_native_owners']==[diagnostic.notes[0].id]
    assert row['decisions'][0]['role']=='author_initial_bibliographic_continuation'
    assert row['native_previous'] and row['native_next'] and row['spans']
    assert '"quads"' not in json.dumps(payload)
    assert payload==boundary_payload(pages,diagnostic,projection=projection,selected_pages=(1,))
    with pytest.raises(ValueError): boundary_payload(pages,diagnostic,selected_pages=(9,))


def test_boundary_diagnostic_domain_does_not_import_pdf_qt_or_docx():
    code="import sys; import pdf_annotator.domain.note_boundary_diagnostics; assert not any(m.startswith(('pymupdf','fitz','PySide6','docx')) for m in sys.modules)"
    subprocess.run([sys.executable,'-c',code],check=True,capture_output=True,timeout=30)


def test_boundary_offline_cli_preserves_input_and_selects_pages(tmp_path):
    subprocess.run([sys.executable,'-m','tests.m25_note_content_fixtures',str(tmp_path)],check=True,capture_output=True,timeout=60)
    source=tmp_path/'author_initial.pdf'; before=source.read_bytes()
    output=tmp_path/'boundaries.json'
    command=[sys.executable,'-m','experiments.m25_note_boundaries',str(source),str(output),'--page','1']
    subprocess.run(command,check=True,capture_output=True,timeout=30)
    payload=json.loads(output.read_text(encoding='utf-8'))
    assert payload['kind']=='note-boundary-evidence' and payload['selected_pages']==[1]
    assert source.read_bytes()==before
    bad=[sys.executable,'-m','experiments.m25_note_boundaries',str(source),str(source)]
    assert subprocess.run(bad,capture_output=True,timeout=30).returncode!=0
    assert source.read_bytes()==before
