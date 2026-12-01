"""Configure, confirm and monitor the two PDF derivation modes."""

from pathlib import Path

from PySide6.QtCore import QItemSelection, QItemSelectionModel, QSignalBlocker, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QProgressBar, QPushButton,
    QRadioButton, QStackedWidget, QVBoxLayout, QWidget,
)

from ..util.paths import SaveTarget
from ..worker.protocol import ErrorInfo
from .derivation_coordinator import DerivationResult, DerivationSource
from .derivation_selection import PageSelection
from .document_manager import DocumentManager
from .document_session import Lifecycle
from .page_thumbnails import PageGrid
from .ui_chrome import COLORS


class DerivationDialog(QDialog):
    def __init__(self, manager: DocumentManager, document_id: str, parent=None) -> None:
        super().__init__(parent)
        self.manager, self.document_id = manager, document_id
        self.session = manager.sessions[document_id]
        self.choice: QFileDialog | None = None
        self.phase = "configure"
        self.result_folder: Path | None = None
        self.fields = {"split": "", "extract": ""}
        self.destinations: dict[str, Path] = {}
        self.selection = PageSelection("split", self.session.page_count)
        self.selection_error = ""
        self.setWindowTitle("Dividi ed estrai pagine")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setObjectName("derivationDialog")
        if parent is not None:
            self.setFont(parent.font())
        self.setStyleSheet(f"""
            QDialog#derivationDialog {{ background: {COLORS.chrome}; }}
            QListView#derivationPages {{ background: {COLORS.app}; border: 1px solid {COLORS.border};
                                        border-radius: 6px; }}
            QListView#derivationPages QScrollBar:vertical {{ background: {COLORS.chrome}; width: 10px; }}
            QListView#derivationPages QScrollBar::handle:vertical {{
                background: {COLORS.disabled}; border-radius: 4px; min-height: 26px;
            }}
            QListView#derivationPages QScrollBar::add-line:vertical,
            QListView#derivationPages QScrollBar::sub-line:vertical {{ height: 0px; }}
            QDialog#derivationDialog QRadioButton::indicator {{
                width: 12px; height: 12px; border: 1px solid {COLORS.secondary}; border-radius: 7px;
            }}
            QDialog#derivationDialog QRadioButton::indicator:checked {{
                border-color: {COLORS.accent};
                background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
                    stop:0.55 {COLORS.accent}, stop:0.62 {COLORS.chrome});
            }}
            QPushButton#derivationContinue:enabled {{ background: {COLORS.active}; }}
            QPushButton#derivationContinue:hover:enabled {{ background: {COLORS.pressed}; }}
            QFrame#derivationNotice {{
                background: {COLORS.surface}; border: 1px solid {COLORS.border}; border-radius: 6px;
            }}
            QLabel#derivationErrorHeading {{ color: #FFC9BD; font-weight: bold; }}
        """)
        self.resize(860, 690)
        self.setMinimumSize(510, 505)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)
        self.document = QLabel(textFormat=Qt.TextFormat.PlainText)
        layout.addWidget(self.document)
        self.notice = QFrame()
        self.notice.setObjectName("derivationNotice")
        notice_layout = QVBoxLayout(self.notice)
        notice_layout.setContentsMargins(10, 7, 10, 7)
        notice_layout.setSpacing(3)
        self.notice_heading = QLabel("Operazione non riuscita")
        self.notice_heading.setObjectName("derivationErrorHeading")
        notice_layout.addWidget(self.notice_heading)
        self.message = QLabel(wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        notice_layout.addWidget(self.message)
        self.details = QPlainTextEdit(readOnly=True)
        self.details.setAccessibleName("Percorsi di recupero")
        self.details.setMaximumHeight(78)
        self.details.hide()
        notice_layout.addWidget(self.details)
        self.notice.hide()
        layout.addWidget(self.notice)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        self._build_configuration()
        self._build_destinations()
        self.progress = QProgressBar(textVisible=False)
        self.progress.setAccessibleName("Avanzamento operazione PDF")
        self.progress.setRange(0, 0)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.buttons = QDialogButtonBox()
        self.primary = self.buttons.addButton("Continua…", QDialogButtonBox.ButtonRole.AcceptRole)
        self.secondary = self.buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        self.secondary.setText("Chiudi")
        self.primary.setObjectName("derivationContinue")
        self.primary.clicked.connect(self._next)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        manager.derivations.confirmation_needed.connect(self._confirm_paths)
        manager.derivations.finished.connect(self._operation_finished)
        manager.session_changed.connect(self._session_changed)
        self.finished.connect(self._clear)
        self.preview_timer = QTimer(self, interval=25)
        self.preview_timer.timeout.connect(self._poll)
        self.preview_timer.start()
        if self.session.page_count == 1:
            self.extract.setChecked(True)
        self._switch_mode()
        self._session_changed(document_id)

    def _build_configuration(self) -> None:
        self.config = QWidget()
        layout = QVBoxLayout(self.config)
        layout.setContentsMargins(0, 0, 0, 0)
        modes = QHBoxLayout()
        self.split = QRadioButton("Dividi PDF")
        self.extract = QRadioButton("Estrai pagine")
        self.split.setChecked(True)
        modes.addWidget(self.split)
        modes.addWidget(self.extract)
        modes.addStretch(1)
        layout.addLayout(modes)
        self.instruction = QLabel()
        layout.addWidget(self.instruction)
        self.grid = PageGrid(self.session, self.manager.resident_budget)
        self.grid.setMinimumHeight(180)
        layout.addWidget(self.grid, 1)
        self.grid.clicked.connect(self._page_clicked)
        self.grid.selectionModel().selectionChanged.connect(self._grid_selected)
        split_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Space), self.grid)
        split_shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        split_shortcut.activated.connect(self._toggle_current_break)
        controls = QHBoxLayout()
        self.field_label = QLabel()
        self.field = QLineEdit()
        self.field.setObjectName("derivationPageInput")
        self.field_label.setBuddy(self.field)
        self.field.textChanged.connect(self._parse_field)
        self.all_pages = QPushButton("Seleziona tutte")
        self.no_pages = QPushButton("Azzera")
        self.all_pages.clicked.connect(lambda: self._set_extraction(tuple(range(self.session.page_count))))
        self.no_pages.clicked.connect(lambda: self._set_extraction(()))
        for widget in (self.field_label, self.field, self.all_pages, self.no_pages):
            controls.addWidget(widget)
        layout.addLayout(controls)
        self.summary = QLabel()
        layout.addWidget(self.summary)
        self.intervals = QListWidget()
        self.intervals.setObjectName("derivationIntervals")
        self.intervals.setAccessibleName("Intervalli dei PDF risultanti")
        self.intervals.setMaximumHeight(82)
        self.intervals.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        layout.addWidget(self.intervals)
        policy_notice = QLabel(
            "Le pagine e le annotazioni vengono conservate. Alcune informazioni accessorie "
            "del documento, come metadati, segnalibri e firme digitali, potrebbero non essere mantenute.",
            wordWrap=True,
        )
        policy_notice.setObjectName("derivationPolicyNotice")
        layout.addWidget(policy_notice)
        self.extract.toggled.connect(self._switch_mode)
        self.stack.addWidget(self.config)

    def _build_destinations(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        self.dest_status = QLabel(wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        layout.addWidget(self.dest_status)
        self.targets = QListWidget()
        self.targets.setObjectName("derivationTargets")
        self.targets.setAccessibleName("Nomi dei file di destinazione")
        self.targets.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        layout.addWidget(self.targets, 1)
        self.stack.addWidget(page)

    @property
    def mode(self) -> str:
        return "split" if self.split.isChecked() else "extract"

    def _switch_mode(self) -> None:
        split = self.mode == "split"
        self.instruction.setText("Indica dopo quali pagine vuoi dividere il documento." if split else
                                 "Seleziona le pagine da includere nel nuovo PDF.")
        self.field_label.setText("Dividi dopo" if split else "Pagine")
        self.field.setPlaceholderText("15, 30" if split else "1–5, 8, 12–16")
        self.all_pages.setVisible(not split)
        self.no_pages.setVisible(not split)
        self.intervals.setVisible(split)
        self.grid.pages.split = split
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection if split else
                                   QAbstractItemView.SelectionMode.ExtendedSelection)
        with QSignalBlocker(self.field):
            self.field.setText(self.fields[self.mode])
        self._parse_field(self.field.text())

    def _parse_field(self, text: str) -> None:
        self.fields[self.mode] = text
        try:
            selection = PageSelection.parse(self.mode, self.session.page_count, text)
        except ValueError as exc:
            if self.selection.mode != self.mode:
                self.selection = PageSelection(self.mode, self.session.page_count)
                self._apply_selection()
            self.selection_error = str(exc)
        else:
            self.selection = selection
            self.selection_error = ""
            self._apply_selection()
        self._update_selection()

    def _apply_selection(self) -> None:
        if self.mode == "split":
            self.grid.pages.breaks = self.selection.indices
        else:
            self.grid.range_anchor = None
            selected = QItemSelection()
            for first, last in self.selection.ranges:
                selected.select(self.grid.pages.index(first), self.grid.pages.index(last))
            model = self.grid.selectionModel()
            with QSignalBlocker(model):
                model.select(selected, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.grid.viewport().update()

    def _page_clicked(self, index) -> None:
        if self.mode != "split" or index.row() >= self.session.page_count - 1:
            return
        points = set(self.selection.indices)
        points.symmetric_difference_update((index.row(),))
        self._from_grid(tuple(sorted(points)))

    def _grid_selected(self) -> None:
        if self.mode == "extract":
            self._from_grid(tuple(sorted(index.row() for index in self.grid.selectedIndexes())))

    def _set_extraction(self, indices: tuple[int, ...]) -> None:
        self._from_grid(indices)
        self._apply_selection()

    def _toggle_current_break(self) -> None:
        index = self.grid.currentIndex()
        if self.phase == "configure" and self.mode == "split" and index.isValid():
            self._page_clicked(index)

    def _from_grid(self, indices: tuple[int, ...]) -> None:
        selection = PageSelection(self.mode, self.session.page_count, indices)
        with QSignalBlocker(self.field):
            self.field.setText(selection.text)
        self.fields[self.mode] = self.field.text()
        self.selection, self.selection_error = selection, ""
        if self.mode == "split":
            self.grid.pages.breaks = indices
            self.grid.viewport().update()
        self._update_selection()

    def _update_selection(self) -> None:
        self.intervals.clear()
        if self.selection_error:
            self.summary.setText(self.selection_error)
        elif self.mode == "split":
            count = len(self.selection.indices) + 1
            self.summary.setText(f"{count} PDF risultanti" if count > 1 else
                                 ("La divisione richiede almeno due pagine." if self.session.page_count == 1 else
                                  "Seleziona almeno un punto di divisione."))
            if count > 1:
                self.intervals.addItems([f"PDF {i}: " + (f"pagina {first + 1}" if first == last else
                                                        f"pagine {first + 1}–{last + 1}")
                                         for i, (first, last) in enumerate(self.selection.ranges, 1)])
        else:
            count = len(self.selection.indices)
            self.summary.setText("1 pagina selezionata" if count == 1 else f"{count} pagine selezionate")
        self._update_buttons()

    def _update_buttons(self) -> None:
        ready = (self.phase == "configure" and self.choice is None and not self.selection_error
                 and bool(self.selection.indices) and self.manager.derivations.available(self.document_id))
        self.primary.setEnabled(ready or self.phase in ("review", "done"))

    def _poll(self) -> None:
        if self.phase == "configure":
            self.grid.preview.poll()
            self._update_buttons()

    def _session_changed(self, document_id: str) -> None:
        if document_id != self.document_id:
            return
        if self.session.lifecycle in (Lifecycle.CLOSING, Lifecycle.CLOSED):
            self.reject()
            return
        name = Path(self.session.canonical_path).name
        self.document.setText(f"{name} · {self.session.page_count} pagine")
        if self.phase == "configure" and self.session.lifecycle == Lifecycle.FAILED and self.session.error:
            self._message(self.session.error.message, failed=True)
        self._update_buttons()

    def _choose_destination(self) -> None:
        source = DerivationSource.current(self.session)
        selection = self.selection
        original = Path(source.identity.canonical_path)
        previous = self.destinations.get(selection.mode)
        if selection.mode == "split":
            dialog = QFileDialog(self, "Cartella per i PDF", str(previous or original.parent))
            dialog.setFileMode(QFileDialog.FileMode.Directory)
            dialog.setOption(QFileDialog.Option.ShowDirsOnly)
        else:
            path = previous or original.with_name(f"{original.stem}_estratto.pdf")
            dialog = QFileDialog(self, "Salva PDF estratto", str(path.parent), "PDF (*.pdf)")
            dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
            dialog.setFileMode(QFileDialog.FileMode.AnyFile)
            dialog.setDefaultSuffix("pdf")
            dialog.selectFile(path.name)
            # Identity-bound overwrite confirmation occurs on the next screen.
            dialog.setOption(QFileDialog.Option.DontConfirmOverwrite)
        self.choice = dialog
        self._update_buttons()
        dialog.fileSelected.connect(lambda path: self._destination_selected(source, selection, path))
        dialog.finished.connect(self._picker_closed)
        dialog.finished.connect(dialog.deleteLater)
        dialog.open()

    def _picker_closed(self) -> None:
        self.choice = None
        self._update_buttons()

    def _destination_selected(self, source: DerivationSource, selection: PageSelection, path: str) -> None:
        self.destinations[selection.mode] = Path(path)
        self._busy("resolving", "Controllo delle destinazioni…")
        error = self.manager.derivations.start(
            self.document_id, source, selection, selection.paths(Path(source.identity.canonical_path), Path(path)))
        if error is not None:
            self._operation_finished(self.document_id, DerivationResult(error=error))

    def _confirm_paths(self, key: str, targets: tuple[SaveTarget, ...]) -> None:
        if key != self.document_id:
            return
        self.phase = "review"
        self.stack.setCurrentIndex(1)
        self.targets.clear()
        replace = False
        for target in targets:
            item = QListWidgetItem(target.canonical_path)
            item.setToolTip(target.canonical_path)
            if target.existing is not None:
                item.setText(f"{target.canonical_path}  (già esistente)")
                replace = True
            self.targets.addItem(item)
        self.dest_status.setText("I file indicati come già esistenti verranno sostituiti." if replace else
                                 "Controlla i nomi dei PDF prima di crearli.")
        self.primary.setText("Sostituisci e crea PDF" if replace else "Crea PDF")
        self.secondary.setText("Indietro")
        self.secondary.setDefault(replace)
        self.primary.setDefault(not replace)
        self.progress.hide()
        self._message("")
        self._update_buttons()

    def _busy(self, phase: str, message: str) -> None:
        self.grid.preview.cancel()
        self.phase = phase
        self.config.setEnabled(False)
        self.secondary.setText("Annulla")
        self.secondary.setEnabled(True)
        self.progress.show()
        self.details.hide()
        self._message(message)
        self._update_buttons()

    def _operation_finished(self, key: str, result: DerivationResult) -> None:
        if key != self.document_id:
            return
        self.progress.hide()
        self.secondary.setEnabled(True)
        details = "\n".join(result.recovery_paths)
        self.details.setPlainText(details)
        self.details.setVisible(bool(details))
        if result.error is not None or not result.paths:
            self.phase = "configure"
            self.stack.setCurrentIndex(0)
            self.config.setEnabled(True)
            self.primary.setText("Continua…")
            self.primary.setDefault(True)
            self.secondary.setText("Chiudi")
            message = result.error.message if result.error else "Nessun PDF risulta creato."
            cancelled = result.error is not None and result.error.code == "DERIVE_CANCELLED"
            self._message(message + ("\nPercorsi di recupero" if details else ""), failed=not cancelled)
        else:
            self.phase = "done"
            self.grid.preview.clear()
            self.stack.setCurrentIndex(1)
            self.targets.clear()
            self.targets.addItems(result.paths)
            folders = {Path(path).parent for path in result.paths}
            self.result_folder = next(iter(folders)) if len(folders) == 1 else None
            count = len(result.paths)
            self.dest_status.setText("È stato creato 1 PDF." if count == 1 else f"Sono stati creati {count} PDF.")
            self.primary.setText("Apri cartella")
            self.primary.setVisible(self.result_folder is not None)
            self.secondary.setText("Chiudi")
            self.secondary.setDefault(True)
            self._message("File temporanei da rimuovere" if details else "")
        self._update_buttons()

    def _message(self, text: str, *, failed: bool = False) -> None:
        self.message.setText(text)
        self.notice_heading.setVisible(failed)
        self.notice.setVisible(bool(text))

    def _next(self) -> None:
        if self.phase == "configure" and self.primary.isEnabled():
            self._choose_destination()
        elif self.phase == "review":
            self._busy("creating", "Creazione e verifica dei PDF…")
            self.manager.derivations.confirm(self.document_id)
        elif self.phase == "done" and self.result_folder is not None:
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.result_folder))):
                self._message("Impossibile aprire la cartella.")

    def reject(self) -> None:
        if self.phase == "creating":
            self._message("Richiesta di annullamento in corso…")
            self.secondary.setEnabled(False)
            self.manager.derivations.cancel(self.document_id)
        elif self.phase in ("resolving", "review"):
            self.manager.derivations.cancel(self.document_id)
        else:
            super().reject()

    def _clear(self) -> None:
        self.preview_timer.stop()
        self.grid.preview.clear()
        if self.choice is not None:
            self.choice.reject()
