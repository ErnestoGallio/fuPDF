import pytest
from dataclasses import replace

from pdf_annotator.domain.editorial_classification import classify_editorial
from pdf_annotator.domain.note_projection import NativeInterval, UncertainResidual
from tests.test_editorial_layout import WRAP, body_row, page, rebuild


def prose(y=210):
    return [body_row(WRAP, y + 14*i) for i in range(4)]


def test_classifies_late_heading_caption_and_prose_by_native_provenance():
    opening = page(1, [
        *prose(),
        ("Figura: Didascalia autonoma.", 60, 370, 290, 2),
        ("Titolo del paragrafo", 60, 184, 190, 16),
    ])
    source = rebuild(opening)
    result = classify_editorial(source)
    assert result.source is source
    assert any(e.role == "heading" and result.text(e).strip() == "Titolo del paragrafo"
               for e in result.elements)
    assert any(e.role == "caption" and result.text(e).strip() == "Figura: Didascalia autonoma."
               for e in result.elements)
    assert any(e.role == "paragraph" and WRAP in result.text(e) for e in result.elements)
    for para in source.body.paragraphs:
        views = [e for e in result.elements if e.paragraph is para]
        assert "".join(result.text(e) for e in views) == para.text
        assert all(e.provenance is source.provenance[para.id-1] for e in views)


def test_marginal_recurrence_and_alternating_roman_folios_do_not_change_text():
    pages = [
        page(i,[body_row("Volume storico del secolo",50,60 if i%2 else 400,180 if i%2 else 520),
                *prose(),body_row(mark,749,540,558)])
        for i,mark in enumerate(("iv","v","vi"),1)
    ]
    source = rebuild(*pages)
    result = classify_editorial(source)
    assert [result.text(e).strip() for e in result.elements if e.role == "page_number"] == ["iv","v","vi"]
    assert [result.text(e).strip() for e in result.elements if e.role == "running_header"] == [
        "Volume storico del secolo",
    ] * 3
    assert not any(e.note_intervals for e in result.elements)
    assert result.source.body is source.body and result.source.ledger is source.ledger


def test_inline_figure_reference_and_single_short_margin_do_not_force_visual_roles():
    opening = page(1, [
        body_row("Saggio breve isolato",45,50,170),
        body_row("La Figura 17 mostra un riferimento dentro la prosa",210),
        *prose(224),
    ])
    result = classify_editorial(rebuild(opening))
    assert {e.role for e in result.elements} <= {"paragraph","unknown"}
    assert any(e.role == "paragraph" and "Figura 17" in result.text(e) for e in result.elements)


def test_requires_the_explicit_m26_layout():
    with pytest.raises(ValueError, match="requires"):
        classify_editorial(rebuild(page(1,prose()),layout=False))


def test_folio_progression_takes_priority_over_bold_block_evidence():
    p1 = page(1,[*prose(), body_row("Titolo volume corrente",749,310,465),body_row("12",749,525,542)])
    p2 = page(2,[*prose(), body_row("Titolo volume corrente",749,310,465),body_row("13",749,65,82)])
    source = rebuild(p1,p2)
    hint = source.layout_evidence[0]
    folio = p1[0].lines[-1]
    overridden = replace(hint,autonomous=((folio.native_start,"autonomous_heading_boundary:mock"),))
    result = classify_editorial(replace(source,layout_evidence=(overridden,source.layout_evidence[1])))
    assert [result.text(e).strip() for e in result.elements if e.role=="page_number"] == ["12","13"]


def test_short_native_tail_inherits_only_inside_same_supported_paragraph():
    evidence, ctx = page(1,[*prose(), body_row("coda breve.",266, right=125)], (4,))
    lines = tuple(replace(l, block=0, line=i) for i,l in enumerate(evidence.lines))
    origins = tuple(replace(l, block=0, line=i) for i,l in enumerate(ctx.source.lines))
    source = rebuild((replace(evidence,lines=lines),replace(ctx,source=replace(ctx.source,lines=origins))))
    result = classify_editorial(source)
    assert len(result.elements) == 1 and result.elements[0].role == "paragraph"
    assert result.text(result.elements[0]).endswith("coda breve.")
    tail = lines[-1]
    uncertain = UncertainResidual(NativeInterval(1,tail.native_start,tail.native_start+len(tail.text)),(),("fixture",))
    marked = classify_editorial(replace(source,projection=replace(source.projection,uncertain=(uncertain,))))
    assert [e.role for e in marked.elements] == ["paragraph", "unknown"]
    linewise = classify_editorial(rebuild((evidence,ctx)))
    assert len(linewise.elements) == 1 and linewise.elements[0].role == "paragraph"
    independent = classify_editorial(rebuild(page(1,[*prose(),body_row("coda breve.",280,right=125)],(4,))))
    assert independent.elements[-1].role == "unknown"


def test_sparse_folio_requires_both_dense_anchors_and_does_not_join_prose():
    left = page(1,[*prose(),body_row("7",749,60,74)])
    image = page(2,[body_row("8",749,535,550)])
    right = page(3,[body_row("9",749,60,74),*prose()])
    result = classify_editorial(rebuild(left,image,right))
    assert [result.text(e).strip() for e in result.elements if e.role == "page_number"] == ["7","8","9"]
    assert all(p.pages in ((1,),(2,),(3,)) for p in result.source.body.paragraphs)
    unmatched = classify_editorial(rebuild(left,page(2,[body_row("42",749,535,550)]),right))
    assert not any(e.role=="page_number" and unmatched.text(e).strip()=="42" for e in unmatched.elements)
