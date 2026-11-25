from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys

import pytest

from pdf_annotator.domain.paragraph_breaks import LineEvidence, alignment, classify_breaks
from pdf_annotator.domain.structured_text import PageText, normalize_page_text


def body(rights=(450,) * 9):
    return [LineEvidence(100 * (i + 1) - 1, 0, 50, right, 50 + i * 14, 60 + i * 14,
                         10, "Ordinary body words for this line.", 30)
            for i, right in enumerate(rights)]


def test_justified_short_last_lines_and_page_end():
    lines = body()
    lines[5] = replace(lines[5], right=180)
    lines[-1] = replace(lines[-1], right=180)
    assert alignment(lines).kind == "justified"
    assert classify_breaks(lines) == {lines[5].end, lines[-1].end}


@pytest.mark.parametrize("text,right", [("parola", 90), ("te", 59),
                                        ("Una conclusione quasi piena.", 447.5),
                                        ("Due parole", 180)])
@pytest.mark.parametrize("terminal", [False, True])
def test_justified_endings_have_no_word_or_width_minimum(text, right, terminal):
    lines = body()
    index = len(lines) - 1 if terminal else 4
    lines[index] = replace(lines[index], text=text, right=right)
    assert alignment(lines).kind == "justified"
    assert classify_breaks(lines) == {lines[index].end}


def test_right_margin_noise_is_not_a_paragraph():
    lines = body((449.8, 450.1, 450.4, 449.7, 450.3, 449.9, 450.2, 449.6, 450))
    profile = alignment(lines)
    assert profile.kind == "justified" and profile.right_tolerance >= 1
    assert not classify_breaks(lines)
    lines = body((448, 449, 450, 451, 452, 449, 450, 451, 448))
    assert alignment(lines).right_tolerance > 3
    assert not classify_breaks(lines)


def test_short_candidates_do_not_borrow_other_region_margins():
    lines = body()
    quote = replace(lines[4], left=80, right=150, text="quote", end=450)
    lines[4] = quote
    assert not classify_breaks(lines)
    lines[4] = replace(quote, left=50, size=20)
    assert not classify_breaks(lines)
    assert not classify_breaks([replace(line, right=90, text="te") for line in body()[:3]])


def test_justified_heading_with_blank_rows_and_hyphenated_continuation():
    lines = body()
    lines[4] = replace(lines[4], text="Titolo", right=150)
    lines[5] = replace(lines[5], text=" ", right=54)
    assert classify_breaks(lines) == {lines[4].end}
    lines[4] = replace(lines[4], text="silla-", right=150)
    assert not classify_breaks(lines)


def test_indent_and_extra_leading():
    lines = body()
    lines[5] = replace(lines[5], left=70)
    assert classify_breaks(lines) == {lines[4].end}
    lines = [replace(line, top=line.top + (28 if i >= 5 else 0)) for i, line in enumerate(body())]
    assert classify_breaks(lines) == {lines[4].end}


def test_ragged_right_shortness_is_not_evidence():
    lines = body((350, 400, 360, 420, 430, 380, 410, 390))
    assert alignment(lines).kind == "left"
    assert not classify_breaks(lines)
    lines[3] = replace(lines[3], right=200)
    assert classify_breaks(lines) == {lines[3].end}
    lines[4] = replace(lines[4], first_word_width=None)
    assert not classify_breaks(lines)


def test_uncertain_sparse_and_expressive_geometry():
    assert alignment(body()[:3]).kind == "uncertain"
    assert not classify_breaks(body()[:3])
    lines = [replace(line, left=50 + i * 20, right=300 + i * 20) for i, line in enumerate(body())]
    assert not classify_breaks(lines)
    lines = body()
    fragment = replace(lines[5], left=470, right=480, text="e", end=650)
    lines.insert(6, fragment)
    assert not classify_breaks(lines)


def test_title_gap_and_dialogue_indent_without_semantics():
    lines = body()
    title = replace(lines[0], block=1, top=0, bottom=20, size=20, text="A visible title", end=10)
    assert classify_breaks([title, *lines]) == {10}
    lines[3] = replace(lines[3], left=70)
    lines[6] = replace(lines[6], left=70)
    assert classify_breaks(lines) == {lines[2].end, lines[5].end}


def test_normalization_protects_paragraph_hyphen_and_terminal_convention():
    text = "prima para-\ngrafo continua-\n    nuovo testo\n"
    boundary = text.index("\n", text.index("continua-"))
    assert normalize_page_text(text, paragraph_breaks=frozenset({boundary, len(text)-1})) == "prima paragrafo continua-\nnuovo testo\n"
    assert normalize_page_text("riga\n") == "riga "  # page boundary alone does not end a paragraph
    assert PageText.from_payload({"page": 1, "text": "prima\nseconda\n"}).text.endswith("\n")


def test_tabulated_region_is_not_treated_as_prose():
    lines = body()
    lines[0] = replace(lines[0], text="1.\tA tabulated question with several words")
    lines[5] = replace(lines[5], right=180)
    assert not classify_breaks(lines)


def test_controlled_pdf_boundaries_and_native_order(tmp_path):
    code = r'''
import json,sys,pymupdf
from pdf_annotator.worker.structured_text import extract_page
from pdf_annotator.worker.review_localization_text import base_textpage,EXTRACTION_FLAGS
from pdf_annotator.worker.paragraph_evidence import paragraph_offsets
from pdf_annotator.domain.structured_text import normalize_page_text
with pymupdf.open() as doc:
    for case in ("continuation", "short", "indent", "gap", "title", "dialogue", "oneword", "syllable", "near"):
        short = case in ("short", "oneword", "syllable", "near")
        p=doc.new_page(width=600,height=800)
        # Same font and baseline intervals; force full lines by point width.
        full="A controlled body line with enough words for alignment."
        if case == "title": p.insert_text((50,25),"A visible heading",fontsize=18)
        for i in range(10):
            text = {"short":"A short final line.","oneword":"Fine","syllable":"te","near":full[:-1]}.get(case, full) if short and i==9 else full
            x = 74 if (case == "indent" and i == 5) or (case == "dialogue" and i in (3,6)) else 50
            y = 70 + i*16 + (32 if case == "gap" and i >= 7 else 0)
            p.insert_text((x,y),text,fontsize=12)
        tp=base_textpage(p,EXTRACTION_FLAGS)
        native=tp.extractText(sort=False)
        evidence=paragraph_offsets(tp,native)
        out=extract_page(doc,len(doc)-1)
        assert out.text.endswith('\n') == short
        assert out.text.count('\n') == {'continuation':0,'short':1,'indent':1,'gap':1,'title':1,'dialogue':2,'oneword':1,'syllable':1,'near':1}[case], (case, out.text.count('\n'), out.text)
        assert ''.join(out.text.split()) == ''.join(normalize_page_text(native).split())
        assert not paragraph_offsets(tp,'mismatched native text\n')
    # A paragraph continues onto page 2 unless a final short line proves ending.
    assert not extract_page(doc,0).text.endswith('\n')
    assert extract_page(doc,1).text.endswith('\n')
print('controlled PDF: terminal/continuation and mapping checks passed')
'''
    subprocess.run([sys.executable, "-c", code], check=True, timeout=30)


def test_real_documents_order_spacing_and_55_joins():
    paths = [Path(r"C:\Users\matte\Desktop\0000.000_000_SezA_UDA1.pdf"),
             Path(r"C:\Users\matte\Desktop\MATTEO\Documenti definitivi\Due Ragni in un Boccale.pdf")]
    if not all(path.exists() for path in paths):
        pytest.skip("Owner's local proofs unavailable")
    code = r'''
import difflib,json,sys,pymupdf
from pdf_annotator.worker.structured_text import extract_page
from pdf_annotator.worker.review_localization_text import base_textpage,EXTRACTION_FLAGS
from pdf_annotator.domain.structured_text import normalize_page_text
for index,path in enumerate(sys.argv[1:]):
    breaks=[]; removed=0; page_count=0
    with pymupdf.open(path) as doc:
        page_count=len(doc)
        for i,p in enumerate(doc):
            raw=base_textpage(p,EXTRACTION_FLAGS).extractText(sort=False)
            prior=normalize_page_text(raw)
            current=extract_page(doc,i).text
            assert ''.join(prior.split()) == ''.join(current.split()),(path,i+1)
            removed += raw.count('-')-current.count('-')
            if current.count('\n'): breaks.append((i+1,current.count('\n')))
            if index==1 and i==20:
                # The prose ends before the expressive stanza. Its internal
                # spacing must stay exact; a newly recognized prose LF is valid.
                start=raw.index('\nm \n')+1
                # Expressive layout retains the historical flattening exactly;
                # ordinary boundary-space joining must not be the test oracle.
                expressive=raw[start:].replace('\n',' ')
                assert current.endswith('\n'+expressive)
                assert current.count('\n') == 1
            if index==1 and 21<=i<=23:
                assert raw.replace('\n',' ')==current,('expressive page changed',i+1)
            if index==1 and i==24:
                assert 'queste astrazioni e di come in loro abbiamo riposto speranze deformi di onnicomprensività' in ' '.join(current.split())
    assert removed == (55 if index==0 else 0)
    print(json.dumps(dict(document=index,pages=page_count,breaks=breaks,joins=removed)))
'''
    result = subprocess.run([sys.executable, "-c", code, *map(str, paths)], capture_output=True, text=True, encoding="utf-8", timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
    print(result.stdout)


def test_prova_twelve_pages_known_missed_boundaries(tmp_path):
    source = Path(r"C:\Users\matte\Desktop\prova.pdf")
    if not source.exists():
        pytest.skip("Owner's 12-page narrative proof unavailable")
    code = r'''
import json,sys,pymupdf
from pdf_annotator.worker.structured_text import extract_page
from pdf_annotator.worker.review_localization_text import base_textpage,EXTRACTION_FLAGS
from pdf_annotator.domain.structured_text import normalize_page_text
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
with pymupdf.open(sys.argv[1]) as doc:
    assert len(doc)==12
    pages=[]
    for index,page in enumerate(doc):
        raw=base_textpage(page,EXTRACTION_FLAGS).extractText(sort=False)
        item=extract_page(doc,index).to_payload()
        assert set(item)=={'page','text'} and item['page']==index+1
        assert ''.join(item['text'].split()) == ''.join(normalize_page_text(raw).split())
        pages.append(item)
    for index,needle in [(0,'La donna era andata a rovistare'),(0,'Arni prese una frittella'),
                         (1,'Certe notti mi svegliavo'),(1,'Quando i tarassachi spuntarono'),
                         (2,'Guarda. Svesti gli occhi')]:
        text=pages[index]['text']; position=text.index(needle)
        assert text[:position].rstrip('« ').endswith('\n'),(index+1,needle)
    assert 'Al termine delle libagioni' in pages[9]['text'].split('\n')
    ending='compare— Non oserai a lungo ricacciarlo.'
    text=pages[2]['text']; position=text.index(ending)+len(ending)
    assert text[position:].startswith('\n')
    print(json.dumps({'counts':[p['text'].count('\n') for p in pages]}))
'''
    result = subprocess.run([sys.executable, "-c", code, str(source)], capture_output=True,
                            encoding="utf-8", timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
    print(result.stdout)
