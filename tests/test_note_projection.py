from dataclasses import replace
import itertools
import json
from pathlib import Path
import subprocess
import sys

import pytest

from pdf_annotator.domain.note_evidence import ContinuationHypothesis
from pdf_annotator.domain.note_projection import (
    NativeInterval, OwnedInterval, project_notes, reconstruct_native, validate_projection,
)
from pdf_annotator.domain.note_projection_json import projection_json, projection_payload
from tests.m25_note_projection_fixtures import build


@pytest.mark.parametrize("name,admitted",[("simple",1),("multiple",2),("multiparagraph",1),
    ("two_pages",1),("three_pages",1),("continuation_before_new",2),("repeated_references",1),
    ("ambiguous",0),("partial",0),("no_link",0),("overlap",0),("missing_provenance",0),
    ("incoherent_segments",0),("no_notes",0),("reordered",2),("unicode",1),("newlines",1)])
def test_exact_partition_and_reconstruction(name,admitted):
    pages,diagnostics=build(name)
    result=project_notes(pages,diagnostics)
    assert result.original is pages and result.evidence is diagnostics
    assert sum(d.admitted for d in result.decisions)==admitted
    assert reconstruct_native(result)==tuple((p.page,p.native_text) for p in pages)
    for p,c in zip(pages,validate_projection(result)):
        assert c.characters==c.note_characters+c.residual_characters==len(p.native_text)
        assert c.reconstructed_exact
    if not admitted:
        assert all(p.note_id is None for p in result.intervals)
    for ref in result.references:
        a,b=ref.reference.visible_label.native_range
        assert any(p.note_id is None and p.source.page==ref.reference.page
                   and p.source.start<=a<b<=p.source.end for p in result.intervals)
    # Line endings/gaps stay in the residual even between two note lines.
    for part in result.intervals:
        if part.note_id:
            text=pages[part.source.page-1].native_text[part.source.start:part.source.end]
            assert "\n" not in text and "\r" not in text


def test_multiple_references_do_not_duplicate_text_or_require_one_to_one_links():
    pages,diag=build("repeated_references")
    result=project_notes(pages,diag)
    assert result.decisions[0].reliable_reference_ids==("r0","r1")
    assert len(result.references)==2
    assert len([p for p in result.intervals if p.note_id])==1


def test_noncontinuous_multiline_and_multipage_ranges_keep_segment_identity():
    pages,diag=build("three_pages")
    result=project_notes(pages,diag)
    assert [(p.source.page,p.segment) for p in result.intervals if p.note_id]==[(1,0),(2,1),(3,2)]
    assert all(p.source.start>0 for p in result.intervals if p.note_id)
    assert result.decisions[0].note.segments is diag.notes[0].segments


@pytest.mark.parametrize("name",["multiple","overlap"])
def test_candidate_and_reference_permutation_independent(name):
    pages,diag=build(name)
    expected=projection_json(project_notes(pages,diag))
    for notes in itertools.permutations(diag.notes):
        for refs in itertools.permutations(diag.references):
            assert projection_json(project_notes(pages,replace(diag,notes=notes,references=refs)))==expected


@pytest.mark.parametrize("kind",["bibliography","math","boundary","label","backlink","target","position","marker"])
def test_recognizable_and_bounded_are_insufficient(kind):
    pages,diag=build()
    n,r=diag.notes[0],diag.references[0]
    if kind=="bibliography": n=replace(n,evidence=n.evidence+("possible_bibliographic_entry",))
    if kind=="math": r=replace(r,evidence=r.evidence+("mathematical_context_veto",))
    if kind=="boundary": n=replace(n,integrity_evidence=())
    if kind=="label": r=replace(r,label="2")
    if kind=="backlink": n=replace(n,reference_candidates=())
    if kind=="target": r=replace(r,note_candidates=("unknown",))
    if kind=="position": r=replace(r,insertion_offset=r.insertion_offset+1)
    if kind=="marker": r=replace(r,evidence=("prose_context",))
    result=project_notes(pages,replace(diag,notes=(n,),references=(r,)))
    assert not result.decisions[0].admitted
    assert result.decisions[0].reasons
    assert all(p.note_id is None for p in result.intervals)


def test_all_overlap_claimants_rejected_including_already_ambiguous_claimant():
    pages,diag=build("overlap")
    diag=replace(diag,notes=(diag.notes[0],replace(diag.notes[1],status="ambiguous")))
    result=project_notes(pages,diag)
    assert not any(d.admitted for d in result.decisions)
    assert all("ownership_conflict" in d.reasons for d in result.decisions)
    assert result.conflicts[0].note_ids==("n1","n2")


def test_semantic_marker_claim_and_unresolved_continuation_block_ownership():
    pages,diag=build()
    n=diag.notes[0]
    ref=replace(diag.references[0],id="inside",visible_label=n.label_placement)
    result=project_notes(pages,replace(diag,references=diag.references+(ref,)))
    assert "reference_must_remain_residual" in result.decisions[0].reasons
    dispute=ContinuationHypothesis(1,n.content,("unknown",),("ownership_not_confirmed",))
    result=project_notes(pages,replace(diag,continuations=(dispute,)))
    assert not result.decisions[0].admitted
    assert result.conflicts[0].kind=="unresolved_continuation_claim"


@pytest.mark.parametrize("kind",["negative","outside","boolean","line","geometry","text","mapping","malformed_line_range"])
def test_incoherent_provenance_never_forced(kind):
    pages,diag=build()
    n=diag.notes[0]
    p=n.content[0]
    if kind=="negative": p=replace(p,native_range=(-1,2))
    if kind=="outside": p=replace(p,native_range=(0,999999))
    if kind=="boolean": p=replace(p,native_range=(True,2))
    if kind=="line": p=replace(p,line=999)
    if kind=="geometry": p=replace(p,bbox=(0,0,1,1))
    if kind=="text": n=replace(n,original_text="invented")
    if kind=="mapping": pages=(replace(pages[0],mapping_exact=False),)
    if kind=="malformed_line_range": p=replace(p,line_range=(0,))
    n=replace(n,content=(p,),segments=(replace(n.segments[0],lines=(p,)),))
    result=project_notes(pages,replace(diag,notes=(n,)))
    assert not result.decisions[0].admitted
    assert reconstruct_native(result)[0][1]==pages[0].native_text


@pytest.mark.parametrize("kind",["gap","overlap","order","owner","segment","outside","missing","decision","reference","policy","page_type","segment_type"])
def test_formal_checker_detects_corruption_without_repair(kind):
    pages,diag=build()
    result=project_notes(pages,diag)
    parts=list(result.intervals)
    if kind=="gap": parts[0]=replace(parts[0],source=replace(parts[0].source,start=1))
    if kind=="overlap": parts.insert(0,parts[0])
    if kind=="order": parts.reverse()
    if kind=="owner": parts[1]=replace(parts[1],note_id="unknown")
    if kind=="segment": parts[1]=replace(parts[1],segment=99)
    if kind=="outside": parts[-1]=replace(parts[-1],source=replace(parts[-1].source,end=99999))
    if kind=="missing": parts.pop()
    if kind=="page_type": parts[0]=replace(parts[0],source=replace(parts[0].source,page=True))
    if kind=="segment_type": parts[1]=replace(parts[1],segment=False)
    damaged=replace(result,intervals=tuple(parts))
    if kind=="decision": damaged=replace(result,decisions=())
    if kind=="reference": damaged=replace(result,references=())
    if kind=="policy": damaged=replace(result,policy="unknown")
    with pytest.raises(ValueError): validate_projection(damaged)
    with pytest.raises(ValueError): projection_json(damaged)


def test_json_self_contained_roundtrip_source_once_and_no_normalization():
    for name in ("unicode","newlines","missing_provenance"):
        pages,diag=build(name)
        result=project_notes(pages,diag)
        data=json.loads(projection_json(result))
        assert data["kind"]=="native-note-projection"
        for p in data["source"]["pages"]:
            parts=[i for i in data["structured"]["intervals"] if i["source"]["page"]==p["page"]]
            assert "".join(p["native_text"][i["source"]["start"]:i["source"]["end"]] for i in parts)==p["native_text"]
        assert "original_text" not in data["structured"]["notes"][0]
        assert all(not r["adds_text"] for r in data["structured"]["references"])
        assert projection_json(result)==projection_json(project_notes(pages,diag))
    with pytest.raises(ValueError): projection_payload(result,schema_version=2)
    with pytest.raises(ValueError): project_notes(pages,replace(diag,notes=diag.notes*2))
    with pytest.raises(ValueError): project_notes(pages+pages,diag)


def test_reversed_note_lines_and_missing_marker_provenance_are_unresolved():
    pages,diag=build("multiparagraph")
    n=diag.notes[0]
    changed=replace(n,content=tuple(reversed(n.content)),
                    segments=(replace(n.segments[0],lines=tuple(reversed(n.content))),))
    result=project_notes(pages,replace(diag,notes=(changed,)))
    assert "content_not_in_native_order" in result.decisions[0].reasons
    changed=replace(n,label_placement=replace(n.label_placement,line_range=()))
    assert not project_notes(pages,replace(diag,notes=(changed,))).decisions[0].admitted


def test_empty_physical_page_and_empty_document_have_exact_zero_coverage():
    pages,diag=build("no_notes")
    blank=(replace(pages[0],native_text="",lines=()),)
    assert validate_projection(project_notes(blank,diag))[0].characters==0
    assert reconstruct_native(project_notes(blank,diag))==((1,""),)
    assert reconstruct_native(project_notes((),diag))==()


def test_invalid_placement_geometry_remains_inspectable_in_json():
    pages,diag=build()
    note=diag.notes[0]
    loc=replace(note.content[0],bbox=(1,2,3,4))
    note=replace(note,content=(loc,),segments=(replace(note.segments[0],lines=(loc,)),))
    data=projection_payload(project_notes(pages,replace(diag,notes=(note,))))
    rejected=data["structured"]["notes"][0]
    assert rejected["content"][0]["unverified_geometry"]["bbox"]==(1,2,3,4)
    assert rejected["unmapped_candidate_text"]==note.original_text


@pytest.fixture(scope="module")
def old_fixtures(tmp_path_factory):
    root=tmp_path_factory.mktemp("projection-regressions")
    for module,folder,args in [("m25_note_fixtures","legacy",["--diagnostics"]),
            ("m25_note_content_fixtures","content",[]),("m25_note_link_fixtures","links",[])]:
        subprocess.run([sys.executable,"-m","tests."+module,str(root/folder),*args],
                       check=True,capture_output=True,timeout=60)
    return root


def test_existing_63_pdf_fixtures_are_reversible_without_source_or_detector_mutation(old_fixtures):
    from experiments.m25_note_detection import read_evidence
    from pdf_annotator.domain.note_detection import detect_notes
    paths=list(old_fixtures.glob("*/*.pdf"))
    assert len(paths)==63
    for path in paths:
        before=path.read_bytes()
        pages=read_evidence(path)
        diag=detect_notes(pages)
        snapshot=diag.json(pages)
        result=project_notes(pages,diag)
        assert reconstruct_native(result)==tuple((p.page,p.native_text) for p in pages),path.name
        assert diag.json(pages)==snapshot and path.read_bytes()==before
        assert json.loads(snapshot)==json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))


def test_offline_cli_reuses_extraction_and_protects_source(old_fixtures,tmp_path):
    source=old_fixtures/"content"/"three_page_continuation.pdf"
    before=source.read_bytes()
    output=tmp_path/"projection.json"
    command=[sys.executable,"-m","experiments.m25_note_projection",str(source),str(output)]
    subprocess.run(command,check=True,capture_output=True,timeout=60)
    data=json.loads(output.read_text(encoding="utf-8"))
    assert data["statistics"]["admitted"]==1
    assert len(data["structured"]["notes"][0]["segments"])==3
    bad=subprocess.run(command[:-1]+[str(source)],capture_output=True,timeout=30)
    assert bad.returncode!=0 and source.read_bytes()==before
    alias=tmp_path/"alias.pdf"
    alias.hardlink_to(source)
    assert subprocess.run(command[:-1]+[str(alias)],capture_output=True,timeout=30).returncode!=0
    assert source.read_bytes()==before


def test_projection_domain_imports_no_pdf_qt_or_docx():
    code="import sys; import pdf_annotator.domain.note_projection_json; assert not any(n.startswith(('pymupdf','fitz','PySide6','docx')) for n in sys.modules)"
    subprocess.run([sys.executable,"-c",code],check=True,capture_output=True,timeout=30)
