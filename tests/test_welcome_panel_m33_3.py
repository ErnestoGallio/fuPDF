"""Exercise the welcome surface through the normal document entry points."""

import pytest
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from pdf_annotator.app.branding import application_version
from pdf_annotator.app.main_window import MainWindow
from tests.conftest import close_window_discard, wait_until


@pytest.fixture
def window(app):
    window = MainWindow()
    window.show()
    yield window
    close_window_discard(window)


def test_welcome_stays_centered_when_window_resizes(window, app):
    assert window.welcome.isVisible()
    assert window.tabs.count() == 0
    title = next(label for label in window.welcome.findChildren(QLabel)
                 if label.text() == "Apri un PDF")
    expected_labels = {
        "Apri un PDF", "Trascina un documento in questa finestra",
        "Ctrl+O", f"fuPDF · v{application_version()}",
    }
    assert expected_labels <= {label.text() for label in window.welcome.findChildren(QLabel)}
    assert any(label.pixmap() and not label.pixmap().isNull()
               for label in window.welcome.findChildren(QLabel))
    for width, height in ((530, 350), (1040, 690)):
        window.resize(width, height)
        app.processEvents()
        panel = window.welcome
        assert panel.y() == window.chrome_menu_bar.height()
        assert panel.geometry().bottom() == window.tabs.height() - 1
        assert panel.width() == window.tabs.width()
        button = panel.open_button
        assert abs(button.mapTo(panel, button.rect().center()).x() - panel.width() // 2) <= 1
        assert panel.rect().contains(title.mapTo(panel, title.rect().center()))
        assert panel.verticalScrollBar().maximum() == 0


@pytest.mark.parametrize("shortcut", [False, True])
def test_welcome_open_entries_cancel_and_then_open(window, tmp_path, pdf_fixture_copy, shortcut):
    path = pdf_fixture_copy(tmp_path / "Prova.pdf")

    def open_picker():
        if shortcut:
            window.activateWindow()
            wait_until(window.isActiveWindow)
            QTest.keyClick(window, Qt.Key.Key_O, Qt.KeyboardModifier.ControlModifier)
        else:
            QTest.mouseClick(window.welcome.open_button, Qt.MouseButton.LeftButton)
        wait_until(lambda: window.file_dialog is not None and window.file_dialog.isVisible())

    open_picker()
    window.file_dialog.reject()
    wait_until(lambda: window.file_dialog is None)
    assert window.welcome.isVisible() and not window.manager.sessions

    open_picker()
    window.file_dialog.selectFile(str(path))
    window.file_dialog.accept()
    wait_until(lambda: window.tabs.count() == 1)
    assert not window.welcome.isVisible()
    assert window.tabs.tabText(0) == path.name
    window.tabs.tabCloseRequested.emit(0)
    wait_until(lambda: window.tabs.count() == 0)
    assert window.welcome.isVisible()


def _drop(window, urls):
    data = QMimeData()
    data.setUrls(urls)
    point = window.welcome.geometry().center() + window.tabs.pos()
    actions = Qt.DropAction.CopyAction | Qt.DropAction.MoveAction
    enter = QDragEnterEvent(point, actions, data, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(window, enter)
    if not enter.isAccepted():
        return False
    drop = QDropEvent(QPointF(point), actions, data, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(window, drop)
    return drop.isAccepted() and drop.dropAction() == Qt.DropAction.CopyAction


def test_welcome_drop_uses_same_concurrent_open_flow_after_invalid_pdf(window, tmp_path, pdf_fixture_copy):
    assert not _drop(window, [QUrl("https://example.test/external.pdf"),
                              QUrl.fromLocalFile(str(tmp_path / "testo.txt"))])
    assert window.welcome.isVisible() and not window.manager.pending_open_count

    bad = tmp_path / "Non valido.pdf"
    bad.write_bytes(b"%PDF-1.7\ncorrupt")
    assert _drop(window, [QUrl.fromLocalFile(str(bad))])
    wait_until(lambda: bool(window.statusBar().currentMessage()) and not window.manager.sessions)
    assert window.welcome.isVisible()

    first = pdf_fixture_copy(tmp_path / "Prima prova.PDF")
    second = pdf_fixture_copy(tmp_path / "Seconda prova.pdf")
    assert _drop(window, [QUrl.fromLocalFile(str(path)) for path in (first, second, first)])
    wait_until(lambda: window.tabs.count() == 2 and not window.manager.pending_open_count)
    assert not window.welcome.isVisible() and window.manager.workers_started == 3
    assert {window.tabs.tabText(i) for i in range(2)} == {first.name, second.name}
    window.tabs.tabCloseRequested.emit(0)
    wait_until(lambda: window.tabs.count() == 1)
    assert not window.welcome.isVisible()
