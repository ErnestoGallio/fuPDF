"""M24-only deterministic joining; shared extraction/localization stay unchanged."""
import difflib
import json
from pathlib import Path
import re
import subprocess
import sys

import pytest

from pdf_annotator.domain.structured_text import normalize_page_text
from pdf_annotator.services.structured_text_export import export_document
from pdf_annotator.util.paths import identify_file
from pdf_annotator.worker.client import RasterBudget, WorkerClient
from pdf_annotator.worker.document_service import DocumentSource
from pdf_annotator.worker.protocol import Operation
from .conftest import request, wait_until
from .test_structured_text import native, legacy_flattened


@pytest.mark.parametrize("original,expected", [
    ("ana-\nlizzare", "analizzare"), ("riguar-\ndano", "riguardano"),
    ("chia- \t\r\n\tmante", "chiamante"), ("città-\nalta", "cittàalta"),
    ("a-\nb-\nc", "abc"), ("top-down  bottom-up", "top-down  bottom-up"),
    # Genuine compounds at a line end are deliberately subject to the same rule.
    ("soffitto-\npavimento", "soffittopavimento"),
    ("12-\n34", "12- 34"), ("x-\n2", "x- 2"), ("2-\nx", "2- x"),
    ("+-\nx", "+- x"), ("x-\n+", "x- +"), ("_-\nx", "_- x"),
    ("²-\nx", "²- x"), ("x-\n²", "x- ²"), ("a-\n\nb", "a-  b"),
    ("a -\nb", "a - b"), ("x = -\nvalue;", "x = - value;"),
    ("x -= 1;\n--x;", "x -= 1; --x;"),
    ("  non-locali    a\nb  ", "  non-locali    a b  "),
])
def test_minimal_rule(original, expected):
    assert normalize_page_text(original) == expected


def test_school_all_pages_code_and_localization():
    path = Path(r"C:\Users\matte\Desktop\0000.000_000_SezA_UDA1.pdf")
    if not path.exists():
        pytest.skip("Owner's school proof unavailable")
    originals = native(path)
    assert len(originals) == 19
    deletions = 0
    for text in originals:
        before = ''.join(legacy_flattened(text).split())
        after = ''.join(normalize_page_text(text).split())
        changes = [op for op in difflib.SequenceMatcher(None,before,after,autojunk=False).get_opcodes() if op[0]!='equal']
        for tag, start, end, target_start, target_end in changes:
            assert tag == 'delete' and before[start:end] == '-'
            deletions += 1
        for word in re.findall(r"\b\w+-\w+\b",text):
            assert word in normalize_page_text(text)
    assert deletions == 55
    assert 'analizzare' in normalize_page_text(originals[3])
    assert 'riguardano' in normalize_page_text(originals[4])
    assert 'chiamante' in normalize_page_text(originals[4])
    code = r"""
import sys,pymupdf
from pdf_annotator.worker.review_localization_text import base_textpage,EXTRACTION_FLAGS
from pdf_annotator.worker.review_localization import localize_document
from pdf_annotator.domain.structured_text import alphabetic_hyphenation
count=0
joins=0
code_font_joins=[]
with pymupdf.open(sys.argv[1]) as doc:
    for page in doc:
        raw=base_textpage(page,EXTRACTION_FLAGS).extractDICT()
        for block in raw['blocks']:
            if block['type'] != 0: continue
            lines=[]
            for line in block['lines']:
                parts=[]
                fonts=[]
                for span in line['spans']:
                    parts.append(span['text'])
                    fonts.extend([span['font']] * len(span['text']))
                    count += 'LucidaSansTypewriter' in span['font']
                lines.append((''.join(parts), fonts))
            for (left, left_fonts), (right, right_fonts) in zip(lines, lines[1:]):
                trimmed_left, trimmed_right = left.rstrip(' \t'), right.lstrip(' \t')
                if not alphabetic_hyphenation(trimmed_left, trimmed_right):
                    continue
                joins += 1
                endpoints = left_fonts[len(trimmed_left) - 2], right_fonts[len(right) - len(trimmed_right)]
                if any('LucidaSansTypewriter' in font for font in endpoints):
                    code_font_joins.append((page.number + 1, trimmed_left[-4:] + '\n' + trimmed_right[:5]))
    for index,word,original in [(3,'analizzare','ana-\nlizzare'),(4,'riguardano','riguar-\ndano'),(4,'chiamante','chia-\nmante')]:
        result,=localize_document(doc,[dict(operation='delete',page_index=index,original_text=word,context_before=None,context_after=None,insert_anchor=None)],base_only=True)
        assert result.applicable and result.candidate_count == 1 and len(result.quads) == 2
        assert result.matched_text == original
assert count == 900 and joins == 55
# This typewriter-font identifier is in prose, not a C++ listing.
assert code_font_joins == [(13,'qua-\ndrato')]
print('CODE_SPANS_CHECKED',count,'PROSE_IDENTIFIER_JOIN',code_font_joins,'LOCALIZATION_CASES',3)
"""
    result=subprocess.run([sys.executable,'-c',code,str(path)],check=False,capture_output=True,encoding='utf-8',timeout=30)
    assert result.returncode == 0, result.stderr
    print(result.stdout.strip())


def test_novel_json_preserves_words_order_and_expressive_spacing(tmp_path, app):
    path = Path(r"C:\Users\matte\Desktop\MATTEO\Documenti definitivi\Due Ragni in un Boccale.pdf")
    if not path.exists():
        pytest.skip("Owner's novel unavailable")
    originals = native(path)
    assert len(originals) == 44
    client = WorkerClient("m24-novel", DocumentSource(identify_file(str(path))), RasterBudget())
    try:
        assert request(client, Operation.OPEN_DOCUMENT).success
        output = tmp_path / "novel.json"
        export_document(client, 0, 44, str(output), protected_paths=(str(path),))
        pages = json.loads(output.read_text(encoding="utf-8"))["pages"]
    finally:
        client.close_async()
        wait_until(client.stopped.is_set)

    assert [page["page"] for page in pages] == list(range(1, 45))
    collapsed = 0
    paragraph_pages = []
    for page, raw in zip(pages, originals, strict=True):
        assert set(page) == {"page", "text"}
        text = page["text"]
        assert text.split() == raw.split(), f"Native token sequence changed on page {page['page']}"
        raw_gaps = re.split(r"\S+", raw)
        output_gaps = re.split(r"\S+", text)
        for source, exported in zip(raw_gaps, output_gaps, strict=True):
            if exported == legacy_flattened(f"a{source}b")[1:-1]:
                continue
            if exported == "\n":
                assert "\n" in source
                paragraph_pages.append(page["page"])
            else:
                assert (source, exported) == (" \n", " ")
                collapsed += 1
    assert collapsed == 1311
    assert len(paragraph_pages) == 20 and paragraph_pages.count(21) == 1
    expressive = originals[20].index("\nm \n") + 1
    assert pages[20]["text"].endswith("\n" + legacy_flattened(originals[20][expressive:]))
    for index in range(21, 24):
        assert pages[index]["text"] == legacy_flattened(originals[index])
    assert "queste astrazioni e di come in loro abbiamo riposto speranze deformi di onnicomprensività" in " ".join(
        pages[24]["text"].split()
    )
