from dataclasses import replace
import json
import random
import subprocess
import sys

import pytest

from pdf_annotator.domain.text_batching import (
    Portion, SourceRange, audit_reconstruction, batches_payload, build_batches,
    read_pages, reconstruct_paragraphs,
)


def reconstruct(*texts):
    pages = read_pages({"pages": [{"page": i, "text": text} for i, text in enumerate(texts, 1)]})
    result = reconstruct_paragraphs(pages)
    assert audit_reconstruction(pages, result) == ()
    return pages, result


def test_three_pages_exact_mapping_unicode_and_stable_ids():
    pages, result = reconstruct("Titolo\nCaffè Ω", "continua 😀", "fine\nAltro\n")
    assert [p.text for p in result.paragraphs] == ["Titolo", "Caffè Ω continua 😀 fine", "Altro"]
    paragraph = result.paragraphs[1]
    assert paragraph.pages == (1, 2, 3)
    assert paragraph.portions == (
        Portion(SourceRange(1, 7, 14), 0, 7),
        Portion(SourceRange(2, 0, 10), 8, 18),
        Portion(SourceRange(3, 0, 4), 19, 23),
    )
    assert paragraph.separators == (7, 18)
    assert [p.id for p in result.paragraphs] == [1, 2, 3]
    assert reconstruct_paragraphs(pages) == result


@pytest.mark.parametrize("texts,expected,pages_expected", [
    (("Primo\n", "Secondo"), ["Primo", "Secondo"], [(1,), (2,)]),
    (("Primo", "\nSecondo"), ["Primo", "Secondo"], [(1,), (2,)]),
    (("Primo", "", "fine"), ["Primo fine"], [(1, 3)]),
    (("Primo\n", "", "Secondo"), ["Primo", "Secondo"], [(1,), (3,)]),
    (("", "\n\nTitolo\n\n", "Corpo."), ["Titolo", "Corpo."], [(2,), (3,)]),
    (("Frase.", "Titolo?", "altra!"), ["Frase. Titolo? altra!"], [(1, 2, 3)]),
    (("", ""), [], []),
    (("\nA\n", ""), ["A"], [(1,)]),
])
def test_only_lf_ends_paragraph_and_empty_pages_do_not(texts, expected, pages_expected):
    _, result = reconstruct(*texts)
    assert [p.text for p in result.paragraphs] == expected
    assert [p.pages for p in result.paragraphs] == pages_expected


@pytest.mark.parametrize("left,right,expected,synthetic", [
    ("a", "b", "a b", (1,)),
    ("a ", "b", "a b", ()),
    ("a", " b", "a b", ()),
    ("a  ", "  b", "a    b", ()),
    ("a\t", "\tb", "a\t\tb", ()),
    ("a-", "b", "a- b", (2,)),
    ("a\u00a0", "b", "a\u00a0b", ()),
])
def test_edge_whitespace_preserved_and_synthetic_space_distinct(left, right, expected, synthetic):
    _, result = reconstruct(left, right)
    paragraph, = result.paragraphs
    assert paragraph.text == expected
    assert paragraph.separators == synthetic
    assert paragraph.portions[0].source == SourceRange(1, 0, len(left))
    assert paragraph.portions[1].source == SourceRange(2, 0, len(right))


def test_whitespace_only_paragraphs_omitted_but_accounted_for():
    _, result = reconstruct("\n \t\nTitolo\n  \nCorpo\n")
    assert [p.text for p in result.paragraphs] == ["Titolo", "Corpo"]
    assert result.omitted_whitespace == (SourceRange(1, 1, 3), SourceRange(1, 11, 13))


def test_greedy_threshold_exact_limit_oversize_and_no_overlap():
    _, result = reconstruct("aaa\nbb\n123456\nx\nyyyy\nz")
    batches = build_batches(result.paragraphs, 5)
    assert [[p.id for p in batch.paragraphs] for batch in batches] == [[1, 2], [3], [4, 5], [6]]
    assert [batch.characters for batch in batches] == [5, 6, 5, 1]
    assert tuple(p for batch in batches for p in batch.paragraphs) == result.paragraphs
    assert batches[0].paragraphs[0] is result.paragraphs[0]
    assert [b.id for b in batches] == [1, 2, 3, 4]
    assert build_batches(()) == ()


def test_default_threshold_and_minimal_json_not_serialized_size():
    _, result = reconstruct("é" * 6000 + "\n" + '"' * 6000 + "\nZ" + "\n" + "a" * 12001)
    batches = build_batches(result.paragraphs)
    assert [b.characters for b in batches] == [12000, 1, 12001]
    payload = batches_payload(batches)
    assert set(payload) == {"batches"}
    assert all(set(b) == {"id", "paragraphs"} for b in payload["batches"])
    assert all(set(p) == {"id", "text"} for b in payload["batches"] for p in b["paragraphs"])
    assert len(json.dumps(payload)) > 12000


@pytest.mark.parametrize("threshold", [0, -1, True, 1.5, "12000"])
def test_invalid_threshold(threshold):
    with pytest.raises(ValueError):
        build_batches((), threshold)


@pytest.mark.parametrize("payload", [
    {}, {"pages": {}}, {"pages": [], "extra": 1},
    {"pages": [{"page": 2, "text": "a"}]},
    {"pages": [{"page": 1, "text": "a"}, {"page": 3, "text": "b"}]},
    {"pages": [{"page": 1, "text": "a"}, {"page": 1, "text": "b"}]},
    {"pages": [{"page": True, "text": "a"}]},
    {"pages": [{"page": 1, "text": "a\rb"}]},
    {"pages": [{"page": 1, "text": "a", "coordinates": []}]},
])
def test_reject_invalid_schema_or_missing_reordered_pages(payload):
    with pytest.raises(ValueError):
        read_pages(payload)


def test_audit_detects_loss_duplication_reordering_and_mapping_corruption():
    pages, result = reconstruct("uno\ndue", "tre")
    first, second = result.paragraphs
    corruptions = [
        replace(result, paragraphs=(first,)),
        replace(result, paragraphs=(first, first, second)),
        replace(result, paragraphs=(second, first)),
        replace(result, paragraphs=(first, replace(second, text="alterato"))),
        replace(result, paragraphs=(first, replace(second, separators=()))),
        replace(result, paragraphs=(first, replace(second, portions=(
            replace(second.portions[0], paragraph_start=1), *second.portions[1:])))),
    ]
    assert all(audit_reconstruction(pages, corrupt) for corrupt in corruptions)


def test_generated_inputs_preserve_every_source_character_and_batch_order():
    rng = random.Random(24)
    for _ in range(100):
        texts = ["".join(rng.choices("ab é😀\t\n", k=rng.randrange(80))) for _ in range(8)]
        texts = [text if text.strip() else "" for text in texts]
        pages, result = reconstruct(*texts)
        # Independent, per-character check of each non-LF source offset.
        seen = []
        for p in result.paragraphs:
            for part in p.portions:
                for offset in range(part.source.start, part.source.end):
                    seen.append((part.source.page, offset))
                    assert p.text[part.paragraph_start + offset - part.source.start] == pages[part.source.page - 1].text[offset]
        for span in result.omitted_whitespace:
            seen.extend((span.page, offset) for offset in range(span.start, span.end))
        expected = [(p.page, i) for p in pages for i, c in enumerate(p.text) if c != "\n"]
        assert sorted(seen) == expected
        assert len(set(seen)) == len(seen)
        batches = build_batches(result.paragraphs, 30)
        assert tuple(p for b in batches for p in b.paragraphs) == result.paragraphs
        assert all(b.characters <= 30 or len(b.paragraphs) == 1 for b in batches)


def test_cli_preview_report_and_input_protection(tmp_path):
    source = tmp_path / "source.json"
    output = tmp_path / "batches.json"
    report = tmp_path / "report.json"
    original = '{"pages":[{"page":1,"text":"Titolo\\nuno"},{"page":2,"text":"due"}]}'
    source.write_text(original, encoding="utf-8")
    command = [sys.executable, "-m", "experiments.m24_text_batches", str(source), str(output)]
    run = subprocess.run(command + ["--threshold", "6", "--report", str(report)],
                         capture_output=True, text=True, timeout=20)
    assert run.returncode == 0, run.stderr
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["batches"][1]["paragraphs"] == [{"id": 2, "text": "uno due"}]
    summary = json.loads(report.read_text(encoding="utf-8"))
    assert summary["anomalies"] == []
    assert summary["oversized_paragraphs"] == [{"id": 2, "characters": 7}]
    assert summary["multipage_paragraphs"] == 1
    assert summary["source_characters"] == summary["mapped_characters"] + summary["paragraph_delimiters"]
    assert source.read_text(encoding="utf-8") == original
    for args in ([str(source), str(source)], [str(source), str(output), "--report", str(source)]):
        run = subprocess.run([sys.executable, "-m", "experiments.m24_text_batches", *args],
                             capture_output=True, text=True, timeout=20)
        assert run.returncode != 0
        assert source.read_text(encoding="utf-8") == original
