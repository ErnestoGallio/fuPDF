import json

from experiments.m25_note_detection import read_evidence
from pdf_annotator.domain.note_detection import detect_notes
from pdf_annotator.domain.note_projection import project_notes, reconstruct_native
from tests.test_note_projection import old_fixtures


def test_existing_63_pdf_fixtures_are_reversible_without_source_or_detector_mutation(old_fixtures):
    paths = list(old_fixtures.glob("*/*.pdf"))
    assert len(paths) == 63
    for path in paths:
        before = path.read_bytes()
        pages = read_evidence(path)
        diag = detect_notes(pages)
        snapshot = diag.json(pages)
        result = project_notes(pages, diag)
        assert reconstruct_native(result) == tuple((p.page, p.native_text) for p in pages), path.name
        assert diag.json(pages) == snapshot and path.read_bytes() == before
        assert json.loads(snapshot) == json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
