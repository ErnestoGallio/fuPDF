"""Small, reusable M17A.2 presentation primitives for the Qt chrome."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (QAction, QColor, QIcon, QPainter, QPainterPath, QPen,
                           QPixmap)
from PySide6.QtWidgets import (QAbstractButton, QGridLayout, QMenu, QStyle, QStyleOptionToolButton,
                               QStylePainter, QTabBar, QToolButton, QWidget, QWidgetAction)

from ..domain.styles import RgbColor


@dataclass(frozen=True, slots=True)
class UiColors:
    app: str = "#202124"
    chrome: str = "#25272A"
    surface: str = "#303236"
    hover: str = "#3A3D42"
    pressed: str = "#41454B"
    primary: str = "#F1F3F4"
    secondary: str = "#AEB3B8"
    disabled: str = "#6F757B"
    border: str = "#464A50"
    accent: str = "#8AB4F8"
    active: str = "#33445F"


COLORS = UiColors()


@dataclass(frozen=True, slots=True)
class ChromeColors:
    background: str = "#1F232A"
    raised: str = "#2A303A"
    border: str = "#3A414D"
    divider: str = "#343B46"
    primary: str = "#F3F5F7"
    secondary: str = "#C4CAD3"
    disabled: str = "#8D95A3"
    accent: str = "#4C8DFF"
    accent_hover: str = "#69A0FF"
    accent_pressed: str = "#3C79E6"
    caption_hover: str = "#313845"
    close_hover: str = "#C94B4B"
    close_pressed: str = "#A63737"


CHROME = ChromeColors()


class DocumentTabBar(QTabBar):
    """Paint a padded X on Qt's original close buttons, preserving their signals."""

    def tabInserted(self, index: int) -> None:
        super().tabInserted(index)
        for side in (QTabBar.ButtonPosition.LeftSide, QTabBar.ButtonPosition.RightSide):
            button = self.tabButton(index, side)
            if isinstance(button, QAbstractButton):
                button.setFixedSize(22, 22)
                button.setAccessibleName("Chiudi scheda")
                button.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.Paint and isinstance(watched, QAbstractButton):
            painter = QPainter(watched)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if watched.underMouse() or watched.hasFocus() or watched.isDown():
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(CHROME.border if watched.isDown() else CHROME.caption_hover))
                painter.drawRoundedRect(watched.rect(), 6, 6)
            painter.setPen(QPen(QColor(CHROME.secondary if watched.isEnabled() else CHROME.disabled),
                                1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            center = QRectF(watched.rect()).center()
            painter.drawLine(center + QPointF(-3.5, -3.5), center + QPointF(3.5, 3.5))
            painter.drawLine(center + QPointF(-3.5, 3.5), center + QPointF(3.5, -3.5))
            painter.end()
            return True
        return super().eventFilter(watched, event)


class CenteredMenuButton(QToolButton):
    """Paint the same chevron over popup and split color controls."""

    def content_rects(self) -> tuple[QRect, QRect]:
        arrow_center = self.width() - 7
        if self.popupMode() == QToolButton.ToolButtonPopupMode.MenuButtonPopup:
            option = QStyleOptionToolButton()
            self.initStyleOption(option)
            arrow = self.style().subControlRect(QStyle.ComplexControl.CC_ToolButton, option,
                                                QStyle.SubControl.SC_ToolButtonMenu, self)
            arrow_center = arrow.center().x()
        chevron = QRect(arrow_center - 4, (self.height() - 10) // 2, 10, 10)
        content = QRect(2, 0, chevron.left() - 3, self.height())
        return content, chevron

    def paintEvent(self, event) -> None:
        painter = QStylePainter(self)
        option = QStyleOptionToolButton()
        self.initStyleOption(option)
        option.features &= ~(QStyleOptionToolButton.ToolButtonFeature.HasMenu
                             | QStyleOptionToolButton.ToolButtonFeature.Menu)
        option.icon, option.text = QIcon(), ""
        painter.drawComplexControl(QStyle.ComplexControl.CC_ToolButton, option)
        content, chevron = self.content_rects()
        if self.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly:
            extent = min(20, content.width())
            rect = QRect(content.x(), (self.height() - extent) // 2, extent, extent)
            self.icon().paint(painter, rect, Qt.AlignmentFlag.AlignCenter,
                              QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled)
        else:
            painter.setPen(QColor(COLORS.primary if self.isEnabled() else COLORS.disabled))
            painter.drawText(content, Qt.AlignmentFlag.AlignCenter, self.text())
        icon("color-chevron", size=10).paint(
            painter, chevron, mode=QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled)


def application_stylesheet() -> str:
    """One shared graphite theme; selectors keep feature widgets behavioral."""
    return f"""
    QWidget {{ color: {COLORS.primary}; }}
    QMainWindow {{ background: {CHROME.background}; color: {CHROME.primary}; }}
    QStatusBar {{ background: {CHROME.background}; color: {CHROME.secondary};
                  border-top: 1px solid transparent; padding: 1px 5px; }}
    QStatusBar::item {{ border: 0; }}
    QStatusBar QLabel, QStatusBar QToolButton {{ color: {CHROME.secondary}; }}
    QMenuBar#documentChromeMenu {{ background: transparent; color: {CHROME.primary};
                                   font-weight: 500; border: 0; padding: 2px 0; spacing: 2px; }}
    QWidget#chromeBrand {{ background: transparent; border-right: 1px solid {CHROME.divider}; }}
    QLabel#chromeBrandName {{ background: transparent; }}
    QMenuBar#documentChromeMenu::item {{ background: transparent; border-radius: 6px; padding: 4px 10px; }}
    QMenuBar#documentChromeMenu::item:selected {{ background: {CHROME.caption_hover}; }}
    QMenuBar#documentChromeMenu::item:pressed {{ background: {CHROME.raised}; }}
    QToolBar {{ background: {COLORS.chrome}; border: 0; spacing: 4px; padding: 4px 6px; }}
    QToolBar::separator {{ background: {COLORS.border}; width: 1px; margin: 6px; }}
    QTabWidget#documentTabs {{ background: {CHROME.background}; }}
    QTabWidget#documentTabs::pane {{ border: 0; border-top: 1px solid transparent;
                                     top: 1px; background: {CHROME.background}; }}
    QTabBar {{ background: transparent; }}
    QTabBar::tab {{ background: transparent; color: {CHROME.secondary}; border: 1px solid transparent;
                    border-radius: 7px; padding: 3px 7px 3px 10px; margin: 1px 2px; }}
    QTabBar::tab:selected {{ color: {CHROME.primary}; background: {CHROME.raised};
                            border-color: {CHROME.border}; border-bottom-color: {CHROME.accent}; }}
    QTabBar::tab:selected:hover, QTabBar::tab:selected:focus {{ border-bottom-color: {CHROME.accent_hover}; }}
    QTabBar::tab:hover:!selected {{ background: {CHROME.raised}; }}
    QTabBar::close-button {{ subcontrol-position: right; width: 22px; height: 22px; }}
    QToolButton, QPushButton {{ background: transparent; color: {COLORS.primary}; border: 0;
                                border-radius: 8px; padding: 4px 7px; }}
    QToolButton:hover, QPushButton:hover {{ background: {COLORS.hover}; }}
    QToolButton:pressed, QPushButton:pressed {{ background: {COLORS.pressed}; }}
    QToolButton:checked {{ background: {COLORS.active}; color: {COLORS.accent}; }}
    QToolButton:disabled, QPushButton:disabled {{ color: {COLORS.disabled}; }}
    QToolButton#windowCaptionButton, QToolButton#windowCloseButton {{ padding: 0;
        margin: 2px 0; border: 1px solid transparent; border-radius: 6px; }}
    QToolButton#windowCaptionButton:hover {{ background: {CHROME.caption_hover}; }}
    QToolButton#windowCaptionButton:pressed {{ background: {CHROME.border}; }}
    QToolButton#windowCloseButton:hover {{ background: {CHROME.close_hover}; }}
    QToolButton#windowCloseButton:pressed {{ background: {CHROME.close_pressed}; }}
    QToolButton#windowCaptionButton:focus, QToolButton#windowCloseButton:focus {{
        border-color: {CHROME.accent}; }}
    QToolButton#paletteToolButton {{ border: 1px solid transparent; border-radius: 12px; padding: 0; }}
    QToolButton#paletteToolButton:hover {{ background: rgba(255, 255, 255, 18); }}
    QToolButton#paletteToolButton:checked {{ border-color: #6686AD;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #43546B, stop:1 #303F54); }}
    QToolButton#paletteToolButton:checked:hover {{ border-color: {COLORS.accent}; }}
    QToolButton#paletteToolButton:pressed {{ background: {COLORS.pressed}; }}
    QToolButton#contextIconButton {{ min-width: 30px; min-height: 30px;
                                                                 max-width: 34px; max-height: 34px;
                                                                 border: 1px solid transparent;
                                                                 border-radius: 10px; padding: 0; }}
    QToolButton#formatToggle {{ min-width: 36px; min-height: 36px; max-width: 36px; max-height: 36px;
        border: 1px solid transparent; border-radius: 12px; padding: 0; font-size: 16px; }}
    QToolButton#formatToggle:checked {{ background: {COLORS.active}; color: {COLORS.primary};
                                       border-color: #6686AD; }}
    QToolButton#paletteToolButton:focus, QToolButton#contextIconButton:focus,
    QToolButton#formatToggle:focus {{ border-color: {COLORS.accent}; }}
    QToolButton#paletteToolButton:disabled, QToolButton#contextIconButton:disabled,
    QToolButton#formatToggle:disabled {{ background: transparent; border-color: transparent; }}
    QToolButton#colorControl {{ min-width: 30px; min-height: 30px; max-width: 34px;
                                 max-height: 34px; border-radius: 8px; padding: 2px; }}
    QFrame#floatingAnnotationPalette, QFrame#contextualCreationProperties,
    QFrame#pdfTextSelectionBar {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(64, 68, 74, 238), stop:1 rgba(40, 43, 48, 235)); border: 1px solid #555A62; }}
    QFrame#floatingAnnotationPalette {{ border-radius: 21px; }}
    QFrame#contextualCreationProperties, QFrame#pdfTextSelectionBar {{ border-radius: 21px; }}
    QFrame#paletteDragHandle {{ background: {COLORS.secondary}; border: 0; border-radius: 2px;
                                               min-width: 20px; max-width: 20px; min-height: 3px; max-height: 3px; }}
    QMenu {{ background: {COLORS.surface}; color: {COLORS.primary}; border: 1px solid {COLORS.border};
             border-radius: 10px; padding: 4px; }}
    QMenu::item {{ padding: 6px 22px 6px 10px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {COLORS.hover}; }}
    QMenu#documentChromePopup {{ background: {CHROME.raised}; color: {CHROME.primary};
        border: 1px solid {CHROME.border}; padding: 5px; }}
    QMenu#documentChromePopup::item {{ padding: 6px 26px 6px 14px; }}
    QMenu#documentChromePopup::item:selected {{ background: {CHROME.caption_hover};
        border-left: 2px solid {CHROME.accent}; padding-left: 12px; }}
    QMenu#documentChromePopup::item:pressed {{ border-left-color: {CHROME.accent_pressed}; }}
    QMenu#documentChromePopup::item:disabled {{ color: {CHROME.disabled}; }}
    QMenu#documentChromePopup::separator {{ height: 1px; background: {CHROME.divider}; margin: 4px 6px; }}
    QLineEdit, QPlainTextEdit, QSpinBox {{ background: {COLORS.surface}; color: {COLORS.primary};
                                            border: 1px solid {COLORS.border}; border-radius: 8px; padding: 4px 7px; }}
    QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus {{ border-color: {COLORS.accent}; }}
    QToolButton#contextFontFamily {{ background: rgba(255, 255, 255, 6);
        border: 1px solid {COLORS.border}; border-radius: 9px; padding: 5px 9px; }}
    QToolButton#contextFontFamily:hover {{ background: {COLORS.hover}; }}
    CenteredMenuButton::menu-indicator {{ image: none; width: 0; height: 0; }}
    QSpinBox#contextFontSize {{ min-width: 36px; max-width: 36px; padding: 3px 4px; }}
    QToolButton#contextStepButton {{ min-width: 23px; min-height: 23px; max-width: 23px; max-height: 23px;
                                     border-radius: 10px; padding: 0; background: rgba(255, 255, 255, 10);
                                     border: 1px solid {COLORS.border}; }}
    QToolButton#contextStepButton:hover {{ background: {COLORS.pressed}; border-color: #555A61; }}
    QToolButton#contextStepButton:pressed {{ background: {COLORS.chrome}; border-color: {COLORS.border}; }}
    QWidget#viewZoomRow {{ background: transparent; }}
    QToolButton#viewZoomButton {{ min-width: 24px; min-height: 24px; max-width: 24px; max-height: 24px;
                                  border-radius: 12px; padding: 0; background: {COLORS.hover};
                                  border: 1px solid {COLORS.border}; }}
    QToolButton#viewZoomButton:hover {{ background: {COLORS.pressed}; }}
    QToolButton#viewZoomButton:pressed {{ background: {COLORS.chrome}; }}
    QLabel#viewZoomLabel {{ min-width: 46px; color: {COLORS.primary}; }}
    QDockWidget {{ background: {COLORS.chrome}; color: {COLORS.primary}; }}
    QDockWidget::title {{ background: {COLORS.chrome}; padding: 7px 9px; border-bottom: 1px solid {COLORS.border}; }}
    QListWidget {{ background: {COLORS.chrome}; border: 0; }}
    QDockWidget#annotation_sidebar {{ background: transparent; }}
    QDockWidget#annotation_sidebar::title {{ background: transparent; }}
    QListWidget#annotation_list, QTextEdit#annotation_detail {{ background: transparent; border: 0; }}
    QLabel#annotation_author {{ color: {COLORS.secondary}; }}
    QWidget#annotation_card QPushButton {{ text-align: left; }}
    QListWidget::item {{ padding: 7px 8px; border-radius: 6px; }}
    QListWidget#annotation_list::item {{ padding: 0; }}
    QListWidget::item:hover {{ background: {COLORS.hover}; }}
    QListWidget::item:selected {{ background: {COLORS.active}; color: {COLORS.primary}; }}
    QMainWindow::separator {{
        width: 7px;
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {COLORS.app}, stop:0.4285 {COLORS.app}, stop:0.4286 {COLORS.border},
            stop:0.5714 {COLORS.border}, stop:0.5715 {COLORS.app}, stop:1 {COLORS.app});
    }}
    """


def rgb_hex(color: RgbColor | None) -> str:
    if color is None:
        return COLORS.surface
    return "#%02X%02X%02X" % (round(color.red * 255), round(color.green * 255),
                               round(color.blue * 255))


def icon(name: str, *, color: str | None = None, size: int = 20, swatch: str | None = None) -> QIcon:
    """Rasterize the same line drawing at common Windows display densities."""
    result = QIcon()
    for dpr in (1.0, 1.25, 1.5, 2.0, 3.0):
        for mode, foreground in ((QIcon.Mode.Normal, color or COLORS.primary),
                                 (QIcon.Mode.Disabled, COLORS.disabled)):
            mark = COLORS.disabled if swatch is not None and mode == QIcon.Mode.Disabled else swatch
            result.addPixmap(_line_icon_pixmap(name, foreground, size, dpr, mark), mode)
    return result


def _line_icon_pixmap(name: str, color: str, size: int, dpr: float, swatch: str | None) -> QPixmap:
    pixmap = QPixmap(round(size * dpr), round(size * dpr))
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 24, size / 24)
    painter.setPen(QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if name in {"minimize", "maximize", "restore", "close"}:
        pen = painter.pen()
        pen.setWidthF(1.5)
        painter.setPen(pen)
    if name == "minimize":
        painter.drawLine(5, 12, 19, 12)
    elif name == "maximize":
        painter.drawRoundedRect(6, 6, 12, 12, 0.7, 0.7)
    elif name == "restore":
        painter.drawRoundedRect(5, 8, 11, 11, 0.7, 0.7)
        outline = QPainterPath()
        outline.moveTo(8, 5)
        outline.lineTo(19, 5)
        outline.lineTo(19, 16)
        painter.drawPath(outline)
    elif name == "close":
        painter.drawLine(7, 7, 17, 17)
        painter.drawLine(7, 17, 17, 7)
    elif name == "pen":
        pen = QPainterPath(QPointF(4, 16))
        pen.lineTo(5.3, 11.6)
        pen.lineTo(14.4, 2.5)
        pen.quadTo(15.4, 1.5, 16.4, 2.5)
        pen.lineTo(18.1, 4.2)
        pen.quadTo(19.1, 5.2, 18.1, 6.2)
        pen.lineTo(9, 15.3)
        pen.closeSubpath()
        pen.moveTo(12.9, 4)
        pen.lineTo(16.6, 7.7)
        pen.moveTo(3, 20)
        pen.cubicTo(7.5, 23, 12, 16.2, 16, 17.7)
        pen.quadTo(18, 19, 21, 17.5)
        painter.drawPath(pen)
    elif name == "textbox":
        painter.drawRoundedRect(3, 4, 18, 16, 3, 3)
        painter.drawLine(8, 9, 16, 9)
        painter.drawLine(12, 9, 12, 16)
    elif name == "callout":
        outline = QPainterPath(QPointF(7, 4))
        outline.lineTo(17, 4)
        outline.quadTo(20, 4, 20, 7)
        outline.lineTo(20, 12)
        outline.quadTo(20, 15, 17, 15)
        outline.lineTo(12, 15)
        outline.lineTo(6, 20)
        outline.lineTo(7, 15)
        outline.quadTo(4, 15, 4, 12)
        outline.lineTo(4, 7)
        outline.quadTo(4, 4, 7, 4)
        outline.closeSubpath()
        painter.drawPath(outline)
        painter.drawLine(8, 9, 16, 9)
    elif name == "highlight":
        marker = QPainterPath(QPointF(5.5, 16.5))
        marker.lineTo(6.5, 12)
        marker.lineTo(15.5, 3)
        marker.quadTo(16.2, 2.3, 17, 3)
        marker.lineTo(20, 6)
        marker.quadTo(20.7, 6.8, 20, 7.5)
        marker.lineTo(11, 16.5)
        marker.closeSubpath()
        marker.moveTo(7, 11.5)
        marker.lineTo(11.5, 16)
        painter.drawPath(marker)
        _paint_color_bar(painter, swatch or color)
    elif name in {"delete", "replace"}:
        _paint_struck_text(painter, show_caret=name == "replace")
    elif name == "text-color":
        painter.drawLine(7, 16, 12, 4)
        painter.drawLine(12, 4, 17, 16)
        painter.drawLine(9, 12, 15, 12)
        _paint_color_bar(painter, swatch or color)
    elif name == "bold":
        pen = painter.pen()
        pen.setWidthF(2.7)
        painter.setPen(pen)
        letter = QPainterPath(QPointF(7, 19))
        letter.lineTo(7, 5)
        letter.lineTo(13, 5)
        letter.cubicTo(18, 5, 18, 12, 13, 12)
        letter.lineTo(7, 12)
        letter.moveTo(13, 12)
        letter.cubicTo(19, 12, 19, 19, 13, 19)
        letter.lineTo(7, 19)
        painter.drawPath(letter)
    elif name == "italic":
        painter.drawLine(9, 5, 18, 5)
        painter.drawLine(14, 5, 10, 19)
        painter.drawLine(6, 19, 15, 19)
    elif name in {"fill-color", "border-color"}:
        _paint_color_square(painter, name, color, swatch)
    elif name == "color-chevron":
        pen = painter.pen()
        pen.setWidthF(2.8)
        painter.setPen(pen)
        chevron = QPainterPath(QPointF(5, 9))
        chevron.lineTo(12, 16)
        chevron.lineTo(19, 9)
        painter.drawPath(chevron)
    elif name == "open-folder":
        folder = QPainterPath(QPointF(3, 17))
        folder.lineTo(3, 7)
        folder.quadTo(3, 5, 5, 5)
        folder.lineTo(9, 5)
        folder.lineTo(12, 8)
        folder.lineTo(18, 8)
        folder.quadTo(20, 8, 20, 10)
        folder.moveTo(3, 17)
        folder.lineTo(6, 11)
        folder.lineTo(22, 11)
        folder.lineTo(19, 18)
        folder.quadTo(18.5, 19, 17, 19)
        folder.lineTo(5, 19)
        folder.quadTo(3, 19, 3, 17)
        painter.drawPath(folder)
    elif name == "layout":
        for x, y in ((4, 4), (14, 4), (4, 14), (14, 14)):
            painter.drawRoundedRect(x, y, 6, 6, 1, 1)
    elif name == "chevron-up":
        painter.drawLine(7, 14, 12, 9)
        painter.drawLine(12, 9, 17, 14)
    elif name == "chevron-down":
        painter.drawLine(7, 10, 12, 15)
        painter.drawLine(12, 15, 17, 10)
    else:
        painter.drawEllipse(6, 6, 12, 12)
    painter.end()
    return pixmap


def _paint_struck_text(painter: QPainter, *, show_caret: bool) -> None:
    painter.save()
    painter.translate(0, 0 if show_caret else 2)
    pen = painter.pen()
    pen.setWidthF(1.5)
    painter.setPen(pen)
    letters = QPainterPath()
    letters.addEllipse(QRectF(2.5, 8, 4.5, 6.5))
    letters.moveTo(7, 8)
    letters.lineTo(7, 14.5)
    letters.addEllipse(QRectF(10, 8, 4.5, 6.5))
    letters.moveTo(10, 4.5)
    letters.lineTo(10, 14.5)
    letters.moveTo(21.5, 8.8)
    letters.cubicTo(15.5, 5, 15.5, 17.5, 21.5, 13.7)
    painter.drawPath(letters)
    painter.drawLine(1, 11.2, 23, 11.2)
    if show_caret:
        caret = QPainterPath(QPointF(9, 21))
        caret.lineTo(12, 17.5)
        caret.lineTo(15, 21)
        painter.drawPath(caret)
    painter.restore()


def _paint_color_bar(painter: QPainter, color: str) -> None:
    fill = QColor(color)
    painter.setPen(QPen(QColor(COLORS.secondary), .8) if fill.lightness() < 70 else Qt.PenStyle.NoPen)
    painter.setBrush(fill)
    painter.drawRoundedRect(QRectF(4, 19.5, 16, 2.6), 1.3, 1.3)


def _paint_color_square(painter: QPainter, name: str, foreground: str, swatch: str | None) -> None:
    color = QColor(swatch or foreground)
    painter.setPen(QPen(QColor(foreground), 1.2))
    rect = QRectF(4, 4, 16, 16)
    if swatch is not None:
        if name == "fill-color":
            painter.setBrush(color)
            if color.lightness() >= 70:
                painter.setPen(Qt.PenStyle.NoPen)
        else:
            if color.lightness() < 70:
                painter.drawRoundedRect(rect.adjusted(-1.5, -1.5, 1.5, 1.5), 4, 4)
            painter.setPen(QPen(color, 2))
    painter.drawRoundedRect(rect, 3, 3)
    if swatch is None:
        painter.drawLine(6, 18, 18, 6)


def fill_swatch_icon(color: RgbColor | None, *, size: int = 20) -> QIcon:
    return icon("fill-color", size=size, swatch=rgb_hex(color) if color is not None else None)


def border_swatch_icon(color: RgbColor | None, *, size: int = 20) -> QIcon:
    return icon("border-color", size=size, swatch=rgb_hex(color) if color is not None else None)


def stroke_swatch_icon(color: RgbColor, *, size: int = 20) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(rgb_hex(color)), 2.4, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    stroke = QPainterPath()
    stroke.moveTo(3, size - 6)
    stroke.cubicTo(7, size - 12, 12, size - 2, size - 3, 5)
    painter.drawPath(stroke)
    painter.end()
    return QIcon(pixmap)


def text_color_icon(color: RgbColor, *, size: int = 20) -> QIcon:
    return icon("text-color", size=size, swatch=rgb_hex(color))


def highlight_icon(color: RgbColor | None) -> QIcon:
    return icon("highlight", swatch=rgb_hex(color) if color is not None else None)


def configure_swatch_menu(menu: QMenu, entries: tuple[tuple[str, RgbColor | None, QAction], ...],
                          *, role: str = "fill") -> None:
    """Present existing QAction choices as one reusable compact swatch grid."""
    host = QWidget(menu)
    layout = QGridLayout(host)
    layout.setContentsMargins(5, 5, 5, 5)
    layout.setSpacing(4)
    icon_for_role = {"stroke": stroke_swatch_icon, "fill": fill_swatch_icon,
                     "border": border_swatch_icon,
                     "text": text_color_icon}[role]
    for index, (name, color, action) in enumerate(entries):
        swatch = icon_for_role(color)
        # QToolButton mirrors its default QAction. Keeping the swatch on the
        # QAction avoids a later action-state update restoring an empty icon.
        action.setIcon(swatch)
        button = QToolButton(host)
        button.setObjectName("colorControl")
        button.setProperty("swatch_role", role)
        button.setProperty("swatch_renderer", "text-color" if role == "text" else role)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        button.setFixedSize(QSize(28, 28))
        button.setIconSize(QSize(20, 20))
        button.setToolTip(name.replace("-", " ").capitalize())
        button.setDefaultAction(action)
        layout.addWidget(button, index // 4, index % 4)
    container = QWidgetAction(menu)
    container.setDefaultWidget(host)
    menu.addAction(container)
