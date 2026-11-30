"""Resolve the UI font independently of the PDF editor's font families."""

from PySide6.QtGui import QFont, QFontDatabase, QFontInfo


def interface_font() -> QFont:
    system = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
    available = QFontDatabase.families()
    for family in ("Segoe UI Variable", "Segoe UI"):
        if family in available:
            font = QFont(family)
            font.setPixelSize(max(13, QFontInfo(system).pixelSize()))
            font.setWeight(QFont.Weight.Normal)
            if QFontInfo(font).family() == family:
                return font
    return system


def status_font(base: QFont) -> QFont:
    font = QFont(base)
    if base.pixelSize() > 0:
        font.setPixelSize(max(12, base.pixelSize() - 1))
    return font
