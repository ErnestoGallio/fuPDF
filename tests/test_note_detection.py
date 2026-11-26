import json
import subprocess
import sys

import pytest

from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_evidence import NativeLine, NativeSpan, PageEvidence


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    root = tmp_path_factory.mktemp("m25-notes")
    subprocess.run([sys.executable, "-m", "tests.m25_note_fixtures", str(root), "--diagnostics"],
                   check=True, capture_output=True, timeout=60)
    return root


def read(samples, name):
    return json.loads((samples / (name + ".json")).read_text(encoding="utf-8"))


def test_simple_native_source_geometry_and_separate_reference_position(samples):
    data = read(samples, "simple")
    assert len(data["notes"]) == len(data["references"]) == 1
    note, ref = data["notes"][0], data["references"][0]
    assert note["status"] == ref["link_status"] == "recognizable"
    assert ref["note_candidates"] == [note["id"]]
    assert note["reference_candidates"] == [ref["id"]]
    assert note["proposed_type"] == "footnote"
    assert "ANNOTATION_ONLY_SENTINEL" not in json.dumps(data)
    page = data["pages"][0]
    assert page["mapping_exact"]
    for item in (note["label_placement"], ref["visible_label"]):
        start, end = item["native_range"]
        assert page["native_text"][start:end] == "1"
        assert item["geometry_exact"] and item["quads"]
    assert ref["insertion_offset"] == ref["visible_label"]["native_range"][0]
    assert ref["insertion_point"] is not None
    assert "small_elevated_span" in ref["evidence"]
    for location in note["content"]:
        a, b = location["native_range"]
        assert page["native_text"][a:b] in note["original_text"]


def test_two_notes_repeated_reference_and_distinct_ids(samples):
    data = read(samples, "two_notes")
    assert [n["label"] for n in data["notes"]] == ["1", "2"]
    assert len(data["references"]) == 3
    assert len(data["notes"][0]["reference_candidates"]) == 2
    assert all(r["link_status"] == "recognizable" for r in data["references"])


@pytest.mark.parametrize("name,count,paragraphs", [("multiline", 2, [0]),
                                                   ("multiple_paragraphs", 3, [0, 2])])
def test_continuations_and_paragraph_hypotheses(samples, name, count, paragraphs):
    data = read(samples, name)
    assert len(data["notes"]) == 1
    note = data["notes"][0]
    assert len(note["content"]) == count
    assert note["paragraph_starts"] == paragraphs
    assert len(note["original_text"].splitlines()) == count


@pytest.mark.parametrize("name", ["page_number", "no_notes"])
def test_no_notes_page_number_caption_and_list_are_not_notes(samples, name):
    data = read(samples, name)
    assert data["notes"] == data["references"] == data["sections"] == []


def test_endnotes_and_chapter_restarts(samples):
    data = read(samples, "numbering_restart")
    assert [n["label"] for n in data["notes"]] == ["1", "2", "1"]
    assert all(n["proposed_type"] == "endnote" for n in data["notes"])
    assert len(data["sections"]) == 2
    first, second = data["notes"][0], data["notes"][2]
    assert first["scope"] != second["scope"]
    assert first["id"] != second["id"]
    assert all(r["link_status"] == "recognizable" for r in data["references"])
    assert data["references"][-1]["note_candidates"] == [second["id"]]


def test_ambiguous_reference_is_not_arbitrarily_assigned(samples):
    data = read(samples, "ambiguous_reference")
    assert len(data["notes"]) == 2
    assert all(n["status"] == "recognizable" for n in data["notes"])
    ref = data["references"][0]
    assert ref["status"] == "recognizable" and ref["link_status"] == "ambiguous"
    assert len(ref["note_candidates"]) == 2


def test_unscoped_duplicate_endnotes_stay_ambiguous(samples):
    data = read(samples, "unscoped_restart")
    ref = data["references"][0]
    assert len(ref["note_candidates"]) == 2 and ref["link_status"] == "ambiguous"


def test_orphan_without_fixed_bottom_band_or_separator(samples):
    data = read(samples, "orphan_midpage")
    note = data["notes"][0]
    assert note["status"] == "recognizable" and note["reference_candidates"] == []
    assert note["content"][0]["bbox"][1] < data["pages"][0]["height"] / 2
    assert "near_horizontal_separator" not in note["evidence"]


def test_native_column_order_is_preserved(samples):
    data = read(samples, "columns_native_order")
    assert [n["label"] for n in data["notes"]] == ["2", "1"]
    assert [r["label"] for r in data["references"]] == ["2", "1"]
    assert all(r["link_status"] == "recognizable" for r in data["references"])


def test_math_exponent_not_linked_even_with_matching_note(samples):
    data = read(samples, "math_exponent")
    assert data["notes"]
    ref = data["references"][0]
    assert "possible_math_exponent" in ref["evidence"]
    assert ref["link_status"] == "unresolved" and ref["note_candidates"] == []


def test_title_alone_and_bibliography_conflicts_are_ambiguous(samples):
    data = read(samples, "title_only")
    assert data["notes"] == [] and data["sections"][0]["status"] == "ambiguous"
    data = read(samples, "bibliography_ambiguity")
    assert len(data["notes"]) == 2
    assert all(n["status"] == "ambiguous" for n in data["notes"])
    assert data["sections"][0]["status"] == "ambiguous"


def test_symbol_label(samples):
    data = read(samples, "symbol_label")
    assert data["notes"][0]["label"] == data["references"][0]["label"] == "*"
    assert data["references"][0]["link_status"] == "recognizable"


@pytest.mark.parametrize("name,label", [("letter_label", "a"), ("roman_label", "iv"),
                                      ("bracket_label", "1"), ("parenthesis_label", "1"),
                                      ("unicode_superscript", "1")])
def test_label_variants_and_exact_visible_marker_interval(samples, name, label):
    data = read(samples, name)
    note, ref = data["notes"][0], data["references"][0]
    assert note["label"] == ref["label"] == label
    a, b = ref["visible_label"]["native_range"]
    assert data["pages"][0]["native_text"][a:b] == ref["original_text"]
    assert ref["note_candidates"] == [note["id"]]
    if "bracket" in name or "parenthesis" in name:
        assert ref["link_status"] == "ambiguous"


def test_footers_lists_and_ordinary_words_do_not_get_certain_note_status(samples):
    assert read(samples, "bare_words")["notes"] == []
    for name, evidence in (("repeated_footer", "repeated_text_possible_footer"),
                           ("numbered_exercises", "possible_numbered_list")):
        data = read(samples, name)
        assert data["notes"]
        assert all(n["status"] == "ambiguous" and evidence in n["evidence"] for n in data["notes"])


def test_native_objects_rotation_m24_and_clean_state_preserved(samples):
    data = read(samples, "preservation")
    assert len(data) >= 25
    assert all(all(item.values()) for item in data.values())


def test_all_fixture_ranges_slice_original_native_text_exactly(samples):
    for path in samples.glob("*.json"):
        if path.stem == "preservation":
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        source = {page["page"]: page["native_text"] for page in data["pages"]}
        for note in data["notes"]:
            portions = []
            for location in note["content"]:
                start, end = location["native_range"]
                portions.append(source[location["page"]][start:end])
                assert len(location["quads"]) == end - start
            assert "\n".join(portions) == note["original_text"]
        for ref in data["references"]:
            start, end = ref["visible_label"]["native_range"]
            assert source[ref["page"]][start:end] == ref["original_text"]
            assert ref["insertion_offset"] == start


def test_cli_rejects_owner_only_and_password_protection(samples, tmp_path):
    code = '''
import sys, pymupdf
with pymupdf.open(sys.argv[1]) as doc:
    doc.save(sys.argv[2], encryption=pymupdf.PDF_ENCRYPT_AES_256,
             owner_pw="owner", user_pw=sys.argv[3])
'''
    output = tmp_path / "preserved.json"
    output.write_text("previous output", encoding="utf-8")
    for password in ("", "secret"):
        encrypted = tmp_path / ("protected-" + str(len(password)) + ".pdf")
        subprocess.run([sys.executable, "-c", code, str(samples / "simple.pdf"), str(encrypted), password],
                       check=True, capture_output=True, timeout=30)
        before = encrypted.read_bytes()
        result = subprocess.run([sys.executable, "-m", "experiments.m25_note_detection",
                                 str(encrypted), str(output)], capture_output=True, timeout=30)
        assert result.returncode != 0
        assert encrypted.read_bytes() == before
        assert output.read_text(encoding="utf-8") == "previous output"


def test_worker_mapping_mismatch_and_annotated_separator_are_not_fabricated(samples):
    code = '''
import pymupdf
from unittest.mock import patch
from pdf_annotator.worker import note_evidence as adapter
from pdf_annotator.worker.review_localization_text import base_textpage, EXTRACTION_FLAGS
with pymupdf.open() as doc:
    page = doc.new_page()
    page.insert_text((50, 100), "Ordinary native text.")
    annotation = page.add_line_annot((50, 400), (200, 400))
    annotation.update()
    page = doc.reload_page(page)
    evidence = adapter.extract_note_evidence(doc, 0)
    assert evidence.separators == ()
    real = base_textpage(page, EXTRACTION_FLAGS)
    class Mismatch:
        def extractText(self, sort=False):
            return "Native text differs from layout.\\n"
        def extractRAWDICT(self, sort=False):
            return real.extractRAWDICT(sort=False)
    def extract(page, flags):
        return Mismatch() if flags == EXTRACTION_FLAGS else base_textpage(page, flags)
    with patch.object(adapter, "base_textpage", extract):
        result = adapter.extract_note_evidence(doc, 0)
    assert not result.mapping_exact
    assert all(line.native_start is None for line in result.lines)
'''
    subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, timeout=30)


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_crop_rotation_canonical_coordinates(samples, rotation):
    data = read(samples, f"crop_rotation_{rotation}")
    note = data["notes"][0]
    assert note["content"][0]["bbox"][0] == pytest.approx(30)
    assert note["content"][0]["bbox"][1] == pytest.approx(600 - 30 - 9 * 1.075, abs=.02)
    assert note["status"] == "recognizable"
    assert data["references"][0]["link_status"] == "recognizable"


def test_inexact_native_mapping_explicit_and_does_not_fabricate_offsets():
    def line(text, y, size, block):
        return NativeLine(1, block, 0, text, (50, y, 400, y + size), size,
                          (NativeSpan(0, len(text), size, "Helvetica", 0, y + size),),
                          (None,) * len(text), None)
    lines = (line("Questo testo principale contiene diverse parole.", 100, 12, 0),
             line("1 Una nota con geometria non risolta.", 600, 9, 1))
    page = PageEvidence(1, 600, 800, "DIFFERENT NATIVE TEXT\n", lines, mapping_exact=False)
    result = detect_notes((page,))
    note = result.notes[0]
    assert note.label_placement.native_range is None
    assert not note.label_placement.geometry_exact
    assert "native_text_mapping_unresolved" in note.evidence
    payload = result.payload((page,))
    assert payload["pages"][0]["mapping_warning"]


def test_cli_repeat_determinism_source_protection_and_domain_imports(samples, tmp_path):
    source = samples / "simple.pdf"
    before = source.read_bytes()
    output = tmp_path / "diagnostic.json"
    command = [sys.executable, "-m", "experiments.m25_note_detection", str(source), str(output)]
    subprocess.run(command, check=True, capture_output=True, timeout=30)
    assert output.read_bytes() == (samples / "simple.json").read_bytes()
    subprocess.run(command, check=True, capture_output=True, timeout=30)
    assert source.read_bytes() == before
    failed = subprocess.run(command[:-1] + [str(source)], capture_output=True, timeout=30)
    assert failed.returncode != 0 and source.read_bytes() == before
    alias = tmp_path / "alias.pdf"
    import os
    os.link(source, alias)
    failed = subprocess.run(command[:-1] + [str(alias)], capture_output=True, timeout=30)
    assert failed.returncode != 0 and source.read_bytes() == before
    result = subprocess.run([sys.executable, "-c",
                            "import sys; import pdf_annotator.domain.note_detection; "
                            "assert not any(n.startswith(('pymupdf', 'PySide6')) for n in sys.modules)"],
                            capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr
