"""Italian labels for fuPDF confirmations with standard Qt button roles."""

from PySide6.QtWidgets import QMessageBox, QWidget


_LABELS = {
    QMessageBox.StandardButton.Save: "Salva",
    QMessageBox.StandardButton.Discard: "Non salvare",
    QMessageBox.StandardButton.Cancel: "Annulla",
    QMessageBox.StandardButton.Yes: "Sì",
    QMessageBox.StandardButton.Close: "Chiudi",
}


def warning_dialog(title: str, text: str, buttons: QMessageBox.StandardButton,
                   parent: QWidget) -> QMessageBox:
    dialog = QMessageBox(QMessageBox.Icon.Warning, title, text, buttons, parent)
    for standard, label in _LABELS.items():
        button = dialog.button(standard)
        if button is not None:
            button.setText(label)
    return dialog
