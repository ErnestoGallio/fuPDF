import pytest

from pdf_annotator.domain.structured_text import normalize_page_text
from pdf_annotator.domain.text_batching import (
    audit_reconstruction, build_batches, read_pages, reconstruct_paragraphs,
)
from pdf_annotator.worker.paragraph_evidence import text_break_offsets


@pytest.mark.parametrize("native,expected", [
    ("parola \nseguente", "parola seguente"),
    ("parola\nseguente", "parola seguente"),
    ("parola  \nseguente", "parola seguente"),
    ("parola     \nseguente", "parola seguente"),
    ("parola  parola", "parola  parola"),
    ("prima  parola \nseguente  parola", "prima  parola seguente  parola"),
    ("ana-\nlizzare", "analizzare"),
    ("ana- \nliz-\nzare", "analizzare"),
    ("parola \r\nseguente", "parola seguente"),
    ("10-\n20", "10- 20"),
    ("— parola  parola — continua", "— parola  parola — continua"),
])
def test_only_ordinary_line_boundary_spaces_change(native, expected):
    assert normalize_page_text(native) == expected


def test_confirmed_paragraph_offsets_remain_native_after_prior_joins():
    native = "ana-\nlizzare  \n   Nuovo testo \nancora\n"
    paragraphs = frozenset({native.index("\n", native.index("lizzare")), len(native) - 1})
    assert normalize_page_text(native, paragraph_breaks=paragraphs) == "analizzare\nNuovo testo ancora\n"
    protected_hyphen = "ana-  \nlizzare"
    assert normalize_page_text(protected_hyphen, paragraph_breaks=frozenset({protected_hyphen.index("\n")})) == "ana-\nlizzare"


@pytest.mark.parametrize("native", [
    "   indentazione \n   mantenuta",
    "m   a   r   e \nc   i   e   l   o",
    "colonna\tvalore \nseconda\tcolonna",
    "parola —  \nseguente",
    "parola \n—   seguente",
])
def test_expressive_indentation_tabs_and_dash_boundaries_keep_original_spacing(native):
    assert normalize_page_text(native) == native.replace("\n", " ")


def test_geometry_protection_uses_original_offsets_even_after_dehyphenation():
    native = "ana-\nlizzare \nframmento"
    protected = frozenset({native.index("\n", native.index("lizzare"))})
    assert normalize_page_text(native, protected_breaks=protected) == "analizzare  frammento"


def test_multipage_mapping_uses_new_json_without_removing_source_spaces():
    texts = [normalize_page_text("primo  interno \nseguito \n"),
             normalize_page_text("secondo \ntermine")]
    pages = read_pages({"pages": [{"page": i, "text": text} for i, text in enumerate(texts, 1)]})
    result = reconstruct_paragraphs(pages)
    paragraph, = result.paragraphs
    assert paragraph.text == "primo  interno seguito secondo termine"
    assert paragraph.separators == ()
    assert paragraph.pages == (1, 2)
    assert audit_reconstruction(pages, result) == ()
    assert build_batches(result.paragraphs)[0].paragraphs[0] is paragraph
    assert paragraph.portions[0].source.end == len(texts[0])
    # M24.2 must also retain an older input's original double spaces verbatim.
    old_pages = read_pages({"pages": [{"page": 1, "text": "prima  "}, {"page": 2, "text": "seconda"}]})
    old = reconstruct_paragraphs(old_pages)
    assert old.paragraphs[0].text == "prima  seconda"
    assert old.paragraphs[0].separators == ()
    assert audit_reconstruction(old_pages, old) == ()


@pytest.mark.parametrize("kind,protected", [
    ("ordinary", False), ("blank_row", False), ("same_baseline", True), ("backwards", True),
    ("rotated", True), ("indent", True), ("expressive", True), ("tabs", True),
])
def test_geometry_and_expressive_evidence_protect_boundary_without_changing_paragraphs(kind, protected):
    left = {"indent": "  parola ", "expressive": "parola   parola ", "tabs": "parola\tvalore "}.get(kind, "parola ")
    right = "seguente"

    class TextPage:
        def extractWORDS(self):
            return []

        def extractDICT(self, *, sort):
            assert sort is False
            top = {"same_baseline": 0, "backwards": -14}.get(kind, 14)
            return {"blocks": [{"type": 0, "lines": [
                {"spans": [{"text": left, "size": 10}], "bbox": (0, 0, 100, 10),
                 "dir": (0, 1) if kind == "rotated" else (1, 0)},
                {"spans": [{"text": right, "size": 10}], "bbox": (0, top, 100, top + 10)},
            ] + ([{"spans": [{"text": " ", "size": 10}], "bbox": (0, 28, 3, 38)}]
                 if kind == "blank_row" else [])}]}

    native = left + "\n" + right + "\n" + (" \n" if kind == "blank_row" else "")
    paragraphs, guards = text_break_offsets(TextPage(), native)
    assert paragraphs == frozenset()
    assert (len(left) in guards) is protected
    output = normalize_page_text(native, paragraph_breaks=paragraphs, protected_breaks=guards)
    assert output.startswith(left + " " + right if protected else "parola seguente")
    assert text_break_offsets(TextPage(), "mismatched\n") == (frozenset(), frozenset({10}))
