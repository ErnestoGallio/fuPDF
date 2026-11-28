from dataclasses import replace

import pytest

from pdf_annotator.domain.note_content import EDITORIAL_TAIL_UNRESOLVED
from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_evidence import ContinuationHypothesis, placement
from pdf_annotator.domain.note_projection import (
    EDITORIAL_POLICY, NativeInterval, UncertainResidual, project_notes, reconstruct_native,
    validate_projection,
)
from pdf_annotator.domain.note_projection_json import projection_payload
from pdf_annotator.domain.normalization_ledger import NativeLineOrigin, NativeTextSource
from pdf_annotator.domain.projected_boundaries import NativeM24Context
from pdf_annotator.domain.projected_reconstruction import reconstruct_projected, validate_projected
from pdf_annotator.domain.projected_reconstruction_json import projected_payload
from tests.m25_note_delimitation_fixtures import native_case
from tests.m25_note_projection_fixtures import build


def editorial(pages, diagnostics):
    return project_notes(pages, diagnostics, policy=EDITORIAL_POLICY)


def contexts(pages):
    return tuple(NativeM24Context(NativeTextSource(page.page, page.native_text, tuple(
        NativeLineOrigin(line.block, line.line, line.native_start, line.native_start + len(line.text))
        for line in page.lines)), frozenset(), frozenset()) for page in pages)


@pytest.mark.parametrize("link", ["absent", "ambiguous", "unresolved"])
def test_complete_note_owns_its_text_regardless_of_link_certainty(link):
    pages, diag = build("no_link" if link == "absent" else "simple")
    if diag.references:
        diag = replace(diag, references=(replace(diag.references[0], link_status=link),))
    old = project_notes(pages, diag)
    result = editorial(pages, diag)
    assert not old.decisions[0].admitted
    assert result.decisions[0].admitted and not result.partial
    assert not result.decisions[0].reliable_reference_ids
    assert not any(ref.target_note_id or ref.target_admitted for ref in result.references)
    reconstructed = reconstruct_projected(result, contexts(pages))
    assert not any(ref.usable for ref in reconstructed.references)
    assert validate_projected(reconstructed)["note_characters"] == len(diag.notes[0].original_text)


def test_partial_note_separates_prefix_leaves_its_uncertain_tail_and_preserves_link():
    pages = native_case("uncertain_tail")
    diag = detect_notes(pages)
    note = diag.notes[0]
    assert EDITORIAL_TAIL_UNRESOLVED in note.integrity_evidence
    result = editorial(pages, diag)
    assert result.partial[0].initial_lines == 1 and result.partial[0].note_id == note.id
    assert result.decisions[0].note is note and result.decisions[0].admitted
    tail, = [row for row in pages[0].lines if row.block == 11]
    assert any(row.source == NativeInterval(1, tail.native_start, tail.native_start + len(tail.text))
               and note.id in row.note_ids and "possible_editorial_tail" in row.reasons
               for row in result.uncertain)
    assert reconstruct_native(result) == ((1, pages[0].native_text),)
    rebuilt = reconstruct_projected(result, contexts(pages))
    assert tail.text in rebuilt.pages[0].text
    assert note.original_text not in rebuilt.pages[0].text
    assert [r.original.target_note_id for r in rebuilt.references if r.usable] == [note.id]
    assert validate_projected(rebuilt)["body_note_overlap"] == 0


def test_partial_stops_at_contested_suffix_and_preserves_all_original_ranges():
    pages, diag = build("two_pages")
    n, = diag.notes
    hypothesis = ContinuationHypothesis(2, n.segments[-1].lines, (n.logical_id,), ("ownership_not_confirmed",))
    diag = replace(diag, notes=(replace(n, content_integrity="potentially_partial"),),
                   continuations=(hypothesis,))
    result = editorial(pages, diag)
    assert [(part.note_id, part.initial_lines) for part in result.partial] == [(n.id, 1)]
    assert [i.source.page for i in result.intervals if i.note_id] == [1]
    assert any(u.source.page == 2 and "contested_continuation" in u.reasons for u in result.uncertain)
    rebuilt = reconstruct_projected(result, contexts(pages))
    assert validate_projected(rebuilt)["body_note_overlap"] == 0


def test_partial_without_link_requires_separator_as_independent_support():
    pages, diag = build("no_link")
    n, = diag.notes
    n = replace(n, content_integrity="potentially_partial")
    assert not editorial(pages, replace(diag, notes=(n,))).decisions[0].admitted
    n = replace(n, evidence=n.evidence + ("near_horizontal_separator",))
    result = editorial(pages, replace(diag, notes=(n,)))
    assert len(result.partial) == 1
    assert not result.decisions[0].reliable_reference_ids


def test_later_contradictory_backlink_cannot_anchor_a_partial_note():
    pages, diag = build("multiple")
    first, other = diag.notes
    first = replace(first, content_integrity="potentially_partial")
    other = replace(other, reference_candidates=other.reference_candidates + first.reference_candidates)
    result = editorial(pages, replace(diag, notes=(first, other)))
    assert not result.decisions[0].admitted
    assert not result.decisions[0].reliable_reference_ids
    assert result.references[0].target_note_id is None


@pytest.mark.parametrize("name", ["ambiguous", "overlap", "missing_provenance", "incoherent_segments", "no_notes"])
def test_ownership_remains_conservative_for_negative_and_conflicting_cases(name):
    pages, diag = build(name)
    result = editorial(pages, diag)
    assert not any(d.admitted for d in result.decisions)
    assert not any(i.note_id for i in result.intervals)
    assert reconstruct_native(result) == tuple((p.page, p.native_text) for p in pages)
    if name == "no_notes":
        assert all(r.target_note_id is None for r in result.references)
    if name == "overlap":
        assert len(result.uncertain) == 1 and result.uncertain[0].note_ids == ("n1", "n2")


@pytest.mark.parametrize("name", ["similar_body", "different_font", "outside_lane", "separate_bibliography"])
def test_unrelated_text_remains_unowned(name):
    pages = native_case(name)
    result = editorial(pages, detect_notes(pages))
    for line in pages[0].lines:
        if 11 <= line.block < 99:
            marker = placement(line)
            assert all((i.source.start, i.source.end) != marker.native_range
                       for i in result.intervals if i.note_id)


def test_reconstruction_rejects_invented_uncertainty_and_legacy_serializer_rejects_policy():
    pages, diag = build("simple")
    result = editorial(pages, diag)
    note_owned, = [p.source for p in result.intervals if p.note_id]
    invalid = replace(result, uncertain=(UncertainResidual(note_owned, ("n1",), ("invented",)),))
    with pytest.raises(ValueError, match="outside the residual"):
        validate_projection(invalid)
    (part, *_) = [p for p in result.intervals if not p.note_id]
    forged = replace(result, uncertain=(UncertainResidual(part.source, ("n1",), ("invented",)),))
    with pytest.raises(ValueError, match="admission policy"):
        reconstruct_projected(forged, contexts(pages))
    with pytest.raises(ValueError, match="M25"):
        projection_payload(result)
    with pytest.raises(ValueError, match="M25"):
        projected_payload(reconstruct_projected(result, contexts(pages)))
