from dataclasses import replace
import json
import subprocess
import sys

import pytest

from pdf_annotator.domain.document_ir import Evidence,LinkState,diagnostic_json
from pdf_annotator.domain.document_ir_m24 import from_m24,review_batches
from pdf_annotator.domain.document_ir_projected import from_projected,validate_editorial
from pdf_annotator.domain.document_ir_projected_identity import bind_projected
from pdf_annotator.domain.document_ir_projected_json import editorial_json,editorial_payload
from pdf_annotator.domain.structured_text import ExtractionIdentity
from tests.m25_editorial_ir_fixtures import projected


def adapt(name="simple"):
    source=projected(name)
    binding=bind_projected(source,ExtractionIdentity("sample",2,3))
    return from_projected(source,binding)


CASES=("none","simple","two","paragraphs","three_pages","internal_list","superscript","multiple_refs",
       "unpositioned","ambiguous_link","excluded","false_candidate","tail_carry","head_carry",
       "internal","discontinuous","unicode","crlf","same_text","note_only_page","intervening_page","endnote","original_label")


@pytest.mark.parametrize("name",CASES)
def test_editorial_ir_imports_actual_content_relations_and_native_ranges(name):
    result=adapt(name)
    source=result.source
    proof=validate_editorial(result,expected_extraction=ExtractionIdentity("sample",2,3))
    assert proof['integrity_failures']==proof['body_note_overlap']==0
    assert result.source is result.extraction.source
    assert len(result.notes)==len(source.admitted)
    assert result.excluded==source.excluded
    blocks={b.id:b for b in result.document.blocks}
    for row,p,origin in zip(result.body,source.body.paragraphs,source.provenance):
        assert blocks[row.block_id].content is p
        assert row.original is origin
        assert blocks[row.block_id].runs==()  # no inferred typography
    assert review_batches(result.document)==source.batches
    for note in result.notes:
        assert all(p.block_id not in result.document.reading_order for p in note.paragraphs)
        assert note.original is next(d for d in source.admitted if d.note.id==note.original.note.id)
        for paragraph in note.paragraphs:
            block=blocks[paragraph.block_id]
            for fragment in paragraph.fragments:
                p=fragment.original
                assert block.content.text[fragment.start:fragment.end]==source.ledger.sources[p.page].text[slice(*p.native_range)]
    for row in result.references:
        if row.usable:
            assert row.target_note_id in {n.id for n in result.document.notes}
            assert next(r for r in result.document.references if r.id==row.id).state==LinkState.UNCERTAIN
            assert row.id in next(n for n in result.notes if n.note_id==row.target_note_id).reference_ids
        else:
            assert row.target_note_id is None


def test_multiple_references_share_one_note_without_new_body_characters():
    result=adapt("multiple_refs")
    assert len(result.notes)==1 and len(result.notes[0].reference_ids)==2
    assert len(result.document.notes)==1 and len(result.document.references)==2
    assert all(r.state!=LinkState.CONFIRMED for r in result.document.references)
    assert [b.content.text for b in result.document.blocks if b.id in result.document.reading_order]==[p.text for p in result.source.body.paragraphs]


def test_existing_note_paragraphs_list_indices_and_physical_segments_are_preserved():
    result=adapt("internal_list")
    note=result.notes[0]
    assert len(note.paragraphs)==2 and note.paragraphs[1].internal_list_items==(1,)
    assert next(b for b in result.document.blocks if b.id==note.paragraphs[1].block_id).content.text.startswith('1. ')
    assert note.original.note.paragraph_starts==(0,1)
    multi=adapt("three_pages")
    assert len(multi.notes)==1 and len(multi.notes[0].original.note.segments)==3
    assert len(multi.document.notes[0].content)==1  # a page is not a new note or paragraph
    assert [f.original.page for f in multi.notes[0].paragraphs[0].fragments]==[1,2,3]


@pytest.mark.parametrize("name",["ambiguous_link","unpositioned","excluded","false_candidate"])
def test_uncertain_evidence_does_not_force_a_separated_target(name):
    result=adapt(name)
    assert not result.notes
    assert all(r.target_note_id is None and not r.usable and r.reasons for r in result.references)
    assert result.references[0].original is result.source.references[0]
    assert result.excluded[0].note.original_text
    if name=="unpositioned":
        assert result.references[0].ir_reference_id is None
        assert not result.document.references  # no fake block_id/offset placeholder
    if name=="ambiguous_link":
        assert result.references[0].original.original.reference.note_candidates==("n1","unknown")


def test_note_reading_view_is_not_mislabelled_as_normalized_page_text():
    result=adapt("unicode")
    note=result.document.notes[0]
    block=next(b for b in result.document.blocks if b.id==note.content[0])
    assert block.content.text==result.notes[0].original.note.original_text
    assert block.content.portions==() and block.provenance.native
    assert block.provenance.transformations is None  # no new normalization invented
    assert '\ufffd' in block.content.text and '😀' in block.content.text and 'e\u0300' in block.content.text
    r=result.document.references[0]
    assert r.label==result.source.references[0].original.reference.original_text


def test_body_order_is_distinct_from_note_placement_and_scoped_to_projected_ids():
    result=adapt("head_carry")
    assert result.document.reading_order==tuple(b.block_id for b in result.body)
    assert all(':projected-paragraph:' in x for x in result.document.reading_order)
    assert len(result.source.body.paragraphs[0].pages)==2
    assert [s.page for s in result.notes[0].original.note.segments]==[1,2]
    assert result.source.boundaries


def test_body_provenance_preserves_discontinuous_native_inputs_and_synthetic_context():
    result=adapt("discontinuous")
    origin=result.body[0].original
    assert {n.page for c in origin.contributions for n in c.native}=={1,2}
    assert any(c.synthetic and not c.native and c.context for c in origin.contributions)
    core=result.document.blocks[0].provenance
    assert {n.page for n in core.native}=={1,2}
    assert result.body[0].original is result.source.provenance[0]


def test_visible_note_label_is_preserved_separately_from_recognizer_canonical_label():
    result=adapt("original_label")
    assert result.document.notes[0].label=='¹'
    assert result.notes[0].original.note.label=='1'
    assert result.document.notes[0].evidence==Evidence.DETERMINISTIC
    assert result.references[0].usable


@pytest.mark.parametrize("kind",["different_source","native_contract","hash","page_hashes","revision"])
def test_extraction_identity_mismatch_is_explicit(kind):
    source=projected("simple")
    binding=bind_projected(source,ExtractionIdentity('sample',1,0))
    if kind=="different_source": source=projected("simple")
    if kind=="native_contract": binding=replace(binding,native_contract="other")
    if kind=="hash": binding=replace(binding,projected_sha256='0'*64)
    if kind=="page_hashes": binding=replace(binding,native_page_hashes=())
    if kind=="revision":
        result=from_projected(source,binding)
        with pytest.raises(ValueError,match="identity"):
            validate_editorial(result,expected_extraction=ExtractionIdentity('sample',1,1))
        return
    with pytest.raises(ValueError,match="binding"):
        from_projected(source,binding)


def test_mutation_of_the_caller_owned_ledger_invalidates_the_binding():
    source=projected("simple")
    binding=bind_projected(source,ExtractionIdentity('sample',1,0))
    stage=next(iter(source.ledger.stages))
    source.ledger.stages[stage]=replace(source.ledger.stages[stage],phase="valid-but-different")
    with pytest.raises(ValueError,match="binding"):
        from_projected(source,binding)


@pytest.mark.parametrize("kind",["body","order","note","note_fragment","backlink","reference","excluded","extra_block","duplicate_id","dangling"])
def test_validator_rejects_corrupt_enriched_ir(kind):
    result=adapt("simple")
    doc=result.document
    if kind=="body":
        block=doc.blocks[0]
        result=replace(result,document=replace(doc,blocks=(replace(block,classification=Evidence.UNRESOLVED),*doc.blocks[1:])))
    if kind=="order": result=replace(result,body=tuple(reversed(result.body)))
    if kind=="note": result=replace(result,notes=())
    if kind=="note_fragment":
        note=result.notes[0]; p=note.paragraphs[0]
        bad=replace(p,fragments=(replace(p.fragments[0],start=1),))
        result=replace(result,notes=(replace(note,paragraphs=(bad,)),))
    if kind=="backlink": result=replace(result,notes=(replace(result.notes[0],reference_ids=()),))
    if kind=="reference": result=replace(result,references=(replace(result.references[0],target_note_id="missing"),))
    if kind=="excluded": result=replace(result,excluded=(result.notes[0].original,))
    if kind=="extra_block":
        result=replace(result,document=replace(doc,blocks=(*doc.blocks,replace(doc.blocks[0],id='extra'))))
    if kind in ("duplicate_id","dangling"):
        with pytest.raises(ValueError):
            if kind=="duplicate_id": replace(doc,blocks=(*doc.blocks,doc.blocks[0]))
            else: replace(doc,references=(replace(doc.references[0],note_id='missing'),))
        return
    with pytest.raises(ValueError): validate_editorial(result)


def test_standard_document_ir_serialization_and_objects_remain_unchanged():
    source=projected('none')
    ordinary=from_m24('ordinary',source.pages,source.body)
    before=diagnostic_json(ordinary)
    result=from_projected(source,bind_projected(source,ExtractionIdentity('sample',1,0)))
    assert diagnostic_json(ordinary)==before
    assert json.loads(before)['schema_version']==1
    assert ordinary.notes==ordinary.references==()
    assert all(b.content is p for b,p in zip(ordinary.blocks,result.source.body.paragraphs))


def test_versioned_diagnostic_does_not_dump_source_geometry_or_ledger_graph():
    result=adapt('unicode')
    assert editorial_json(result)==editorial_json(adapt('unicode'))
    data=editorial_payload(result)
    assert data['kind']=='editorial-document-ir' and data['schema_version']==1
    assert data['document_schema_version']==1
    assert 'operations' not in data and 'source' not in data
    assert '"bbox"' not in editorial_json(result) and '"geometry_exact"' not in editorial_json(result)
    assert all(not n['quads'] for b in data['document']['blocks'] for n in b['provenance']['native'])
    with pytest.raises(ValueError): editorial_payload(result,schema_version=2)


def test_adapter_does_not_repeat_normalization_reconstruction_or_recognition(monkeypatch):
    import pdf_annotator.domain.document_ir_m24 as m24
    import pdf_annotator.domain.note_detection as detection
    import pdf_annotator.domain.projected_reconstruction as reconstruction
    source=projected('simple')
    binding=bind_projected(source,ExtractionIdentity('sample',1,0))
    def forbidden(*a,**k): raise AssertionError('Preparation must not be repeated')
    monkeypatch.setattr(m24,'reconstruct_paragraphs',forbidden)
    monkeypatch.setattr(reconstruction,'normalize_page_text',forbidden)
    monkeypatch.setattr(reconstruction,'reconstruct_paragraphs',forbidden)
    monkeypatch.setattr(detection,'detect_notes',forbidden)
    validate_editorial(from_projected(source,binding))


def test_pure_domain_import_has_no_pdf_qt_or_docx():
    code="import sys; import pdf_annotator.domain.document_ir_projected_json; assert not any(x.startswith(('pymupdf','fitz','PySide6','docx')) for x in sys.modules)"
    subprocess.run([sys.executable,'-c',code],check=True,capture_output=True,timeout=30)


def test_offline_command_and_input_alias_protection(tmp_path):
    subprocess.run([sys.executable,'-m','tests.m25_note_content_fixtures',str(tmp_path)],check=True,capture_output=True,timeout=60)
    source=tmp_path/'continuation_before_new_note.pdf'
    before=source.read_bytes()
    output=tmp_path/'editorial.json'
    command=[sys.executable,'-m','experiments.m25_editorial_ir',str(source),str(output)]
    subprocess.run(command,check=True,capture_output=True,timeout=60)
    data=json.loads(output.read_text(encoding='utf-8'))
    assert data['validation']['notes']>0 and data['validation']['integrity_failures']==0
    assert source.read_bytes()==before
    assert subprocess.run(command[:-1]+[str(source)],capture_output=True,timeout=30).returncode!=0
    alias=tmp_path/'alias.pdf'; alias.hardlink_to(source)
    assert subprocess.run(command[:-1]+[str(alias)],capture_output=True,timeout=30).returncode!=0
    assert source.read_bytes()==before
