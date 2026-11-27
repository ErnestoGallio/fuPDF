from dataclasses import asdict, replace
import json
import subprocess
import sys

import pytest

from pdf_annotator.domain.normalization_ledger import (
    NativeLineOrigin, NativePiece, NativeRange, NativeTextSource, NormalizationLedger,
    TextRange, ledger_diagnostic, native_origins, validate_ledger,
)
from pdf_annotator.domain.structured_text import PageText, normalize_page_text
from pdf_annotator.domain.text_batching import reconstruct_paragraphs, build_batches, batches_payload


def normalize(raw, *, breaks=(), protected=(), page=1, ledger=None):
    ledger=ledger if ledger is not None else NormalizationLedger()
    trace=ledger.page_trace(page,raw,native=NativeTextSource(page,raw))
    text=normalize_page_text(raw,paragraph_breaks=frozenset(breaks),protected_breaks=frozenset(protected),trace=trace)
    ordinary=normalize_page_text(raw,paragraph_breaks=frozenset(breaks),protected_breaks=frozenset(protected))
    assert text==ordinary
    validate_ledger(ledger,expected={ledger.page_units[page]:ordinary})
    return ledger,PageText(page,text)


@pytest.mark.parametrize("raw,breaks,protected",[
    ("unchanged",(),()),("a  b",(),()),("a     \nb",(),()),
    ("a \r\nb",(),()),("a\vb\fb\x85c\u2028d\u2029e",(),()),
    ("ana- \n liz-\nzare",(),()),("ab-\ncd",(3,),()),
    ("a \nb",(),(2,)),(" \t\n",(),()),("",(),()),
    ("a  \n  b \n",(3,8),()),("a\n \n b \n",(1,3,7),()),
    ("   a\nb",(4,),()),("same\nsame",(),()),("e\u0300 😀 \ufffd",(),()),
])
def test_normalization_operations_replay_without_changing_text(raw,breaks,protected):
    ledger,page=normalize(raw,breaks=breaks,protected=protected)
    assert ledger.units[ledger.page_units[1]].root_text is None
    assert all(u.root_text is None for u in ledger.units.values() if u.kind not in ("native_page",))
    repeated=normalize(raw,breaks=breaks,protected=protected)[0]
    assert ledger.units==repeated.units and ledger.sources==repeated.sources
    assert ledger.stages==repeated.stages and ledger.operations==repeated.operations
    assert ledger_diagnostic(ledger)==ledger_diagnostic(repeated)
    assert "native_text" not in json.dumps(ledger_diagnostic(ledger))


def test_syllable_composition_preserves_exact_discontinuous_origins():
    ledger,page=normalize("ab- \n cd-\nef")
    assert page.text=="abcdef"
    parts=native_origins(ledger,TextRange(ledger.page_units[1],0,6))
    assert [(n.start,n.end) for p in parts for n in p.native]==[(0,2),(6,8),(10,12)]
    removed=[s for o in ledger.operations if o.mode=="delete" for s in o.inputs]
    assert sum(s.end-s.start for s in removed)==6
    assert all(len(p.operations)>=2 for p in parts)


def test_repeated_text_cannot_bind_to_first_equal_substring():
    ledger,page=normalize("same\nsame")
    parts=native_origins(ledger,TextRange(ledger.page_units[1],5,9))
    assert [(n.start,n.end) for p in parts for n in p.native]==[(5,9)]
    synthetic=native_origins(ledger,TextRange(ledger.page_units[1],4,5))
    assert synthetic[0].synthetic and not synthetic[0].native
    assert synthetic[0].context==(TextRange("page:1:native",4,5),)


def test_collapsed_boundary_space_is_synthetic_with_deleted_context():
    ledger,page=normalize("a    \r\nb")
    assert page.text=="a b"
    contribution=native_origins(ledger,TextRange(ledger.page_units[1],1,2))[0]
    assert contribution.synthetic and contribution.native==()
    assert contribution.context==(TextRange("page:1:native",1,7),)
    assert any(o.kind=="ordinary_trailing_space_removed" and o.inputs==(TextRange("page:1:native",1,5),)
               and o.output.start==o.output.end==1 for o in ledger.operations)


def test_unicode_units_are_code_points_and_never_repaired():
    ledger,page=normalize("e\u0300 😀 \ufffd")
    assert len(page.text)==6
    for a,b in ((0,2),(3,4),(5,6)):
        origins=native_origins(ledger,TextRange(ledger.page_units[1],a,b))
        assert [(n.start,n.end) for p in origins for n in p.native]==[(a,b)]


def test_paragraphs_cross_pages_with_exact_native_and_synthetic_provenance():
    ledger=NormalizationLedger()
    _,one=normalize("one",ledger=ledger)
    _,two=normalize("two\n",page=2,ledger=ledger,breaks=(3,))
    pages=(one,two)
    ordinary=reconstruct_paragraphs(pages)
    result=reconstruct_paragraphs(pages,ledger=ledger)
    assert result==ordinary and result.paragraphs[0].text=="one two"
    unit=ledger.paragraph_units[1]
    validate_ledger(ledger,expected={unit:ordinary.paragraphs[0].text})
    parts=native_origins(ledger,TextRange(unit,0,7))
    assert [(n.page,n.start,n.end) for p in parts for n in p.native]==[(1,0,3),(2,0,3)]
    synthetic=[p for p in parts if p.synthetic]
    assert len(synthetic)==1 and synthetic[0].output==TextRange(unit,3,4)
    assert synthetic[0].native==()
    batches=build_batches(result.paragraphs)
    assert batches[0].paragraphs[0] is result.paragraphs[0]
    assert batches_payload(batches)==batches_payload(build_batches(ordinary.paragraphs))


def test_lf_and_whitespace_omissions_are_exclusions_not_normalization_deletions():
    pages=(PageText(1,"A\n \t\nB"),PageText(2,""))
    ledger=NormalizationLedger()
    result=reconstruct_paragraphs(pages,ledger=ledger)
    validate_ledger(ledger,expected={ledger.paragraph_units[p.id]:p.text for p in result.paragraphs})
    assert [p.text for p in result.paragraphs]==["A","B"]
    assert not any(o.mode=="delete" for o in ledger.operations)
    assert {o.kind for o in ledger.operations if o.mode=="exclude"}=={
        "lf_is_structural_delimiter","omitted_whitespace_paragraph"}
    provenance=native_origins(ledger,TextRange(ledger.paragraph_units[1],0,1))
    assert not provenance[0].native
    assert provenance[0].unresolved==("normalized_json_has_no_native_ledger",)


@pytest.mark.parametrize("text,pages",[("",0),("",1)])
def test_empty_reconstruction(text,pages):
    ledger=NormalizationLedger()
    result=reconstruct_paragraphs((PageText(1,text),) if pages else (),ledger=ledger)
    assert not result.paragraphs
    validate_ledger(ledger)


def relation_ledger(output="XYZ"):
    ledger=NormalizationLedger()
    source=NativeTextSource(1,"aa---bb")
    ledger.sources[1]=source
    ledger.unit("fragment","fragment","aabb",root=True,native=(
        NativePiece(0,2,NativeRange(1,0,2)),NativePiece(2,4,NativeRange(1,5,7))))
    ledger.unit("expanded","derived",output)
    ledger.stage("relation","test.explicit_relation",inputs=("fragment",),outputs=("expanded",))
    ledger.emit("relation","explicit_many_to_many",(TextRange("fragment",0,2),TextRange("fragment",2,4)),
                TextRange("expanded",0,len(output)),"replace",generated=output)
    return ledger


@pytest.mark.parametrize("output",["X","XYZ","longer output"])
def test_general_cardinalities_and_discontinuous_native_domain(output):
    ledger=relation_ledger(output)
    validate_ledger(ledger,expected={"expanded":output})
    origins=native_origins(ledger,TextRange("expanded",0,1))
    assert [(n.start,n.end) for n in origins[0].native]==[(0,2),(5,7)]
    assert not any(o.mode=="delete" for o in ledger.operations) # source[2:5] never entered the processed unit


def test_successive_opaque_and_copy_transformations_compose_without_realigning():
    ledger=relation_ledger("XY")
    ledger.unit("final","derived","Y")
    ledger.stage("next","test.next",inputs=("expanded",),outputs=("final",))
    ledger.emit("next","remove_first",(TextRange("expanded",0,1),),TextRange("final",0,0),"delete")
    ledger.emit("next","keep_second",(TextRange("expanded",1,2),),TextRange("final",0,1),"copy")
    validate_ledger(ledger,expected={"final":"Y"})
    origin=native_origins(ledger,TextRange("final",0,1))[0]
    assert [(n.start,n.end) for n in origin.native]==[(0,2),(5,7)]
    assert origin.operations==(1,3)


@pytest.mark.parametrize("kind",["missing","overlap","outside","input","synthetic","context","hash","native","anchor","cycle","id"])
def test_validator_detects_corrupt_ledgers(kind):
    ledger,page=normalize("same\nsame")
    if kind=="missing": ledger.operations.pop()
    if kind=="overlap": ledger.operations[0]=replace(ledger.operations[0],inputs=(TextRange("page:1:native",0,5),))
    if kind=="outside": ledger.operations[0]=replace(ledger.operations[0],output=TextRange("page:1:lines",0,100))
    if kind=="input": ledger.operations[0]=replace(ledger.operations[0],inputs=(TextRange("unknown",0,4),))
    if kind=="synthetic": ledger.operations[2]=replace(ledger.operations[2],generated="xx")
    if kind=="context": ledger.operations[2]=replace(ledger.operations[2],context=())
    if kind=="hash": ledger.units[ledger.page_units[1]]=replace(ledger.units[ledger.page_units[1]],sha256_utf8="bad")
    if kind=="native":
        u=ledger.units["page:1:native"]
        ledger.units[u.id]=replace(u,native=(NativePiece(0,4,NativeRange(1,5,9)),NativePiece(4,9,NativeRange(1,4,9))))
    if kind=="anchor": ledger.operations[1]=replace(ledger.operations[1],output=replace(ledger.operations[1].output,start=5,end=5))
    if kind=="cycle":
        s=next(iter(ledger.stages))
        ledger.stages[s]=replace(ledger.stages[s],inputs=("page:1:lines",))
    if kind=="id": ledger.operations[0]=replace(ledger.operations[0],id=True)
    with pytest.raises(ValueError): validate_ledger(ledger)


def test_known_block_line_metadata_and_forged_repeated_binding():
    raw="same\nsame"
    source=NativeTextSource(1,raw,(NativeLineOrigin(5,0,0,4),NativeLineOrigin(9,0,5,9)))
    ledger=NormalizationLedger()
    text=normalize_page_text(raw,trace=ledger.page_trace(1,raw,native=source))
    validate_ledger(ledger,expected={ledger.page_units[1]:text})
    assert native_origins(ledger,TextRange(ledger.page_units[1],5,9))[0].native[0].block==9
    root=ledger.units["page:1:native"]
    first=replace(root.native[0],native=replace(root.native[0].native,start=5,end=9,block=9))
    ledger.units[root.id]=replace(root,native=(first,*root.native[1:]))
    with pytest.raises(ValueError): validate_ledger(ledger)


def test_disabled_path_does_not_construct_trace_or_change_public_dtos(monkeypatch):
    import pdf_annotator.domain.normalization_trace as tracing
    def forbidden(*args,**kwargs): raise AssertionError("Tracing must remain disabled")
    monkeypatch.setattr(tracing,"PageNormalizationTrace",forbidden)
    monkeypatch.setattr(tracing,"ParagraphReconstructionTrace",forbidden)
    assert normalize_page_text("a\nb")=="a b"
    result=reconstruct_paragraphs((PageText(1,"a\nb"),))
    assert set(asdict(result))=={"paragraphs","omitted_whitespace"}
    assert set(asdict(result.paragraphs[0]))=={"id","text","portions","separators"}


def test_mismatching_normalized_input_is_explicit_error():
    ledger,page=normalize("a")
    with pytest.raises(ValueError): reconstruct_paragraphs((PageText(1,"b"),),ledger=ledger)
    with pytest.raises(ValueError): validate_ledger(ledger,expected={ledger.page_units[1]:"wrong"})


@pytest.mark.parametrize("mismatch",["native","layout"])
def test_worker_declares_missing_native_or_line_binding_without_alignment(mismatch):
    # Adapter imports stay in a separate owner process; never contaminate the
    # GUI/test process or weaken its existing no-PyMuPDF-import guard.
    code=r'''
import sys
from pdf_annotator.worker import structured_text as worker
from pdf_annotator.domain.normalization_ledger import NormalizationLedger,NativeRange,TextRange,native_origins,validate_ledger
from pdf_annotator.domain.structured_text import normalize_page_text
mismatch=sys.argv[1]
class TextPage:
 def extractText(self,*,sort): return "different\n" if mismatch=="native" else "same\n"
 def extractWORDS(self): return []
 def extractDICT(self,*,sort):
  return {"blocks":[{"type":0,"number":9,"lines":[{"spans":[{"text":"wrong","size":10}],
    "bbox":(0,0,40,12),"dir":(1,0)}]}]}
class Page:
 def get_text(self,*args,**kwargs): return "same\n"
class Document:
 page_count=1
 def load_page(self,index): return Page()
worker.base_textpage=lambda *args:TextPage()
ledger=NormalizationLedger()
page=worker.extract_page(Document(),0,ledger=ledger)
validate_ledger(ledger,expected={ledger.page_units[1]:normalize_page_text("same\n")})
origin=native_origins(ledger,TextRange(ledger.page_units[1],0,4))[0]
if mismatch=="native":
 assert origin.native==() and origin.unresolved==("native_text_contract_mismatch",)
 assert ledger.sources=={}
else:
 assert origin.native==(NativeRange(1,0,4),)
 assert origin.unresolved==("native_line_binding_unavailable",)
 assert ledger.sources[1].lines==()
'''
    subprocess.run([sys.executable,"-c",code,mismatch],check=True,capture_output=True,timeout=30)


def test_reordering_equal_m24_source_text_is_detected_even_when_output_matches():
    ledger,page=normalize("same\nsame")
    one=ledger.operations[0]
    last=ledger.operations[3]
    ledger.operations[0]=replace(one,inputs=last.inputs)
    ledger.operations[3]=replace(last,inputs=one.inputs)
    with pytest.raises(ValueError,match="reordered"):
        validate_ledger(ledger,expected={ledger.page_units[1]:page.text})


def test_domain_ledger_does_not_import_pdf_qt_or_docx():
    code="import sys; import pdf_annotator.domain.normalization_ledger; assert not any(n.startswith(('pymupdf','fitz','PySide6','docx')) for n in sys.modules)"
    subprocess.run([sys.executable,"-c",code],check=True,capture_output=True,timeout=30)
