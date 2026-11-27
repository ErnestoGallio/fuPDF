from dataclasses import replace
import json
import subprocess
import sys

import pytest

from pdf_annotator.domain.normalization_ledger import TextRange,NativeOriginResolver,validate_ledger
from pdf_annotator.domain.structured_text import PageText,normalize_page_text
from pdf_annotator.domain.text_batching import reconstruct_paragraphs,batches_payload,build_batches
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected,validate_projected
from pdf_annotator.domain.projected_reconstruction_json import projected_payload
from tests.m25_projected_reconstruction_fixtures import case


CASES=("none","simple","two","paragraphs","multipage","three_pages","tail_carry","head_carry",
       "new_after_continuation","isolated","blank_rows","internal","hyphen","superscript","multiple_refs",
       "excluded","partial","unicode","crlf","confirmed","uncertain","same_text",
       "note_only_page","intervening_page","no_separator")


@pytest.mark.parametrize("name",CASES)
def test_native_selection_ledger_and_complete_accounting(name):
    projection,contexts=case(name)
    result=reconstruct_projected(projection,contexts)
    proof=validate_projected(result)
    assert proof["body_note_overlap"]==proof["integrity_failures"]==0
    assert result.projection is projection
    assert result.admitted==tuple(d for d in projection.decisions if d.admitted)
    for c in result.coverage:
        assert c.native_characters==c.note_characters+c.residual_characters
        assert c.residual_characters==c.copied_residual_characters+c.unused_separator_characters
    assert all(p.text.strip() for p in result.body.paragraphs)
    # Inspect provenance intervals rather than searching for similar note text.
    for p in result.provenance:
        for c in p.contributions:
            for n in c.native:
                assert not any(i.note_id and i.source.page==n.page and max(i.source.start,n.start)<min(i.source.end,n.end)
                               for i in projection.intervals)
    for r in result.references:
        assert r.status=="mapped"
        loc=r.locations[0]
        assert result.body.paragraphs[loc.paragraph_id-1].text[loc.start:loc.end]==r.original.reference.original_text
    assert tuple(p for b in result.batches for p in b.paragraphs)==result.body.paragraphs


@pytest.mark.parametrize("name",["none","excluded","partial"])
def test_no_admitted_notes_is_exactly_ordinary_m24(name):
    projection,contexts=case(name)
    ordinary=tuple(PageText(c.source.page,normalize_page_text(c.source.text,paragraph_breaks=c.paragraph_breaks,
        protected_breaks=c.protected_breaks)) for c in contexts)
    before=reconstruct_paragraphs(ordinary)
    result=reconstruct_projected(projection,contexts)
    assert not result.admitted
    assert result.pages==ordinary and result.body==before
    assert batches_payload(result.batches)==batches_payload(build_batches(before.paragraphs))


@pytest.mark.parametrize("name",["tail_carry","head_carry","three_pages"])
def test_supported_cross_page_continuation_survives_note_exclusion(name):
    projection,contexts=case(name)
    result=reconstruct_projected(projection,contexts)
    assert len(result.body.paragraphs)==1
    assert result.body.paragraphs[0].pages==tuple(range(1,len(result.pages)+1))
    assert any(b.disposition=="continue_across_page" for b in result.boundaries)
    assert len(result.admitted[0].note.segments)==len(result.pages)


@pytest.mark.parametrize("name",["confirmed","uncertain","crlf_confirmed"])
def test_new_ambiguous_adjacency_or_original_boundary_does_not_merge(name):
    projection,contexts=case(name)
    result=reconstruct_projected(projection,contexts)
    assert len(result.body.paragraphs)==2
    assert any(b.disposition=="separate_across_page" for b in result.boundaries)


def test_internal_gap_blocks_hyphenation_and_unrelated_paragraph_fusion():
    projection,contexts=case("hyphen")
    result=reconstruct_projected(projection,contexts)
    assert len(result.body.paragraphs)==2
    assert result.body.paragraphs[0].text.endswith("ana-")
    assert result.body.paragraphs[1].text.startswith("lizzare")
    assert any(b.disposition=="hard_internal_gap" for b in result.boundaries)


def test_same_text_in_note_and_body_is_selected_only_by_native_location():
    projection,contexts=case("same_text")
    result=reconstruct_projected(projection,contexts)
    note=result.admitted[0].note
    assert any(note.original_text.strip() in p.text for p in result.body.paragraphs)
    assert validate_projected(result)["body_note_overlap"]==0


def test_unused_separators_remain_structural_exclusions_not_note_ownership():
    projection,contexts=case("blank_rows")
    result=reconstruct_projected(projection,contexts)
    assert sum(c.unused_separator_characters for c in result.coverage)>0
    exclusions=[o for o in result.ledger.operations if o.kind=="unused_native_separator"]
    assert exclusions and all(o.mode=="exclude" and o.output.start==o.output.end for o in exclusions)
    assert all(result.ledger.units[o.output.unit].kind=="structurally_excluded_separators" for o in exclusions)


def test_empty_note_only_page_does_not_bridge_distant_body_or_create_empty_paragraphs():
    projection,contexts=case("note_only_page")
    result=reconstruct_projected(projection,contexts)
    assert result.pages[1].text==""
    assert [p.pages for p in result.body.paragraphs]==[(1,),(3,)]
    assert len(result.admitted)==1 and len(result.admitted[0].note.segments)==3


def test_page_without_notes_between_two_note_pages_keeps_supported_body_flow():
    projection,contexts=case("intervening_page")
    result=reconstruct_projected(projection,contexts)
    assert len(result.admitted)==2
    assert any(p.pages==(1,2,3) for p in result.body.paragraphs)


def test_missing_native_separator_gets_structural_synthetic_lf_not_note_text():
    projection,contexts=case("no_separator")
    result=reconstruct_projected(projection,contexts)
    assert sum(c.synthetic_separator_characters for c in result.coverage)==1
    assert len(result.body.paragraphs)==2
    assert any(o.kind=="structural_exclusion_boundary" and o.mode=="insert" and not o.inputs
               for o in result.ledger.operations)


def test_indexed_origin_queries_match_existing_single_query_contract():
    projection,contexts=case("three_pages")
    result=reconstruct_projected(projection,contexts)
    from pdf_annotator.domain.normalization_ledger import native_origins
    resolver=NativeOriginResolver(result.ledger)
    for p in result.body.paragraphs:
        query=TextRange(result.ledger.paragraph_units[p.id],0,len(p.text))
        assert resolver.origins(query)==native_origins(result.ledger,query)


def test_whitespace_inside_excluded_candidate_is_kept_in_normalizer_input():
    projection,contexts=case("protected_excluded_whitespace")
    result=reconstruct_projected(projection,contexts)
    assert len(result.admitted)==len(result.excluded)==1
    blank=result.excluded[0].note.content[-1]
    a,b=blank.native_range
    assert any(o.kind=="residual_native_text" and o.inputs[0].start<=a<b<=o.inputs[0].end
               for o in result.ledger.operations if o.stage=="page:1:selection")
    validate_projected(result)


def test_offline_command_and_alias_protection(tmp_path):
    import hashlib
    subprocess.run([sys.executable,"-m","tests.m25_note_content_fixtures",str(tmp_path)],
                   check=True,capture_output=True,timeout=60)
    source=tmp_path/"continuation_before_new_note.pdf"
    before=source.read_bytes()
    output=tmp_path/"projected.json"
    command=[sys.executable,"-m","experiments.m25_projected_reconstruction",str(source),str(output)]
    subprocess.run(command,check=True,capture_output=True,timeout=60)
    data=json.loads(output.read_text(encoding="utf-8"))
    assert data["kind"]=="m24-projected-reconstruction"
    assert data["validation"]["body_note_overlap"]==0
    assert data["source_sha256"]==hashlib.sha256(before).hexdigest()
    assert any(n["admitted"] and len(n["segments"])==2 for n in data["notes"])
    assert source.read_bytes()==before
    bad=subprocess.run(command[:-1]+[str(source)],capture_output=True,timeout=30)
    assert bad.returncode!=0 and source.read_bytes()==before
    alias=tmp_path/"alias.pdf"
    alias.hardlink_to(source)
    assert subprocess.run(command[:-1]+[str(alias)],capture_output=True,timeout=30).returncode!=0
    assert source.read_bytes()==before


@pytest.mark.parametrize("kind",["text","source_contract","line","missing","break","mapping"])
def test_incompatible_provenance_stops_experiment_without_changing_standard(kind):
    projection,contexts=case("simple")
    baseline=normalize_page_text(contexts[0].source.text)
    c=contexts[0]
    if kind=="text": c=replace(c,source=replace(c.source,text="x"+c.source.text[1:]))
    if kind=="source_contract": c=replace(c,source=replace(c.source,text_source="other"))
    if kind=="line": c=replace(c,source=replace(c.source,lines=()))
    if kind=="missing": contexts=()
    if kind=="break": c=replace(c,protected_breaks=frozenset({999999}))
    if kind=="mapping": projection=replace(projection,original=(replace(projection.original[0],mapping_exact=False),))
    if kind!="missing": contexts=(c,)
    with pytest.raises(ValueError): reconstruct_projected(projection,contexts)
    assert normalize_page_text(case("simple")[1][0].source.text)==baseline


@pytest.mark.parametrize("kind",["coverage","provenance","reference","ledger","pages","normalized_length","exclusion_mode"])
def test_formal_validator_rejects_corrupt_result(kind):
    projection,contexts=case("simple")
    result=reconstruct_projected(projection,contexts)
    if kind=="coverage": result=replace(result,coverage=(replace(result.coverage[0],note_characters=0),))
    if kind=="provenance": result=replace(result,provenance=(replace(result.provenance[0],contributions=()),*result.provenance[1:]))
    if kind=="reference": result=replace(result,references=())
    if kind=="ledger": result.ledger.operations.pop()
    if kind=="pages": result=replace(result,pages=())
    if kind=="normalized_length": result=replace(result,coverage=(replace(result.coverage[0],normalized_characters=0),))
    if kind=="exclusion_mode":
        i=next(i for i,o in enumerate(result.ledger.operations) if o.kind=="admitted_note_text")
        result.ledger.operations[i]=replace(result.ledger.operations[i],mode="delete")
    with pytest.raises(ValueError): validate_projected(result)


def test_deterministic_diagnostic_and_no_geometry_serialization():
    projection,contexts=case("unicode")
    one=projected_payload(reconstruct_projected(projection,contexts))
    two=projected_payload(reconstruct_projected(projection,contexts))
    assert one==two
    encoded=json.dumps(one,ensure_ascii=False)
    assert '"quads"' not in encoded and '"bbox"' not in encoded
    assert one["schema_version"]==1


def test_domain_adapter_imports_no_pdf_qt_or_docx():
    code="import sys; import pdf_annotator.domain.projected_reconstruction_json; assert not any(n.startswith(('pymupdf','fitz','PySide6','docx')) for n in sys.modules)"
    subprocess.run([sys.executable,"-c",code],check=True,capture_output=True,timeout=30)


def test_unverified_native_reference_keeps_evidence_without_guessing_normalized_offset():
    from pdf_annotator.domain.note_projection import project_notes
    projection,contexts=case("simple")
    reference=projection.evidence.references[0]
    reference=replace(reference,visible_label=replace(reference.visible_label,native_range=None),insertion_offset=None)
    evidence=replace(projection.evidence,references=(reference,))
    projection=project_notes(projection.original,evidence)
    result=reconstruct_projected(projection,contexts)
    ref=result.references[0]
    assert ref.original.reference is reference
    assert ref.status=="unresolved" and ref.locations==()
    assert ref.original.reasons
    assert not result.admitted and result.excluded
    diagnostic=projected_payload(result)['references'][0]
    assert diagnostic['native_range'] is None and diagnostic['locations']==[]
    assert diagnostic['projection_reasons']==ref.original.reasons
