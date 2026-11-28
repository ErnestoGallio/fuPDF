from dataclasses import replace

import pytest

from pdf_annotator.domain.note_evidence import (
    NativeLine, NativeSpan, NoteCandidate, NoteDiagnostics, NoteSegment, PageEvidence, placement,
)
from pdf_annotator.domain.note_projection import EDITORIAL_POLICY, POLICY_VERSION, project_notes
from pdf_annotator.domain.normalization_ledger import NativeLineOrigin, NativeTextSource, validate_ledger
from pdf_annotator.domain.projected_boundaries import NativeM24Context
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected, validate_projected
from pdf_annotator.domain.text_batching import reconstruct_paragraphs
from pdf_annotator.domain.structured_text import PageText


WRAP = "questa riga contiene parole di prosa nella stessa corsia"


def page(number, rows, breaks=()):
    lines = []
    cursor = 0
    for block, (text, x, y, right, flags) in enumerate(rows):
        lines.append(NativeLine(number, block, 0, text, (x, y, right, y + 11), 11,
            (NativeSpan(0, len(text), 11, "Bold" if flags & 16 else "Body", flags, y + 9),),
            (), cursor, geometry_acquired=False))
        cursor += len(text) + 1
    text = "".join(line.text + "\n" for line in lines)
    native = NativeTextSource(number, text, tuple(NativeLineOrigin(l.block, 0, l.native_start,
        l.native_start + len(l.text)) for l in lines))
    confirmed = frozenset(lines[i].native_start + len(lines[i].text) for i in breaks)
    return PageEvidence(number, 600, 800, text, tuple(lines)), NativeM24Context(native, confirmed, frozenset())


def body_row(text, y, x=60, right=540):
    return text, x, y, right, 0


def rebuild(*pages, layout=True, policy=EDITORIAL_POLICY, diagnostics=NoteDiagnostics((), (), ())):
    evidence, contexts = zip(*pages, strict=True)
    projection = project_notes(evidence, diagnostics, policy=policy)
    return reconstruct_projected(projection, contexts, layout=layout)


def test_late_heading_is_moved_before_prose_with_original_native_range():
    opening = page(1, [
        body_row("Una prima riga introduce il contenuto del paragrafo", 100),
        body_row(WRAP, 114),
        body_row(WRAP + ".", 128),
        ("Titolo del paragrafo", 60, 73, 190, 16),
    ])
    old = rebuild(opening, layout=False)
    result = rebuild(opening)
    assert "Titolo" in old.body.paragraphs[0].text
    assert result.body.paragraphs[0].text == "Titolo del paragrafo"
    assert result.body.paragraphs[1].text.startswith("Una prima riga")
    heading = opening[0].lines[3]
    source, = [n for c in result.provenance[0].contributions for n in c.native]
    assert (source.page, source.start, source.end) == (1, heading.native_start, heading.native_start + len(heading.text))
    assert validate_projected(result)["body_note_overlap"] == 0
    stage = "page:1:editorial-order"
    result.ledger.stages[stage] = replace(result.ledger.stages[stage], phase="m24.reordered")
    with pytest.raises(ValueError, match="reordered"):
        validate_ledger(result.ledger)


def test_two_parallel_lanes_stay_in_native_order_and_are_reported():
    a = [body_row(f"{WRAP} {i}", 80 + i * 14, 50, 270) for i in range(3)]
    b = [body_row(f"{WRAP} {i + 3}", 82 + i * 14, 330, 550) for i in range(3)]
    opening = page(1, b + a)
    old = rebuild(opening, layout=False)
    result = rebuild(opening)
    assert result.body == old.body
    assert any("parallel_text_tracks_without_supported_order" in row.reasons for row in result.boundaries)


def test_sparse_bold_divider_separates_credit_and_fresh_section():
    left = page(1,[body_row(WRAP,120),body_row(WRAP,134),body_row(WRAP+".",148),
                   body_row("Firma Autrice",200,425,540)])
    divider, ctx = page(2,[("Titolo della sezione",220,250,380,16)])
    row, = divider.lines
    divider = replace(divider, lines=(replace(row,size=22,spans=(replace(row.spans[0],size=22),)),))
    opening = page(3,[body_row(WRAP,120),body_row(WRAP,134),body_row(WRAP+".",148)])
    source = rebuild(left,(divider,ctx),opening)
    assert [p.pages for p in source.body.paragraphs] == [(1,),(1,),(2,),(3,)]
    assert source.body.paragraphs[1].text.strip() == "Firma Autrice"
    assert source.body.paragraphs[2].text.strip() == "Titolo della sezione"
    plain = replace(divider,lines=(replace(row,size=22,spans=(replace(row.spans[0],flags=0),)),))
    control = rebuild(left,(plain,ctx),opening)
    assert not control.layout_evidence[1].autonomous


def test_caption_and_motivated_indent_boundaries_preserve_normal_wrapping():
    opening = page(1, [
        ("Figura 1. Didascalia con testo autonomo.", 60, 77, 300, 2),
        body_row("Il primo paragrafo inizia con una riga piena", 101, 78),
        body_row("e termina qui.", 115, right=148),
        body_row("Il nuovo paragrafo ha un rientro ben visibile", 129, 78),
        body_row(WRAP + ".", 143),
    ])
    result = rebuild(opening)
    assert [p.text for p in result.body.paragraphs] == [
        "Figura 1. Didascalia con testo autonomo.",
        "Il primo paragrafo inizia con una riga piena e termina qui.",
        "Il nuovo paragrafo ha un rientro ben visibile " + WRAP + ". ",
    ]


def flow_pages(last, following, *, folios=True):
    left = [body_row("Prima riga con prosa della stessa corsia", 655),
            body_row(WRAP, 669), body_row(last, 683)]
    right = [body_row(following, 73), body_row(WRAP + ".", 87),
             body_row("Un nuovo paragrafo inizia dopo il capoverso", 101, 78), body_row(WRAP, 115)]
    if folios:
        left.insert(0, body_row("7", 749, 520, 532))
        right.insert(0, body_row("8", 749, 520, 532))
    return page(1, left, (len(left)-1,)), page(2, right, (2 if folios else 1,))


def test_folio_remains_correctable_and_outside_continuing_paragraph():
    left, right = flow_pages(WRAP + " senza chiusura", "continua il periodo della pagina precedente")
    result = rebuild(left, right)
    paragraphs = result.body.paragraphs
    continuing, = [p for p in paragraphs if p.pages == (1,2)]
    assert "continua il periodo" in continuing.text
    assert [p.text for p in paragraphs if p.text.isdecimal()] == ["7","8"]
    assert paragraphs[continuing.id].text == "8"
    assert all(n.page in {1, 2} for row in result.provenance for c in row.contributions for n in c.native)


def test_cross_page_discretionary_hyphen_is_removed_and_traced():
    left, right = flow_pages("Una frase ha un termine esplicitamente sillo\xad",
                            "gizzato a cavallo della pagina del testo", folios=False)
    result = rebuild(left, right)
    paragraph, = [p for p in result.body.paragraphs if p.pages == (1,2)]
    assert "sillogizzato" in paragraph.text
    assert any(op.kind == "cross_page_discretionary_hyphen" and op.mode == "delete"
               for op in result.ledger.operations)
    assert validate_projected(result)["body_note_overlap"] == 0
    assert reconstruct_paragraphs((PageText(1,"sillo\xad"),PageText(2,"gizzato"))).paragraphs[0].text == "sillo\xad gizzato"


def test_empty_physical_page_and_heading_stop_unproven_cross_page_merge():
    p1,p2 = flow_pages(WRAP + " senza chiusura", "continua ma una pagina era vuota", folios=False)
    p3 = page(3, [(l.text,l.bbox[0],l.bbox[1],l.bbox[2],0) for l in p2[0].lines])
    result = rebuild(p1,page(2,[]),p3)
    assert not any(len(p.pages)>1 for p in result.body.paragraphs)
    assert any("empty_physical_page_barrier" in r.reasons for r in result.boundaries)
    title = page(2, [("Nuovo capitolo", 60, 60, 170, 16),
                     *(body_row(WRAP, 100 + i * 14) for i in range(4))])
    result = rebuild(p1,title)
    assert not any(len(p.pages)>1 for p in result.body.paragraphs)


def test_note_between_adjacent_prose_lines_does_not_create_a_hard_boundary():
    source, context = page(1, [
        body_row(WRAP, 86), body_row(WRAP + " e il ragionamento", 100),
        ("1 Testo della nota separata.", 60, 670, 245, 0),
        body_row("prosegue sulla riga successiva della stessa corsia", 114), body_row(WRAP + ".", 128),
    ])
    n = source.lines[2]
    n = replace(n, size=9, spans=(NativeSpan(0,1,6,"Body",1,673),
                                   NativeSpan(1,len(n.text),9,"Body",0,679)))
    source = replace(source, lines=source.lines[:2] + (n,) + source.lines[3:])
    content = (placement(n),)
    note = NoteCandidate("n","footnote",1,n.text,"1",placement(n,0,1),content,(0,),
             ("smaller_than_body","below_body_in_overlapping_lane","near_horizontal_separator"),
             "recognizable",logical_id="one",segments=(NoteSegment(1,content,"initial",()),),
             content_integrity="bounded",integrity_evidence=("closed_short_tail","native_ranges_recorded"))
    diagnostics = NoteDiagnostics((note,), (), ())
    old = rebuild((source,context), layout=False, diagnostics=diagnostics)
    result = rebuild((source,context), diagnostics=diagnostics)
    assert len(old.body.paragraphs) == 2
    only, = result.body.paragraphs
    assert "il ragionamento prosegue" in only.text and n.text not in only.text
    assert any(row.disposition == "open_internal_gap" for row in result.boundaries)
    validate_projected(result)


def test_m25_callers_must_explicitly_opt_into_both_m26_contracts():
    p = page(1, [body_row(WRAP, 70)])
    with pytest.raises(ValueError, match="requires the M26"):
        rebuild(p, policy=POLICY_VERSION)
