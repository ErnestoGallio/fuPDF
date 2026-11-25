from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys

import pytest

from pdf_annotator.domain.document_ir import (
    Attribute, Block, BlockKind, DocumentIR, Evidence, LinkState, NativeReference,
    Note, NoteKind, NoteReference, PhysicalPage, Provenance, TextRun, Transformation,
    diagnostic_json,
)
from pdf_annotator.domain.document_ir_m24 import from_m24, review_batches
from pdf_annotator.domain.text_batching import (
    Paragraph, audit_reconstruction, batches_payload, build_batches, read_pages, reconstruct_paragraphs,
)


def sample():
    pages = read_pages({"pages": [{"page": 1, "text": "Titolo\nCaffè 😀"},
                                  {"page": 2, "text": "fine\n \nAltro\n"}]})
    result = reconstruct_paragraphs(pages)
    return pages, result, from_m24("sample", pages, result)


def test_bridge_reuses_text_mapping_and_ids_independently_of_batches():
    pages, result, doc = sample()
    assert doc.omitted_whitespace is result.omitted_whitespace
    assert [b.content.id for b in doc.blocks] == [1, 2, 3]
    for block, paragraph in zip(doc.blocks, result.paragraphs):
        assert block.content is paragraph
        assert block.classification == Evidence.DETERMINISTIC
        assert block.runs == ()  # Unknown typography, not inferred plain style.
        assert block.provenance == Provenance()
    assert doc.blocks[1].content.pages == (1, 2)
    assert doc.blocks[1].content.separators == (7,)
    assert doc.notes == doc.references == ()
    assert all(b.kind == BlockKind.PARAGRAPH for b in doc.blocks)
    for threshold in (1, 8, 12000):
        assert review_batches(doc, threshold) == build_batches(result.paragraphs, threshold)
    assert from_m24("sample", pages) == doc
    assert audit_reconstruction(pages, result) == ()
    assert doc.pages == (PhysicalPage(1, len(pages[0].text)), PhysicalPage(2, len(pages[1].text)))


def synthetic():
    def text(id, value, kind=BlockKind.PARAGRAPH):
        return Block(id, kind, Paragraph(1, value, (), ()))
    blocks = (
        Block("sec1", BlockKind.SECTION, children=("heading", "body", "list")),
        Block("sec2", BlockKind.SECTION, children=("unknown",)),
        text("heading", "Titolo", BlockKind.HEADING),
        text("body", "Corpo1 e corpo2"),
        Block("list", BlockKind.LIST, children=("item",)),
        text("item", "voce", BlockKind.LIST_ITEM),
        text("unknown", "non classificato", BlockKind.UNCLASSIFIED),
        text("foot1", "Nota a piè pagina"), text("foot2", "Secondo paragrafo"),
        text("end1", "Nota finale sezione uno"), text("end2", "Nota finale sezione due"),
        text("enddoc", "Nota finale documento"),
    )
    return DocumentIR("synthetic", (PhysicalPage(1, 100), PhysicalPage(2, 100)), blocks,
                      ("sec1", "heading", "body", "list", "item", "sec2", "unknown"),
                      notes=(Note("foot", NoteKind.FOOTNOTE, "1", ("foot1", "foot2")),
                             Note("endA", NoteKind.ENDNOTE, "1", ("end1",), "sec1"),
                             Note("endB", NoteKind.ENDNOTE, "1", ("end2",), "sec2"),
                             Note("endDocument", NoteKind.ENDNOTE, None, ("enddoc",))),
                      references=(NoteReference("ref1", "body", 5, "foot", LinkState.CONFIRMED, "1"),
                                  NoteReference("ref2", "body", 14, "endA", LinkState.UNCERTAIN, "1"),
                                  NoteReference("ref3", "unknown", 0)))


def test_note_contract_hierarchy_restart_numbering_and_unresolved_relations():
    doc = synthetic()
    data = json.loads(diagnostic_json(doc))
    assert data["schema_version"] == 1
    assert len(data["notes"]) == 4
    assert doc.notes[0].content == ("foot1", "foot2")
    assert doc.notes[1].label == doc.notes[2].label == "1"
    assert doc.notes[1].id != doc.notes[2].id
    assert doc.notes[1].section_id != doc.notes[2].section_id
    assert doc.notes[3].section_id is None
    assert doc.references[2].note_id is None
    assert doc.blocks[6].classification == Evidence.UNRESOLVED
    assert diagnostic_json(doc) == diagnostic_json(doc)
    # Storage/page location is not logical reading order.
    assert replace(doc, blocks=tuple(reversed(doc.blocks))).reading_order == doc.reading_order
    with pytest.raises(ValueError, match="only body paragraphs"):
        review_batches(doc)


def test_formatting_and_native_transformation_contract_without_fake_geometry():
    _, _, doc = sample()
    block = doc.blocks[0]
    attrs = (Attribute("bold", False, Evidence.EXPLICIT), Attribute("italic", True, Evidence.EXPLICIT),
             Attribute("baseline", "superscript", Evidence.EXPLICIT),
             Attribute("link", None, Evidence.EXPLICIT), Attribute("font"))
    native = NativeReference(1, (3, 9), text_source="synthetic-native-v1")
    block = replace(block, runs=(TextRun(0, 3, attrs),), provenance=Provenance(
        LinkState.CONFIRMED, (native,), (Transformation("dehyphenation", 0, 3, (native,)),)))
    data = json.loads(diagnostic_json(replace(doc, blocks=(block, *doc.blocks[1:]))))
    assert data["blocks"][0]["runs"][0]["attributes"][0]["value"] is False
    assert data["blocks"][0]["provenance"]["native"][0]["quads"] == []
    with pytest.raises(ValueError):
        Attribute("bold", True)


def test_note_editorial_kind_and_scope_are_independent_of_physical_page():
    doc = synthetic()
    blocks = tuple(replace(b, provenance=Provenance(LinkState.CONFIRMED, (NativeReference(2),)))
                   if b.id == "foot1" else b for b in doc.blocks)
    doc = replace(doc, blocks=blocks)
    assert doc.notes[0].kind == NoteKind.FOOTNOTE
    assert doc.notes[0].section_id is None
    assert next(b for b in doc.blocks if b.id == "foot1").provenance.native[0].page == 2


def test_corrupt_m24_input_mapping_is_rejected_and_empty_document_is_valid():
    pages, result, _ = sample()
    with pytest.raises(ValueError, match="Invalid M24"):
        from_m24("bad", pages, replace(result, paragraphs=result.paragraphs[:-1]))
    assert review_batches(from_m24("empty", ())) == ()


@pytest.mark.parametrize("corrupt", [
    lambda d: replace(d, reading_order=("missing",)),
    lambda d: replace(d, blocks=(*d.blocks, d.blocks[0])),
    lambda d: replace(d, blocks=(replace(d.blocks[0], children=(d.blocks[0].id,)), *d.blocks[1:])),
    lambda d: replace(d, blocks=(replace(d.blocks[0], runs=(TextRun(0, 100),)), *d.blocks[1:])),
    lambda d: replace(d, blocks=(replace(d.blocks[0], provenance=Provenance(LinkState.CONFIRMED)), *d.blocks[1:])),
    lambda d: replace(d, references=(NoteReference("bad", d.blocks[0].id, 100),)),
    lambda d: replace(d, references=(NoteReference("bad", d.blocks[0].id, 0, "absent", LinkState.CONFIRMED),)),
])
def test_reject_invalid_structure_runs_and_links(corrupt):
    with pytest.raises(ValueError):
        corrupt(sample()[2])


def test_reject_note_cycles_scope_and_duplicate_body_content():
    doc = synthetic()
    for note in (replace(doc.notes[0], content=("body",)),
                 replace(doc.notes[0], section_id="body"), replace(doc.notes[0], content=("absent",))):
        with pytest.raises(ValueError):
            replace(doc, notes=(note, *doc.notes[1:]))


def test_real_prova_exact_m24_equivalence_and_offsets():
    source = Path("tmp/prova_m24d_spacing_fixed.text.json")
    if not source.exists():
        pytest.skip("Owner's normalized proof unavailable")
    pages = read_pages(json.loads(source.read_text(encoding="utf-8")))
    result = reconstruct_paragraphs(pages)
    doc = from_m24("prova", pages, result)
    assert len(doc.blocks) == 105
    assert [(b.content.id, b.content.pages) for b in doc.blocks if len(b.content.pages) > 1] == [
        (28, (2, 3)), (67, (6, 7)), (74, (7, 8)), (88, (9, 10))]
    batches = review_batches(doc)
    assert [len(b.paragraphs) for b in batches] == [33, 31, 20, 21]
    assert [b.characters for b in batches] == [11478, 11657, 11871, 9185]
    baseline = Path("tmp/prova_m24_2_spacing_fixed.batches.json")
    assert batches_payload(batches) == json.loads(baseline.read_text(encoding="utf-8"))
    for block, original in zip(doc.blocks, result.paragraphs):
        assert block.content is original
        for part in block.content.portions:
            assert block.content.text[part.paragraph_start:part.paragraph_end] == pages[part.source.page - 1].text[part.source.start:part.source.end]
    diagnostic = diagnostic_json(doc)
    assert diagnostic == diagnostic_json(from_m24("prova", pages))
    assert doc.notes == doc.references == ()


def test_cli_determinism_input_safety_and_no_engine_imports(tmp_path):
    source, output, batches = [tmp_path / name for name in ("source.json", "ir.json", "batches.json")]
    original = '{"pages":[{"page":1,"text":"paragrafo"}]}'
    source.write_text(original, encoding="utf-8")
    command = [sys.executable, "-m", "experiments.m25_document_ir", str(source), str(output)]
    for _ in range(2):
        run = subprocess.run(command + ["--batches", str(batches)], capture_output=True, text=True, timeout=20)
        assert run.returncode == 0, run.stderr
        content = output.read_bytes()
        if _ == 0:
            before = content
        assert content == before
    bad = subprocess.run([*command[:4], str(source)], capture_output=True, timeout=20)
    assert bad.returncode != 0
    assert source.read_text(encoding="utf-8") == original
    source.write_text('{"pages":[{"text":"paragrafo","page":1}]}', encoding="utf-8")
    subprocess.run(command, check=True, capture_output=True, timeout=20)
    assert output.read_bytes() == before
    code = "import sys; import pdf_annotator.domain.document_ir_m24; assert not any(m.startswith(('PySide6', 'pymupdf', 'docx')) for m in sys.modules)"
    subprocess.run([sys.executable, "-c", code], check=True, timeout=20)
