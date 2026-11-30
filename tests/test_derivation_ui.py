"""Drive the File menu, page grid, file dialogs and production worker."""

import os
from pathlib import Path
import subprocess
import sys

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from pdf_annotator.app.derivation_selection import PageSelection
from pdf_annotator.app.main_window import MainWindow
from pdf_annotator.worker import document_service
from pdf_annotator.worker.protocol import Operation
from tests.conftest import wait_until
from tests.test_review_dialog import opened
from tests.test_review_snapshot import checkpoint, read
from tests.test_save_m15 import ink, submit


@pytest.fixture
def window(app):
    instance = MainWindow()
    instance.show()
    yield instance
    if instance.derivation_dialog is not None:
        instance.derivation_dialog.reject()
        wait_until(lambda: instance.manager.derivations.pending is None)
        if instance.derivation_dialog is not None:
            instance.derivation_dialog.reject()
    assert instance.manager.request_shutdown(discard_changes=True)
    wait_until(lambda: instance.manager.is_shutdown)
    instance.close()


def make(path, count, *extra):
    subprocess.run([sys.executable, "-m", "tests.derivation_ui_fixture", str(path), str(count), *extra],
                   check=True, timeout=45)
    return path


def click(widget, modifier=Qt.KeyboardModifier.NoModifier, position=None):
    if position is None:
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton, modifier)
    else:
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton, modifier, position)


def open_derivation(window):
    assert window.derive_action.isEnabled() and window.derive_action in window.file_menu.actions()
    window.derive_action.trigger()
    dialog = window.derivation_dialog
    wait_until(lambda: dialog.grid.visible_pages())
    return dialog


def page_click(dialog, page, modifiers=Qt.KeyboardModifier.NoModifier):
    grid = dialog.grid
    item = grid.pages.index(page)
    grid.scrollTo(item)
    wait_until(lambda: grid.viewport().rect().contains(grid.visualRect(item).center()))
    click(grid.viewport(), modifiers, grid.visualRect(item).center())


def choose_destination(dialog, path, *, directory=False, phase="review"):
    click(dialog.primary)
    picker = dialog.choice
    assert picker is not None
    if directory:
        picker.setDirectory(str(path))
    else:
        picker.selectFile(str(path))
    picker.accept()
    wait_until(lambda: dialog.phase == phase and dialog.choice is None)


def test_graphical_and_numeric_selections(window, tmp_path):
    assert not window.derive_action.isEnabled()
    opened(window, make(tmp_path / "Atlante.pdf", 42))
    dialog = open_derivation(window)
    wait_until(lambda: dialog.grid.preview.adopted >= 2)
    assert dialog.grid.pages.labels[0] == "A-101"
    assert not dialog.primary.isEnabled()
    assert dialog.instruction.text() == "Indica dopo quali pagine vuoi dividere il documento."
    page_click(dialog, 1)
    assert dialog.field.text() == "2"
    page_click(dialog, 1)
    assert not dialog.primary.isEnabled()
    for value in ("15, 15", "0", "42", "1–3", "15,"):
        dialog.field.setText(value)
        assert not dialog.primary.isEnabled(), value
    dialog.field.setText("15, 30")
    assert dialog.grid.pages.breaks == (14, 29)
    assert [dialog.intervals.item(i).text() for i in range(3)] == [
        "PDF 1: pagine 1–15", "PDF 2: pagine 16–30", "PDF 3: pagine 31–42"]

    click(dialog.extract)
    assert dialog.instruction.text() == "Seleziona le pagine da includere nel nuovo PDF."
    page_click(dialog, 0)
    page_click(dialog, 2, Qt.KeyboardModifier.ControlModifier)
    assert dialog.field.text() == "1, 3"
    page_click(dialog, 4, Qt.KeyboardModifier.ShiftModifier)
    assert {2, 3, 4} <= set(dialog.selection.indices)
    dialog.field.setText("12–16, 8, 1-5")
    assert sorted(index.row() for index in dialog.grid.selectedIndexes()) == list(dialog.selection.indices)
    assert dialog.summary.text() == "11 pagine selezionate"
    click(dialog.all_pages)
    assert len(dialog.selection.indices) == 42 and dialog.field.text() == "1–42"
    dialog.field.setText("10–3")
    assert not dialog.primary.isEnabled()
    click(dialog.no_pages)
    assert dialog.field.text() == "" and not dialog.grid.selectedIndexes()
    click(dialog.split)
    assert dialog.field.text() == "15, 30"


def test_progressive_grid_resize_scroll_and_cleanup(window, tmp_path, pdf_fixture_copy):
    session = opened(window, pdf_fixture_copy(tmp_path / "Lungo.pdf", pages=340))
    dialog = open_derivation(window)
    wait_until(lambda: dialog.grid.preview.adopted >= 3)
    first_row = sum(dialog.grid.visualRect(dialog.grid.pages.index(i)).y() ==
                    dialog.grid.visualRect(dialog.grid.pages.index(0)).y() for i in range(10))
    dialog.resize(530, 560)
    wait_until(lambda: dialog.grid.visualRect(dialog.grid.pages.index(first_row - 1)).y()
               > dialog.grid.visualRect(dialog.grid.pages.index(0)).y())
    distant = dialog.grid.pages.index(319)
    wait_until(lambda: dialog.grid.visualRect(distant).isValid())
    dialog.grid.scrollTo(distant, dialog.grid.ScrollHint.PositionAtCenter)
    wait_until(lambda: 319 in dialog.grid.visible_pages())
    wait_until(lambda: dialog.grid.preview.cache.get(dialog.grid.preview.key(319), record=False) is not None)
    worker = session.worker
    assert worker.submitted_counts[Operation.THUMBNAIL] < 50
    assert window.manager.budget.bytes <= window.manager.budget.max_bytes
    assert dialog.grid.preview.cache.bytes <= dialog.grid.preview.cache.max_bytes
    for page in (32, 100, 160, 220, 270):
        dialog.grid.scrollTo(dialog.grid.pages.index(page), dialog.grid.ScrollHint.PositionAtCenter)
        wait_until(lambda: page in dialog.grid.visible_pages() and
                   all(dialog.grid.preview.cache.get(dialog.grid.preview.key(visible), record=False)
                       for visible in dialog.grid.visible_pages()))
    visible = dialog.grid.visible_pages()
    scope = dialog.grid.preview.scope
    retained = [key for key in dialog.grid.preview.cache.keys if key.document_id == scope]
    assert len([key for key in retained if key.page_index not in visible]) <= 24
    assert all(key.page_index != 0 for key in retained)
    dialog.close()
    wait_until(lambda: window.derivation_dialog is None)
    assert all(key.document_id != scope for key in window.manager.resident_budget.keys)
    assert not {"pymupdf", "fitz"} & sys.modules.keys()


def test_split_and_extract_through_dialog_preserve_unsaved_ink(window, tmp_path):
    source = make(tmp_path / "Atlante.pdf", 8)
    original = source.read_bytes()
    session = opened(window, source)
    dialog = open_derivation(window)
    wait_until(lambda: dialog.grid.preview.cache.get(dialog.grid.preview.key(0), record=False) is not None)
    prior = dialog.grid.preview.cache.get(dialog.grid.preview.key(0), record=False).image
    edit = ink(session)
    submit(window.manager, edit)
    wait_until(lambda: dialog.grid.preview.revision == session.document_revision and
               dialog.grid.preview.cache.get(dialog.grid.preview.key(0), record=False) is not None)
    assert prior != dialog.grid.preview.cache.get(dialog.grid.preview.key(0), record=False).image
    state = checkpoint(session)
    output_dir = tmp_path / "parts"
    output_dir.mkdir()
    dialog.field.setText("3, 6")
    choose_destination(dialog, output_dir, directory=True)
    names = ["Atlante_p001-003.pdf", "Atlante_p004-006.pdf", "Atlante_p007-008.pdf"]
    assert [Path(dialog.targets.item(i).text()).name for i in range(3)] == names
    click(dialog.primary)
    wait_until(lambda: dialog.phase == "done")
    assert dialog.result_folder == output_dir and dialog.primary.text() == "Apri cartella"
    assert {path.name for path in output_dir.iterdir()} == set(names)
    assert any(row["NM"] == edit.annotation_id.value for row in read(output_dir / names[0])["pages"][0]["annotations"])
    dialog.close()
    dialog = open_derivation(window)
    click(dialog.extract)
    dialog.field.setText("1, 3, 7")
    output = tmp_path / "Atlante_estratto.pdf"
    choose_destination(dialog, output)
    click(dialog.primary)
    wait_until(lambda: dialog.phase == "done")
    pages = read(output)["pages"]
    assert len(pages) == 3
    assert any(row["NM"] == edit.annotation_id.value for row in pages[0]["annotations"])
    assert checkpoint(session) == state and source.read_bytes() == original
    assert window.manager.workers_started == 1


def test_confirmation_cancel_write_conflicts_and_release(window, tmp_path, pdf_fixture_copy):
    source = pdf_fixture_copy(tmp_path / "Originale.pdf")
    target = pdf_fixture_copy(tmp_path / "Esistente.pdf")
    other = opened(window, pdf_fixture_copy(tmp_path / "Altra.pdf"))
    session = opened(window, source)
    dialog = open_derivation(window)
    click(dialog.extract)
    dialog.field.setText("1")
    choose_destination(dialog, source, phase="configure")
    assert "coincide" in dialog.message.text()
    choose_destination(dialog, Path(other.canonical_path), phase="configure")
    assert "aperta" in dialog.message.text()
    choose_destination(dialog, target)
    before = target.read_bytes()
    assert dialog.primary.text() == "Sostituisci e crea PDF" and dialog.secondary.isDefault()
    workers = window.manager.workers_started
    assert window.manager.open_path(str(target)) is not None
    wait_until(lambda: window.manager.pending_open_count == 0)
    assert window.manager.workers_started == workers
    assert window.manager.saves.request(other.document_id, str(target))  # asynchronous collision
    wait_until(lambda: not other.saving)
    assert target.read_bytes() == before and Path(other.canonical_path).name == "Altra.pdf"
    click(dialog.secondary)
    assert dialog.phase == "configure" and target.read_bytes() == before
    choose_destination(dialog, target)
    target.write_bytes(b"Modifica concorrente")
    click(dialog.primary)
    wait_until(lambda: dialog.phase == "configure")
    assert "cambiata" in dialog.message.text() and target.read_bytes() == b"Modifica concorrente"
    assert dialog.notice_heading.isVisible() and dialog.notice.isVisible()
    assert dialog.field.text() == "1"
    new = tmp_path / "Annullato.pdf"
    choose_destination(dialog, new)
    dialog.primary.click()
    assert dialog.progress.isVisible() and dialog.progress.maximum() == 0
    dialog.secondary.click()
    wait_until(lambda: dialog.phase == "configure")
    assert "annullata" in dialog.message.text() and not new.exists()
    assert dialog.message.isVisible() and not dialog.notice_heading.isVisible()
    assert not session.deriving and window.manager.derivations.pending is None
    choose_destination(dialog, target)
    click(dialog.primary)
    wait_until(lambda: dialog.phase == "done")
    assert len(read(target)["pages"]) == 1


def test_historical_selection_and_unsupported_structure(window, tmp_path):
    session = opened(window, make(tmp_path / "Accessibile.pdf", 4, "tagged"))
    dialog = open_derivation(window)
    click(dialog.extract)
    dialog.field.setText("1")
    click(dialog.primary)
    picker = dialog.choice
    output = tmp_path / "estratto.pdf"
    picker.selectFile(str(output))
    submit(window.manager, ink(session))
    picker.accept()
    wait_until(lambda: dialog.choice is None and dialog.phase == "configure")
    assert "cambiato" in dialog.message.text() and not output.exists()
    assert dialog.notice_heading.isVisible()
    choose_destination(dialog, output)
    click(dialog.primary)
    wait_until(lambda: dialog.phase == "configure")
    assert "struttura di accessibilità" in dialog.message.text() and not output.exists()
    assert dialog.message.isVisible() and dialog.notice_heading.isVisible()
    assert dialog.notice.geometry().bottom() < dialog.stack.geometry().top()
    assert dialog.mode == "extract" and dialog.field.text() == "1"
    assert dialog.selection.indices == (0,) and dialog.primary.isEnabled()
    screenshot = os.environ.get("FUPDF_M32_ERROR_SCREENSHOTS")
    if screenshot:
        wait_until(lambda: all(dialog.grid.preview.cache.get(dialog.grid.preview.key(i), record=False)
                              for i in dialog.grid.visible_pages()))
        assert dialog.grab().save(str(Path(screenshot) / f"errore-{dialog.devicePixelRatioF() * 100:.0f}.png"))
    dialog.field.setText("1–4")
    click(dialog.primary)
    assert Path(dialog.choice.selectedFiles()[0]) == output
    dialog.choice.accept()
    wait_until(lambda: dialog.phase == "review")
    click(dialog.primary)
    wait_until(lambda: dialog.phase == "done")
    assert len(read(output)["pages"]) == 4


def test_thumbnail_wheel_uses_logical_pixels_and_native_touchpad_deltas(window, tmp_path, pdf_fixture_copy):
    opened(window, pdf_fixture_copy(tmp_path / "Rotella.pdf", pages=48))
    dialog = open_derivation(window)
    grid = dialog.grid
    bar = grid.verticalScrollBar()
    wait_until(lambda: bar.maximum() > 550)
    start = bar.value()
    viewport = grid.viewport()
    position = viewport.rect().center()

    def wheel(*, angle=0, pixels=QPoint(), inverted=False):
        message = QWheelEvent(QPointF(position), QPointF(viewport.mapToGlobal(position)), pixels,
                              QPoint(0, angle), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                              Qt.ScrollPhase.NoScrollPhase, inverted)
        QApplication.sendEvent(viewport, message)

    initial_pages = set(grid.visible_pages())
    wheel(angle=-120)
    assert bar.value() - start == 60
    assert initial_pages & set(grid.visible_pages())
    wheel(angle=-240)
    assert bar.value() - start == 180
    wheel(angle=-120, pixels=QPoint(0, -17))
    assert bar.value() - start == 197
    wheel(pixels=QPoint(0, 5), inverted=True)
    wheel(angle=-1)
    assert bar.value() - start == 192
    wheel(angle=-1)
    assert bar.value() - start == 193
    wheel(angle=-120, pixels=QPoint(-10, 0))
    assert bar.value() - start == 193
    for _ in range(5):
        wheel(angle=-120)
    assert bar.value() - start == 493
    new_pages = set(grid.visible_pages()) - initial_pages
    assert new_pages
    wait_until(lambda: any(grid.preview.cache.get(grid.preview.key(page), record=False) is not None
                           for page in new_pages))


def failed_derivation_worker(conn, document_id, source):
    from pdf_annotator.worker import derived_documents

    def fail(_snapshot, candidate, *_args, **_kwargs):
        if candidate.parent.name == "scrittura":
            raise PermissionError("injected write failure")
        raise ValueError("injected validation failure")

    derived_documents.write_validated_derivative = fail
    document_service.run_document_worker(conn, document_id, source)


def test_write_and_validation_failures_stay_visible(window, tmp_path, pdf_fixture_copy, monkeypatch):
    monkeypatch.setattr(document_service, "document_worker_main", failed_derivation_worker)
    opened(window, pdf_fixture_copy(tmp_path / "Sorgente.pdf"))
    dialog = open_derivation(window)
    dialog.field.setText("1, 3")
    for name, expected in (("scrittura", "permessi"), ("validazione", "validare")):
        directory = tmp_path / name
        directory.mkdir()
        choose_destination(dialog, directory, directory=True)
        click(dialog.primary)
        wait_until(lambda: dialog.phase == "configure")
        assert dialog.message.isVisible() and dialog.notice_heading.isVisible()
        assert expected in dialog.message.text()
        assert dialog.field.text() == "1, 3" and dialog.grid.pages.breaks == (0, 2)
        assert dialog.primary.isEnabled() and dialog.secondary.text() == "Chiudi"
        assert not list(directory.iterdir()) and dialog.result_folder is None


def test_split_filenames_follow_physical_number_width():
    selected = PageSelection.parse("split", 1032, "15, 30")
    assert selected.paths(Path("Documento.pdf"), Path("risultati")) == (
        str(Path("risultati/Documento_p0001-0015.pdf")),
        str(Path("risultati/Documento_p0016-0030.pdf")),
        str(Path("risultati/Documento_p0031-1032.pdf")))


def test_screenshots_and_dpi(window, tmp_path):
    opened(window, make(tmp_path / "Atlante di geografia.pdf", 42))
    dialog = open_derivation(window)
    wait_until(lambda: all(dialog.grid.preview.cache.get(dialog.grid.preview.key(i), record=False)
                          for i in dialog.grid.visible_pages()))
    ratio = float(os.environ.get("QT_SCALE_FACTOR", "1"))
    assert dialog.devicePixelRatioF() == pytest.approx(ratio)
    target = os.environ.get("FUPDF_M32_SCREENSHOTS")
    dialog.field.setText("15, 30")
    if target:
        split_page = dialog.grid.pages.index(12)
        wait_until(lambda: dialog.grid.visualRect(split_page).isValid())
        dialog.grid.scrollTo(split_page, dialog.grid.ScrollHint.PositionAtTop)
        wait_until(lambda: 14 in dialog.grid.visible_pages() and all(
            dialog.grid.preview.cache.get(dialog.grid.preview.key(i), record=False)
            for i in dialog.grid.visible_pages()))
        assert dialog.grab().save(str(Path(target) / f"dividi-{ratio * 100:.0f}.png"))
    split_height = dialog.grid.height()
    click(dialog.extract)
    wait_until(lambda: dialog.grid.height() > split_height)
    dialog.field.setText("1–5, 8, 12–16")
    assert dialog.summary.text() == "11 pagine selezionate"
    if target:
        dialog.grid.scrollToTop()
        wait_until(lambda: 0 in dialog.grid.visible_pages() and all(
            dialog.grid.preview.cache.get(dialog.grid.preview.key(i), record=False)
            for i in dialog.grid.visible_pages()))
        assert dialog.grab().save(str(Path(target) / f"estrai-{ratio * 100:.0f}.png"))
