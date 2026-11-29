"""Qt interaction coverage for annotation handles and logical sidebar rows."""

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QToolButton

from pdf_annotator.app.main_window import MainWindow
from pdf_annotator.domain.annotation_commands import CommandSource
from pdf_annotator.domain.annotation_inventory import (
    AnnotationCapabilities, AnnotationDetail, AnnotationGeometry, AnnotationSummary,
)
from pdf_annotator.domain.annotation_models import AnnotationModel, AnnotationOwnership
from pdf_annotator.domain.geometry import PdfPoint, PdfQuad, PdfRect
from pdf_annotator.domain.identifiers import new_annotation_id, new_command_id
from pdf_annotator.domain.kinds import AnnotationKind
from pdf_annotator.domain.styles import FreeTextStyle, HighlightStyle, InkStyle
from pdf_annotator.domain.targets import (
    BoundaryAffinity, CalloutTarget, InkTarget, RectTarget, TextInsertionTarget, TextRangeTarget,
)
from pdf_annotator.viewer.pdf_view import TEXT_BOX_RESIZE_HANDLE_HIT_RADIUS
from tests.conftest import close_window_discard, wait_until


def opened(window, path):
    window.open_paths([str(path)])
    wait_until(lambda: any(session.canonical_path == str(path) and session.inventory_complete
                           and session.document_id in window._widgets
                           for session in window.manager.sessions.values()))
    return window.tabs.currentWidget()


def app_model(view, kind, target, text, style=None, *, source=CommandSource.UI):
    session = view.session
    model = AnnotationModel(new_annotation_id(), session.document_id, session.document_generation,
                            kind, target, text, style, AnnotationOwnership.CREATED_BY_APP, source)
    logical_id = model.annotation_id.value
    session.annotations[logical_id] = model
    session.annotation_inventory[logical_id] = view.window().manager._app_annotation_summary(model)
    session.annotation_details[logical_id] = AnnotationDetail(logical_id, text or "")
    return logical_id


def native_summary(view, logical_id, page, kind, rect, *, line=(), resizable=False):
    inventory = view.session.annotation_inventory
    inventory[logical_id] = AnnotationSummary(
        logical_id, page, kind, kind, AnnotationGeometry(rect, text_rect=rect, line=line),
        "Contenuto", None, None, None, {},
        AnnotationCapabilities(movable=resizable, resizable=resizable), (), False)
    view.session.annotation_details[logical_id] = AnnotationDetail(logical_id, "Contenuto completo")
    return logical_id


def pdf_point(view, page, x, y):
    return QPointF(*view.coordinate_mapper(page).canonical_to_viewport((x, y))).toPoint()


def test_page_click_expands_and_reveals_each_logical_row(tmp_path, app, pdf_fixture_copy):
    window = MainWindow()
    window.resize(1150, 870)
    window.show()
    try:
        view = opened(window, pdf_fixture_copy(tmp_path / "selezioni.pdf", pages=2))
        view.set_zoom(.70)
        sidebar = window.annotation_sidebar
        for index in range(35):
            native_summary(view, f"spacer-{index}", 0, "square", PdfRect(10, 10, 20, 20))
        cases = [
            (app_model(view, AnnotationKind.INK, InkTarget(0, ((PdfPoint(190, 55), PdfPoint(230, 55)),)),
                       None, InkStyle()), (210, 55)),
            (app_model(view, AnnotationKind.TEXT_BOX, RectTarget(0, PdfRect(190, 78, 265, 108)),
                       "Testo completo", FreeTextStyle()), (225, 93)),
            (app_model(view, AnnotationKind.CALLOUT,
                       CalloutTarget(0, PdfRect(190, 130, 260, 160), PdfPoint(145, 165)),
                       "Callout", FreeTextStyle()), (225, 145)),
        ]
        for kind, y in ((AnnotationKind.HIGHLIGHT, 185), (AnnotationKind.DELETE_TEXT, 220),
                        (AnnotationKind.REPLACE_TEXT, 255)):
            quad = PdfQuad(PdfPoint(190, y), PdfPoint(265, y), PdfPoint(190, y + 14), PdfPoint(265, y + 14))
            logical_id = app_model(view, kind, TextRangeTarget.create(0, (quad,), "testo"),
                                   "Proposta completa", HighlightStyle() if kind == AnnotationKind.HIGHLIGHT else None,
                                   source=CommandSource.AI if kind == AnnotationKind.REPLACE_TEXT else CommandSource.UI)
            cases.append((logical_id, (225, y + 7)))
        target = TextInsertionTarget(new_command_id(), 0, PdfPoint(225, 310), BoundaryAffinity.BEFORE,
                                     context_after="testo", snapshot_id=new_command_id(),
                                     char_index=0, boundary_top=PdfPoint(225, 293))
        cases.append((app_model(view, AnnotationKind.INSERT_TEXT, target, "Inserimento completo"), (225, 302)))
        cases.append((native_summary(view, "line", 0, "line", PdfRect(190, 330, 265, 335),
                                     line=(PdfPoint(190, 332), PdfPoint(265, 332))), (225, 332)))
        cases.append((native_summary(view, "square", 0, "square", PdfRect(190, 355, 265, 380)), (225, 367)))
        first, point = cases[0]
        first_summary = view.session.annotation_inventory.pop(first)
        window.manager.inventory_changed.emit(view.session.document_id)

        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pdf_point(view, 0, *point))
        assert not sidebar.isVisible()
        assert view.session.selected_annotation_id == first
        assert view.session.pending_annotation_expansion == first
        sidebar.show()
        assert sidebar.list.currentItem() is None and not sidebar.detail.isVisible()
        view.session.annotation_inventory[first] = first_summary
        window.manager.inventory_changed.emit(view.session.document_id)
        wait_until(sidebar.detail.isVisible)
        assert sidebar.list.currentItem().data(Qt.ItemDataRole.UserRole) == first
        activated = []
        sidebar.annotation_activated.connect(activated.append)
        for logical_id, point in cases:
            sidebar.list.verticalScrollBar().setValue(0)
            y_before = view.verticalScrollBar().value()
            pixel = pdf_point(view, 0, *point)
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pixel)
            item = sidebar.list.currentItem()
            assert item.data(Qt.ItemDataRole.UserRole) == view.session.selected_annotation_id == logical_id
            assert sidebar.list.selectedItems() == [item]
            assert sidebar.list.verticalScrollBar().value() > 0
            assert sidebar.list.viewport().rect().contains(sidebar.list.visualItemRect(item))
            assert sidebar.detail.toPlainText().startswith(view.session.annotation_details[logical_id].contents)
            assert view.verticalScrollBar().value() == y_before
            assert view._text_editor is None
            card = sidebar.list.itemWidget(item)
            assert card and sidebar.detail.isVisible()
            QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pixel)
            assert sidebar.list.itemWidget(item) is card
        assert activated == []

        sidebar.list.itemWidget(item).findChild(QToolButton).click()
        assert not sidebar.detail.isVisible()
        QTest.keyClick(sidebar.list, Qt.Key.Key_Return)
        assert sidebar.detail.isVisible()
        first_item = next(sidebar.list.item(i) for i in range(sidebar.list.count())
                          if sidebar.list.item(i).data(Qt.ItemDataRole.UserRole) == first)
        sidebar.list.setCurrentItem(first_item)
        assert activated == [first] and view.selected_ink_id == first and view.selected_inventory_id is None
        other = opened(window, pdf_fixture_copy(tmp_path / "altra-scheda.pdf", pages=1))
        assert other is not view and sidebar.list.currentItem() is None
        window.tabs.setCurrentWidget(view)
        assert sidebar.list.currentItem().data(Qt.ItemDataRole.UserRole) == first
        view.verticalScrollBar().setValue(view.verticalScrollBar().maximum())
        assert view.session.selected_annotation_id == first
        QTest.keyClick(view, Qt.Key.Key_Escape)
        assert view.session.selected_annotation_id is None
        assert sidebar.list.selectedItems() == [] and not sidebar.detail.isVisible()
    finally:
        close_window_discard(window)


def test_resize_cursor_and_drag_start_share_all_four_corners(tmp_path, app, pdf_fixture_copy):
    window = MainWindow()
    window.resize(1150, 850)
    window.show()
    try:
        view = opened(window, pdf_fixture_copy(tmp_path / "maniglie.pdf", geometry=True))
        box = PdfRect(125, 145, 230, 210)
        for page, zoom in ((0, .65), (1, 1.20), (2, .80), (3, .95)):
            for kind in (AnnotationKind.TEXT_BOX, AnnotationKind.CALLOUT, None):
                if kind is None:
                    logical_id = native_summary(view, "native-box", page, "text_box", box, resizable=True)
                else:
                    target = (RectTarget(page, box) if kind == AnnotationKind.TEXT_BOX else
                              CalloutTarget(page, box, PdfPoint(60, 240)))
                    logical_id = app_model(view, kind, target, "Testo", FreeTextStyle())
                view.set_zoom(zoom)
                view.select_inventory_annotation(logical_id, reveal=True)
                for corner, x, y in (("tl", box.x0, box.y0), ("tr", box.x1, box.y0),
                                     ("bl", box.x0, box.y1), ("br", box.x1, box.y1)):
                    edge = pdf_point(view, page, x, y)
                    center = pdf_point(view, page, (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2)
                    dx = -1 if edge.x() < center.x() else 1
                    dy = -1 if edge.y() < center.y() else 1
                    radius = int(TEXT_BOX_RESIZE_HANDLE_HIT_RADIUS)
                    outside = edge + QPoint(dx * (radius + 2), 0)
                    view._update_hover_cursor(QPointF(outside), Qt.KeyboardModifier.NoModifier)
                    assert view.viewport().cursor().shape() == Qt.CursorShape.ArrowCursor
                    for point in (edge, edge + QPoint(dx * (radius - 1), 0)):
                        view._update_hover_cursor(QPointF(point), Qt.KeyboardModifier.NoModifier)
                        forward = (dx == dy)
                        expected = Qt.CursorShape.SizeFDiagCursor if forward else Qt.CursorShape.SizeBDiagCursor
                        assert view.viewport().cursor().shape() == expected
                        QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
                        QTest.mouseMove(view.viewport(), point + QPoint(dx * 18, dy * 18), delay=1)
                        if kind == AnnotationKind.TEXT_BOX:
                            gesture = view._text_box_move
                            assert gesture.resizing_corner == corner
                            preview = gesture.rect
                        elif kind == AnnotationKind.CALLOUT:
                            gesture = view._callout_move
                            assert gesture.action == corner and gesture.anchor == gesture.target.anchor
                            preview = gesture.rect
                        else:
                            gesture = view.external_interaction.gesture
                            assert gesture.action == corner
                            preview = gesture.box
                        assert preview.x1 - preview.x0 > box.x1 - box.x0
                        assert preview.y1 - preview.y0 > box.y1 - box.y0
                        assert (preview.x1 if "l" in corner else preview.x0) == (box.x1 if "l" in corner else box.x0)
                        assert (preview.y1 if "t" in corner else preview.y0) == (box.y1 if "t" in corner else box.y0)
                        QTest.keyClick(view, Qt.Key.Key_Escape)
                        QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=point)
                view.session.annotations.pop(logical_id, None)
                view.session.annotation_inventory.pop(logical_id)
        assert view.session.document_revision == 0
    finally:
        close_window_discard(window)
