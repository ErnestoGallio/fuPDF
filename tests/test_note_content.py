from dataclasses import replace
import json
import subprocess
import sys

import pytest

from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_evidence import NativeLine, NativeSpan, PageEvidence


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    root=tmp_path_factory.mktemp("note-content")
    subprocess.run([sys.executable,"-m","tests.m25_note_content_fixtures",str(root)],
                   check=True,capture_output=True,timeout=60)
    return root


def read(samples,name):
    return json.loads((samples/(name+".json")).read_text(encoding="utf-8"))


def test_author_initial_is_content_without_new_identity(samples):
    data=read(samples,"author_initial")
    assert len(data["notes"])==1
    assert len(data["notes"][0]["content"])==2
    assert "D. Scrittrice" in data["notes"][0]["original_text"]


def test_internal_article_numbers_do_not_open_new_notes(samples):
    data=read(samples,"internal_numbering")
    assert len(data["notes"])==1
    note=data["notes"][0]
    assert len(note["content"])==4
    assert note["paragraph_starts"]==[0,1,3]
    assert note["internal_list_items"]==[1,3]
    assert all(r["label"]=="1" for r in data["references"])


def test_real_consecutive_markers_win_over_open_quote(samples):
    data=read(samples,"consecutive_notes")
    assert [n["label"] for n in data["notes"]]==["1","2"]
    assert all(len(n["content"])==1 for n in data["notes"])


def test_paragraph_without_extra_leading(samples):
    note=read(samples,"same_leading_paragraphs")["notes"][0]
    assert note["paragraph_starts"]==[0,1]
    assert len(note["content"])==3


@pytest.mark.parametrize("name,pages",[("continuation",[1,2]),
                                    ("continuation_before_new_note",[1,2]),
                                    ("three_page_continuation",[1,2,3])])
def test_segments_own_continuations_and_keep_one_logical_id(samples,name,pages):
    data=read(samples,name)
    note=data["notes"][0]
    assert [s["page"] for s in note["segments"]]==pages
    assert note["logical_id"]=="note:000001"
    assert all(s["text_source"]==data["text_source"] for s in note["segments"])
    assert [s["relation"] for s in note["segments"]]==["initial"]+["continuation"]*(len(pages)-1)
    assert note["paragraph_starts"]==[0]  # no paragraph merely at page break
    if "new_note" in name:
        assert [n["label"] for n in data["notes"]]==["1","2"]
        assert len(data["notes"][1]["segments"])==1
        assert "Una nuova nota" not in note["original_text"]
        assert note["content_integrity"]=="bounded"


@pytest.mark.parametrize("name",["top_page_body","ambiguous_continuation","unfinished_document"])
def test_unsupported_continuity_does_not_steal_body_or_guess(samples,name):
    data=read(samples,name)
    note=data["notes"][0]
    assert len(note["segments"])==1
    assert note["content_integrity"]=="potentially_partial"
    assert note["status"]=="recognizable"  # separate from content integrity


def test_integrity_marks_compatible_text_lost_after_a_gap(samples):
    note=read(samples,"uncertain_gap")["notes"][0]
    assert note["content_integrity"]=="potentially_partial"
    assert "unassigned_compatible_text_after_tail" in note["integrity_evidence"]


def test_no_anomaly_is_not_proof_of_completeness(samples):
    note=read(samples,"unproved_complete")["notes"][0]
    assert note["status"]=="recognizable"
    assert note["content_integrity"]=="undetermined"
    assert "no_absolute_completeness_claim" in note["integrity_evidence"]


def test_small_body_quote_is_not_promoted_to_cross_page_note(samples):
    data=read(samples,"body_quote_not_continuation")
    assert len(data["notes"])==1  # existing initial candidate remains diagnostic
    assert len(data["notes"][0]["segments"])==1
    assert "segue un altro" not in data["notes"][0]["original_text"]
    assert data["notes"][0]["content_integrity"]=="potentially_partial"


def test_wrapped_legal_number_is_content_but_next_raised_note_is_distinct(samples):
    data=read(samples,"numeric_citation")
    assert [n["label"] for n in data["notes"]]==["1","2"]
    assert len(data["notes"][0]["content"])==2
    assert "731 recante" in data["notes"][0]["original_text"]
    assert len(data["notes"][1]["content"])==1


def test_no_notes_and_restart(samples):
    assert read(samples,"no_notes")["notes"]==[]
    data=read(samples,"chapter_restart")
    assert [n["label"] for n in data["notes"]]==["1","1"]
    assert [n["logical_id"] for n in data["notes"]]==["note:000001","note:000002"]
    assert all(len(n["segments"])==1 for n in data["notes"])


def test_all_fixture_text_and_ownership_exact(samples):
    for path in samples.glob("*.json"):
        data=json.loads(path.read_text(encoding="utf-8"))
        pages={p["page"]:p["native_text"] for p in data["pages"]}
        owned=set()
        for note in data["notes"]:
            parts=[]
            for line in note["content"]:
                identity=(line["page"],line["block"],line["line"])
                assert identity not in owned,(path.name,identity)
                owned.add(identity)
                a,b=line["native_range"]
                parts.append(pages[line["page"]][a:b])
            assert "\n".join(parts)==note["original_text"]
            assert [line for segment in note["segments"] for line in segment["lines"]]==note["content"]


def test_schema_projection_and_explicit_cli_version(samples,tmp_path):
    output=tmp_path/"legacy.json"
    subprocess.run([sys.executable,"-m","experiments.m25_note_detection",str(samples/"continuation.pdf"),
                    str(output),"--schema-version","1"],check=True,capture_output=True,timeout=30)
    data=json.loads(output.read_text(encoding="utf-8"))
    assert data["schema_version"]==1 and "continuations" not in data
    assert "content_integrity" not in data["notes"][0]
    assert len(data["notes"][0]["content"])==2
    bad=subprocess.run([sys.executable,"-m","experiments.m25_note_detection",str(samples/"continuation.pdf"),
                        str(output),"--schema-version","3"],capture_output=True,timeout=30)
    assert bad.returncode!=0


def test_identity_independent_of_physical_page_and_unresolved_native_mapping():
    def line(page,block,text,y,size,start,small_marker=False):
        spans=(NativeSpan(0,1,6,"Times",0,y-3),NativeSpan(1,len(text),size,"Times",0,y)) if small_marker else (
            NativeSpan(0,len(text),size,"Times",0,y),)
        return NativeLine(page,block,0,text,(50,y,400,y+size),size,spans,(None,)*len(text),start)
    body="Questo corpo principale contiene molte parole."
    first=PageEvidence(1,600,800,"",(line(1,0,body,100,12,0),line(1,1,"1 Questa nota prosegue",600,9,50,True)))
    second=PageEvidence(2,600,800,"",(line(2,0,body,100,12,0),line(2,1,"il testo nella regione delle note.",600,9,None)),mapping_exact=False)
    result=detect_notes((first,second))
    assert result.notes[0].content_integrity=="potentially_partial"
    assert len(result.notes[0].segments)==1 and len(result.continuations)==1
    assert result.continuations[0].status=="unresolved"
    shifted=replace(first,page=4,lines=tuple(replace(l,page=4) for l in first.lines))
    assert detect_notes((shifted,)).notes[0].logical_id==result.notes[0].logical_id


def test_two_overlaid_native_lanes_cannot_choose_continuation_owner():
    def line(page,block,text,y,size,marker=False):
        spans=(NativeSpan(0,1,6,"Times",0,y-3),NativeSpan(1,len(text),size,"Times",0,y)) if marker else (
            NativeSpan(0,len(text),size,"Times",0,y),)
        return NativeLine(page,block,0,text,(50,y,400,y+size),size,spans,(None,)*len(text),0)
    def page(number,lines):
        cursor=0
        bound=[]
        for value in lines:
            bound.append(replace(value,native_start=cursor))
            cursor+=len(value.text)+1
        return PageEvidence(number,600,800,"".join(l.text+"\n" for l in bound),tuple(bound))
    body="Questo corpo principale contiene diverse parole."
    first=page(1,[line(1,0,body,100,12),line(1,1,"1 Questa nota rimane aperta",600,9,True),
                  line(1,2,"2 Questa altra nota rimane aperta",600,9,True)])
    second=page(2,[line(2,0,body,100,12),line(2,1,"una prosecuzione con proprieta non decidibile.",600,9)])
    result=detect_notes((first,second))
    assert len(result.notes)==2 and len(result.continuations)==1
    assert len(result.continuations[0].note_candidates)==2
    assert all(len(n.segments)==1 and n.content_integrity=="potentially_partial" for n in result.notes)
