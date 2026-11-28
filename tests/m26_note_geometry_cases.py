"""PDF-owner cases for the selective geometry integration test."""

from dataclasses import replace

import pymupdf
import pytest

from pdf_annotator.domain.note_projection import EDITORIAL_POLICY, project_notes
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected
from pdf_annotator.worker import note_evidence, selective_note_evidence as selective
from pdf_annotator.worker.structured_text import extract_page
from tests import m25_note_content_fixtures, m25_note_fixtures


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    root = tmp_path_factory.mktemp("m26-note-geometry")
    m25_note_fixtures.create(root / "notes")
    m25_note_content_fixtures.create(root / "content")
    return root


def scan_both(document):
    full = selective.scan_note_geometry(document, mode="full")
    light = selective.scan_note_geometry(document)
    assert light.fallback is None
    assert light.diagnostics == full.diagnostics
    assert light.total_offsets == full.total_offsets
    for selected, complete in zip(light.pages, full.pages, strict=True):
        assert replace(selected, lines=complete.lines) == complete
        for line, other in zip(selected.lines, complete.lines, strict=True):
            if line.geometry_acquired:
                assert line == other
            else:
                assert line.quads == ()
                assert replace(line, quads=other.quads, geometry_acquired=True) == other
    return light, full


@pytest.mark.parametrize("name", ["simple", "numbering_restart", "ambiguous_reference",
                                  "no_notes", "crop_rotation_90"])
def test_existing_pdf_samples_through_b1_and_b2b(samples, name):
    with pymupdf.open(samples / "notes" / f"{name}.pdf") as document:
        light, full = scan_both(document)
        assert not document.is_dirty
        contexts = []
        for index in range(document.page_count):
            extract_page(document, index, capture=contexts)
    projections = [project_notes(scan.pages, scan.diagnostics) for scan in (light, full)]
    assert replace(projections[0], original=full.pages) == projections[1]
    projected, original = [reconstruct_projected(p, tuple(contexts)) for p in projections]
    assert replace(projected, projection=original.projection, ledger=original.ledger) == original
    assert vars(projected.ledger) == vars(original.ledger)
    if name == "simple":
        ref, = light.diagnostics.references
        assert "small_elevated_span" in ref.evidence
        assert ref.link_status == "recognizable"
        assert ref.insertion_point and ref.visible_label.geometry_exact
        assert 0 < light.requested_offsets < light.total_offsets
    if name == "no_notes":
        assert not light.diagnostics.notes
        assert light.raw_pages == light.requested_offsets == 0


@pytest.mark.parametrize("name", ["continuation", "ambiguous_continuation"])
def test_multipage_and_unsupported_continuations(samples, name):
    with pymupdf.open(samples / "content" / f"{name}.pdf") as document:
        light, _ = scan_both(document)
    note, = light.diagnostics.notes
    if name == "continuation":
        assert [segment.page for segment in note.segments] == [1, 2]
        assert all(location.geometry_exact for location in note.content)
        assert light.raw_pages == 2
    else:
        assert len(note.segments) == 1
        assert note.content_integrity == "potentially_partial"
        assert light.raw_pages == 1


def test_contested_continuation_is_hydrated_without_assigning_an_owner():
    with pymupdf.open() as document:
        first = document.new_page()
        first.insert_text((50, 100), "Questo corpo principale contiene diverse parole.", fontsize=12)
        first.draw_line((50, 580), (200, 580))
        first.insert_text((50, 600), "1 Questa nota rimane aperta", fontsize=9)
        first.insert_text((50, 600), "2 Questa seconda nota rimane aperta", fontsize=9)
        second = document.new_page()
        second.insert_text((50, 100), "Questo corpo principale contiene diverse parole.", fontsize=12)
        second.insert_text((50, 600), "una prosecuzione con proprieta non decidibile.", fontsize=9)
        light, _ = scan_both(document)
    hypothesis, = light.diagnostics.continuations
    assert len(hypothesis.note_candidates) == 2 and hypothesis.status == "unresolved"
    assert all(location.geometry_exact for location in hypothesis.lines)
    assert all(len(note.segments) == 1 for note in light.diagnostics.notes)


def test_editorial_policy_uses_the_same_ownership_with_selective_and_full_geometry(samples):
    with pymupdf.open(samples / "content" / "consecutive_notes.pdf") as document:
        selective, full = scan_both(document)
        contexts = []
        for index in range(document.page_count):
            extract_page(document, index, capture=contexts)
    projections = [project_notes(scan.pages, scan.diagnostics, policy=EDITORIAL_POLICY)
                   for scan in (selective, full)]
    assert replace(projections[0], original=full.pages) == projections[1]
    assert any(d.admitted and not d.reliable_reference_ids for d in projections[0].decisions)
    light, reference = [reconstruct_projected(projection, tuple(contexts)) for projection in projections]
    assert light.body == reference.body and vars(light.ledger) == vars(reference.ledger)
    light_layout, reference_layout = [reconstruct_projected(projection, tuple(contexts), layout=True)
                                      for projection in projections]
    assert light_layout.body == reference_layout.body
    assert vars(light_layout.ledger) == vars(reference_layout.ledger)
    assert light_layout.projection is projections[0] and reference_layout.projection is projections[1]
    from pdf_annotator.domain.editorial_classification import classify_editorial
    classified = classify_editorial(light_layout)
    complete = classify_editorial(reference_layout)
    assert [(e.id,e.role,classified.text(e)) for e in classified.elements] == [
        (e.id,e.role,complete.text(e)) for e in complete.elements
    ]
    note_views = [e for e in classified.elements if e.role == "note"]
    assert note_views
    assert {item for e in note_views for item in e.note_intervals} == {
        item for item in projections[0].intervals if item.note_id is not None
    }


def test_editorial_policy_can_keep_the_anchored_prefix_of_an_incomplete_endnote(samples):
    with pymupdf.open(samples / "notes" / "chapter_endnotes.pdf") as document:
        scan, _ = scan_both(document)
    first, second = scan.diagnostics.notes
    assert first.proposed_type == "endnote" and scan.diagnostics.sections[0].status == "recognizable"
    diag = replace(scan.diagnostics, notes=(replace(first, content_integrity="potentially_partial"), second))
    result = project_notes(scan.pages, diag, policy=EDITORIAL_POLICY)
    partial, = [p for p in result.partial if p.note_id == first.id]
    assert partial.initial_lines == 1
    assert any(r.target_note_id == first.id and r.target_admitted for r in result.references)


def test_no_text_pages_keep_their_native_page_numbers():
    with pymupdf.open() as document:
        document.new_page()
        document.new_page().draw_line((50, 50), (100, 50))
        document.new_page().insert_text((50, 50), "A full line of ordinary text.")
        light, _ = scan_both(document)
    assert [page.page for page in light.pages] == [1, 2, 3]
    assert not light.pages[0].lines and not light.pages[1].lines
    assert light.pages[1].separators
    assert light.raw_pages == light.requested_offsets == 0


def test_acquired_but_invalid_glyph_does_not_trigger_fallback(samples, monkeypatch):
    original = note_evidence.character_quad

    def without_markers(direction, span, char, bounds):
        return None if char["c"] == "1" else original(direction, span, char, bounds)

    monkeypatch.setattr(note_evidence, "character_quad", without_markers)
    monkeypatch.setattr(selective, "character_quad", without_markers)
    with pymupdf.open(samples / "notes" / "simple.pdf") as document:
        light, _ = scan_both(document)
    note, = light.diagnostics.notes
    assert note.label_placement.quads == (None,)
    assert not note.label_placement.geometry_exact
    assert "partial_character_geometry" in note.evidence
    assert any(not line.geometry_acquired and line.quads == () for line in light.pages[0].lines)


@pytest.mark.parametrize("change", ["wrong_text", "wrong_span", "missing_line", "wrong_unrequested_line"])
def test_rawdict_disagreement_discards_all_provisional_pages(samples, monkeypatch, change):
    native_lines = selective._native_lines
    page_number, line_index = (1, 4) if change == "wrong_unrequested_line" else (2, 0)

    def mismatched_lines(extraction, page, *, raw):
        for index, (line, layout) in enumerate(native_lines(extraction, page, raw=raw)):
            if raw and page == page_number and index == line_index:
                if change == "missing_line":
                    continue
                if change in ("wrong_text", "wrong_unrequested_line"):
                    line = replace(line, text=line.text[::-1])
                else:
                    span, *rest = line.spans
                    line = replace(line, spans=(replace(span, baseline=span.baseline + 1), *rest))
            yield line, layout

    monkeypatch.setattr(selective, "_native_lines", mismatched_lines)
    with pymupdf.open(samples / "notes" / "numbering_restart.pdf") as document:
        full = selective.scan_note_geometry(document, mode="full")
        result = selective.scan_note_geometry(document)
    assert result.pages == full.pages
    assert result.diagnostics == full.diagnostics
    assert result.mode == "full"
    assert result.fallback == f"DICT/RAWDICT line mismatch on page {page_number}"
    assert result.raw_pages == full.raw_pages + page_number
    assert result.requested_offsets == full.total_offsets


def test_preliminary_native_text_mismatch_uses_full_source(samples, monkeypatch):
    native_lines = selective._native_lines

    def mismatched_lines(extraction, page, *, raw):
        for line, layout in native_lines(extraction, page, raw=raw):
            yield replace(line, text=line.text[::-1]), layout

    monkeypatch.setattr(selective, "_native_lines", mismatched_lines)
    with pymupdf.open(samples / "notes" / "simple.pdf") as document:
        full = selective.scan_note_geometry(document, mode="full")
        result = selective.scan_note_geometry(document)
    assert result.pages == full.pages
    assert result.diagnostics == full.diagnostics
    assert result.fallback == "DICT native text mismatch on page 1"
    assert result.raw_pages == 1


def test_new_final_placement_forces_complete_acquisition(samples, monkeypatch):
    requested_lines = selective._requested_lines
    calls = 0

    def hide_preliminary_placements(diagnostics):
        nonlocal calls
        calls += 1
        return {} if calls == 1 else requested_lines(diagnostics)

    monkeypatch.setattr(selective, "_requested_lines", hide_preliminary_placements)
    with pymupdf.open(samples / "notes" / "simple.pdf") as document:
        full = selective.scan_note_geometry(document, mode="full")
        result = selective.scan_note_geometry(document)
    assert result.diagnostics == full.diagnostics
    assert result.pages == full.pages
    assert result.fallback == "Final diagnostics require additional lines"


def test_dense_endnotes_hydrate_every_candidate_even_when_no_savings():
    with pymupdf.open() as document:
        page = document.new_page(width=600, height=1800)
        page.insert_text((50, 45), "Note", fontsize=18)
        for number in range(1, 61):
            page.insert_text((50, 50 + number * 25), f"{number} Nota editoriale numerata.", fontsize=10)
        light, _ = scan_both(document)
    assert len(light.diagnostics.notes) == 60
    assert light.raw_pages == 1
    assert light.requested_offsets == light.total_offsets
