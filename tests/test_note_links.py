from dataclasses import replace
import json
import subprocess
import sys

import pytest

from pdf_annotator.domain.note_evidence import NativeLine, NativeSpan, PageEvidence, placement, NoteCandidate, ReferenceCandidate
from pdf_annotator.domain.note_links import refine_editorial_evidence


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    root=tmp_path_factory.mktemp("note-links")
    subprocess.run([sys.executable,"-m","tests.m25_note_link_fixtures",str(root)],
                   check=True,capture_output=True,timeout=60)
    return root


def read(samples,name):
    return json.loads((samples/(name+".json")).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name,evidence",[("year_marker","dated_prose_context"),
                                        ("legal_marker","legal_identifier_context")])
def test_raised_numeric_citations_require_convergent_context(samples,name,evidence):
    data=read(samples,name)
    note,ref=data["notes"][0],data["references"][0]
    assert note["status"]==ref["link_status"]==ref["status"]=="recognizable"
    assert evidence in ref["evidence"] and "supported_numeric_citation_marker" in ref["evidence"]
    assert ref["note_candidates"]==[note["id"]]


@pytest.mark.parametrize("name",["true_exponent","year_shaped_power"])
def test_real_powers_not_linked_even_with_matching_note(samples,name):
    data=read(samples,name)
    assert data["notes"]
    assert all(r["link_status"]=="unresolved" and not r["note_candidates"] for r in data["references"])
    assert all("mathematical_context_veto" in r["evidence"] for r in data["references"])


@pytest.mark.parametrize("name",["unmatched_superscript","numeric_suffix_without_citation_context"])
def test_numeric_marker_alone_or_matching_label_alone_does_not_resolve(samples,name):
    ref=read(samples,name)["references"][0]
    assert ref["link_status"]=="unresolved"
    assert "supported_numeric_citation_marker" not in ref["evidence"]


def test_bibliographic_content_is_not_a_veto_with_editorial_evidence(samples):
    data=read(samples,"bibliographic_footnote")
    note=data["notes"][0]
    assert note["status"]=="recognizable"
    assert "possible_bibliographic_entry" in note["evidence"]  # source fact retained
    assert "bibliographic_or_legal_citation_inside_note" in note["evidence"]
    assert data["references"][0]["link_status"]=="recognizable"


def test_autonomous_bibliography_does_not_gain_note_certainty(samples):
    data=read(samples,"standalone_bibliography")
    assert all(n["status"]!="recognizable" for n in data["notes"])
    assert all(not n["reference_candidates"] for n in data["notes"])


def test_sentence_about_references_is_not_a_bibliography_heading(samples):
    data=read(samples,"ordinary_reference_sentence")
    assert data["notes"][0]["status"]=="recognizable"
    assert data["references"][0]["link_status"]=="recognizable"
    assert "candidate_within_bibliography_section" not in data["notes"][0]["evidence"]


def test_chapter_restart_uses_scope_and_multiple_references_remain_allowed(samples):
    data=read(samples,"chapter_restarts")
    assert len(data["notes"])==2
    assert data["notes"][0]["scope"]!=data["notes"][1]["scope"]
    assert all(r["link_status"]=="recognizable" for r in data["references"])
    for note,ref in zip(data["notes"],data["references"]):
        assert ref["note_candidates"]==[note["id"]]
    data=read(samples,"repeated_references")
    assert len(data["notes"])==1 and len(data["references"])==2
    assert all(r["note_candidates"]==[data["notes"][0]["id"]] for r in data["references"])


def test_late_native_heading_does_not_veto_unique_same_page_footnote(samples):
    data=read(samples,"late_native_heading")
    assert len(data["notes"])==len(data["references"])==2
    for note,ref in zip(data["notes"],data["references"]):
        assert ref["page"]==note["page"]
        assert ref["link_status"]=="recognizable"
        assert ref["note_candidates"]==[note["id"]]
    assert "native_heading_scope_mismatch_same_page_footnote" in data["references"][1]["evidence"]


@pytest.mark.parametrize("name",["two_equal_labels","genuinely_ambiguous"])
def test_competing_plausible_destinations_stay_ambiguous(samples,name):
    data=read(samples,name)
    ref=data["references"][0]
    assert ref["status"]=="recognizable" and ref["link_status"]=="ambiguous"
    assert len(ref["note_candidates"])==2


def test_short_context_requires_adjacent_native_prose(samples):
    ref=read(samples,"short_context")["references"][0]
    assert ref["link_status"]=="recognizable"
    assert any(e.startswith("adjacent_native_prose:") for e in ref["evidence"])
    ref=read(samples,"disconnected_short_context")["references"][0]
    assert ref["link_status"]=="ambiguous"
    assert not any(e.startswith("adjacent_native_prose:") for e in ref["evidence"])


@pytest.mark.parametrize("name",["ordinary_baseline_number","no_notes"])
def test_ordinary_numbers_do_not_become_references(samples,name):
    assert read(samples,name)["references"]==[]
    if name=="no_notes":
        assert read(samples,name)["notes"]==[]


def test_native_marker_positions_and_ownership_preserved(samples):
    for path in samples.glob("*.json"):
        data=json.loads(path.read_text(encoding="utf-8"))
        pages={p["page"]:p["native_text"] for p in data["pages"]}
        owned=set()
        for note in data["notes"]:
            for loc in note["content"]:
                k=(loc["page"],loc["block"],loc["line"])
                assert k not in owned
                owned.add(k)
        for ref in data["references"]:
            a,b=ref["visible_label"]["native_range"]
            assert pages[ref["page"]][a:b]==ref["original_text"]
            assert ref["insertion_offset"]==a


def test_integrity_is_not_promotion_evidence_and_content_objects_are_reused():
    text="Questo corpo contiene un riferimento1"
    line=NativeLine(1,0,0,text,(50,100,400,115),12,
                    (NativeSpan(0,len(text)-1,12,"Times",0,112),NativeSpan(len(text)-1,len(text),7,"Times",1,108)),
                    (None,)*len(text),0)
    value="1 Un libro, 2001; p. 5."
    foot=NativeLine(1,1,0,value,(50,600,300,610),9,
                    (NativeSpan(0,1,6,"Times",0,605),NativeSpan(1,len(value),9,"Times",0,608)),
                    (None,)*len(value),100)
    note=NoteCandidate("n","footnote",1,value,"1",placement(foot,0,1),(placement(foot),),(0,),
                        ("smaller_than_body","below_body_in_overlapping_lane","possible_bibliographic_entry"),"ambiguous")
    ref=ReferenceCandidate("r",1,"1","1",placement(line,len(text)-1),len(text)-1,None,text,
                            ("small_elevated_span","prose_context"),"recognizable")
    page=PageEvidence(1,600,800,"",(line,foot))
    outputs=[]
    for state in ("bounded","potentially_partial","undetermined"):
        original=replace(note,content_integrity=state)
        refined,_=refine_editorial_evidence([original],[ref],(page,))
        outputs.append(refined[0].status)
        assert refined[0].content is original.content
        assert refined[0].segments is original.segments
        assert refined[0].content_integrity==state
    assert len(set(outputs))==1
