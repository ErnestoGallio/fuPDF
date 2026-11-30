"""Shared source/frozen display identity and package-relative icon."""

from importlib.metadata import version
from pathlib import Path
import sys
import tomllib

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication


APPLICATION_NAME = "fuPDF"
ICON_PATH = Path(__file__).resolve().parents[1] / "assets/branding/fupdf.png"
WORDMARK_PATH = ICON_PATH.with_name("wordmark.png")


def application_version() -> str:
    module = Path(__file__).resolve()
    root = module.parents[1] if getattr(sys, "frozen", False) else module.parents[3]
    project = root / "pyproject.toml"
    if project.is_file():
        return tomllib.loads(project.read_text(encoding="utf-8"))["project"]["version"]
    return version("personal-pdf-annotator")


def apply_branding(app: QApplication) -> None:
    app.setApplicationName(APPLICATION_NAME)
    icon = QIcon(str(ICON_PATH))
    if icon.isNull():
        raise RuntimeError("L'icona dell'applicazione non è disponibile.")
    app.setWindowIcon(icon)
