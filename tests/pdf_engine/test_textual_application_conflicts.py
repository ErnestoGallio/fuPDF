from types import SimpleNamespace

from pdf_annotator.domain.editorial_localization import LineGeometry
from pdf_annotator.domain.geometry import PdfPoint, PdfQuad
from pdf_annotator.domain.normalization_ledger import NativeRange
from pdf_annotator.domain.targets import BoundaryAffinity, TextInsertionTarget, TextRangeTarget
from pdf_annotator.worker.review_application import _target_conflict
from pdf_annotator.worker.textual_review import _textual_range_conflict


def location(start, stop, line, top):
    native = NativeRange(1, start, stop, 0, line)
    quad = PdfQuad(PdfPoint(0, top), PdfPoint(5, top), PdfPoint(0, top+10), PdfPoint(5, top+10))
    return SimpleNamespace(native=(native,), geometry=(LineGeometry(native, (quad,)),))


def test_proven_adjacent_rows_allow_only_edge_overlap():
    first = location(0, 5, 0, 0)
    next_row = location(6, 11, 1, 9)
    assert not _textual_range_conflict(first, next_row)
    assert _textual_range_conflict(first, location(6, 11, 0, 9))
    assert _textual_range_conflict(first, location(6, 11, 1, 4))
    assert _textual_range_conflict(first, location(4, 11, 1, 20))


def test_geometry_fallback_preserves_range_and_insert_conflicts():
    first = TextRangeTarget.create(0, location(0, 5, 0, 0).geometry[0].quads, "first")
    unknown = TextRangeTarget.create(0, location(6, 11, 1, 9).geometry[0].quads, "other")
    caret = TextInsertionTarget.create(0, PdfPoint(2, 6), BoundaryAffinity.BEFORE, context_after="rst")
    same_caret = TextInsertionTarget.create(0, PdfPoint(2, 6), BoundaryAffinity.BEFORE, context_after="xyz")
    assert _target_conflict(first, unknown)
    assert _target_conflict(first, caret)
    assert _target_conflict(caret, same_caret)
