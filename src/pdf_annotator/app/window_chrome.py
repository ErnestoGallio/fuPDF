"""Opaque Qt chrome: widget input only, with system move/resize delegation."""

import logging
import sys

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QMenuBar, QStackedWidget, QTabWidget,
                               QToolButton, QWidget)

from .ui_chrome import CHROME, icon


def _prefer_native_corners(window: QWidget) -> None:
    if (sys.platform != "win32" or sys.getwindowsversion().build < 22000
            or QApplication.platformName() != "windows"):
        return
    hwnd = window.internalWinId()
    if not hwnd:
        return

    import ctypes
    from ctypes import wintypes

    # DWM decides when an opaque window can be rounded, including snapped
    # and maximized states. The preference leaves Qt hit testing intact.
    set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
    set_attribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    set_attribute.restype = ctypes.c_long
    corner_preference = 33  # DWMWA_WINDOW_CORNER_PREFERENCE
    round_if_appropriate = ctypes.c_int(2)  # DWMWCP_ROUND
    result = set_attribute(hwnd, corner_preference, ctypes.byref(round_if_appropriate),
                           ctypes.sizeof(round_if_appropriate))
    if result:
        logging.getLogger(__name__).debug("DWM corner preference unavailable: %#x", result & 0xFFFFFFFF)


class WindowChrome(QObject):
    """Own caption controls and empty-background gestures without native overlap."""

    RESIZE_BORDER = 6

    def __init__(self, window: QWidget, tabs: QTabWidget, menu: QMenuBar) -> None:
        super().__init__(window)
        self.window, self.tabs, self.menu = window, tabs, menu
        self.tab_bar = tabs.tabBar()
        flags = window.windowFlags() & ~(Qt.WindowType.ExpandedClientAreaHint
                                        | Qt.WindowType.NoTitleBarBackgroundHint
                                        | Qt.WindowType.CustomizeWindowHint)
        window.setWindowFlags(flags | Qt.WindowType.FramelessWindowHint)
        palette = window.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(CHROME.background))
        window.setPalette(palette)
        window.setAutoFillBackground(True)
        window.setMouseTracking(True)
        self.controls = QWidget(tabs)
        self.controls.setObjectName("windowControls")
        layout = QHBoxLayout(self.controls)
        # Keep an empty 32 px drag strip even when many tabs fill the row.
        layout.setContentsMargins(36, 0, 0, 0)
        layout.setSpacing(2)
        self.minimize_button = self._button("minimize", "Riduci a icona")
        self.maximize_button = self._button("maximize", "Ingrandisci")
        self.close_button = self._button("close", "Chiudi")
        self.close_button.setObjectName("windowCloseButton")
        for button in (self.minimize_button, self.maximize_button, self.close_button):
            layout.addWidget(button)
        self.minimize_button.clicked.connect(window.showMinimized)
        self.maximize_button.clicked.connect(self.toggle_maximized)
        self.close_button.clicked.connect(window.close)
        # QTabWidget otherwise collapses a corner widget when no tabs exist.
        self.controls.setFixedHeight(menu.height())
        tabs.setCornerWidget(self.controls, Qt.Corner.TopRightCorner)
        # The tab bar can cover free caption space. Its actual tabs and
        # interactive children still keep their own input.
        tabs.installEventFilter(self)
        self.tab_bar.installEventFilter(self)
        self.controls.installEventFilter(self)
        left, right, top, bottom = (Qt.Edge.LeftEdge, Qt.Edge.RightEdge,
                                    Qt.Edge.TopEdge, Qt.Edge.BottomEdge)
        self._resize_handles = {}
        for edges, cursor in (
            (left, Qt.CursorShape.SizeHorCursor), (right, Qt.CursorShape.SizeHorCursor),
            (top, Qt.CursorShape.SizeVerCursor), (bottom, Qt.CursorShape.SizeVerCursor),
            (left | top, Qt.CursorShape.SizeFDiagCursor), (right | bottom, Qt.CursorShape.SizeFDiagCursor),
            (right | top, Qt.CursorShape.SizeBDiagCursor), (left | bottom, Qt.CursorShape.SizeBDiagCursor),
        ):
            handle = QWidget(window)
            handle.setCursor(cursor)
            handle.installEventFilter(self)
            self._resize_handles[edges] = handle
        window.installEventFilter(self)
        self._sync_window_state()
        _prefer_native_corners(window)

    def _button(self, glyph: str, name: str) -> QToolButton:
        button = QToolButton(self.controls)
        button.setObjectName("windowCaptionButton")
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        button.setIcon(icon(glyph, color=CHROME.primary))
        button.setIconSize(QSize(20, 20))
        button.setFixedSize(40, self.menu.height())
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        button.setToolTip(name)
        button.setAccessibleName(name)
        return button

    def _sync_window_state(self) -> None:
        maximized = self.window.isMaximized()
        self.maximize_button.setIcon(icon("restore" if maximized else "maximize", color=CHROME.primary))
        name = "Ripristina" if maximized else "Ingrandisci"
        self.maximize_button.setToolTip(name)
        self.maximize_button.setAccessibleName(name)
        border = 0 if maximized or self.window.isFullScreen() else self.RESIZE_BORDER
        self.window.setContentsMargins(border, border, border, border)
        self._layout_resize_handles()

    def _layout_resize_handles(self) -> None:
        # A cursor on the window itself would be inherited by its content.
        content = self.window.contentsRect()
        width, height = self.window.width(), self.window.height()
        for edges, handle in self._resize_handles.items():
            x, w = content.x(), content.width()
            y, h = content.y(), content.height()
            if edges & Qt.Edge.LeftEdge:
                x, w = 0, content.left()
            elif edges & Qt.Edge.RightEdge:
                x, w = content.right() + 1, width - content.right() - 1
            if edges & Qt.Edge.TopEdge:
                y, h = 0, content.top()
            elif edges & Qt.Edge.BottomEdge:
                y, h = content.bottom() + 1, height - content.bottom() - 1
            handle.setGeometry(x, y, w, h)
            handle.setVisible(w > 0 and h > 0)

    def is_title_area(self, surface: QWidget, position: QPoint) -> bool:
        if (surface not in (self.tabs, self.tab_bar, self.controls)
                or not surface.rect().contains(position) or position.y() >= self.menu.height()):
            return False
        child = surface.childAt(position)
        if surface is self.tab_bar:
            return child is None and self.tab_bar.tabAt(position) == -1
        # Without tabs, Qt extends the empty page container into the caption.
        # It propagates its clicks to QTabWidget and has no page to interact with.
        return child is None or (surface is self.tabs and not self.tabs.count()
                                 and isinstance(child, QStackedWidget) and child.parentWidget() is self.tabs)

    def resize_edges(self, position: QPoint) -> Qt.Edge:
        edges = Qt.Edge(0)
        if not self.window.rect().contains(position):
            return edges
        content = self.window.contentsRect()
        if position.x() < content.left():
            edges |= Qt.Edge.LeftEdge
        elif position.x() > content.right():
            edges |= Qt.Edge.RightEdge
        if position.y() < content.top():
            edges |= Qt.Edge.TopEdge
        elif position.y() > content.bottom():
            edges |= Qt.Edge.BottomEdge
        return edges

    def eventFilter(self, watched, event) -> bool:
        kind = event.type()
        if watched is self.window:
            if kind == QEvent.Type.WindowStateChange:
                self._sync_window_state()
            elif kind == QEvent.Type.Resize:
                self._layout_resize_handles()
            elif kind == QEvent.Type.WinIdChange:
                _prefer_native_corners(self.window)
        if ((watched is self.window or watched in self._resize_handles.values())
                and kind == QEvent.Type.MouseButtonPress
                and event.button() == Qt.MouseButton.LeftButton):
            position = watched.mapTo(self.window, event.position().toPoint())
            edges = self.resize_edges(position)
            if edges:
                if self.window.windowHandle().startSystemResize(edges):
                    event.accept()
                # A failed native start must not bubble up and be attempted twice.
                return True
        if (watched in (self.tabs, self.tab_bar, self.controls)
              and kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick)
              and event.button() == Qt.MouseButton.LeftButton
              and self.is_title_area(watched, event.position().toPoint())):
            if kind == QEvent.Type.MouseButtonDblClick:
                self.toggle_maximized()
                return True
            return self.window.windowHandle().startSystemMove()
        return super().eventFilter(watched, event)

    def toggle_maximized(self) -> None:
        if self.window.isMaximized():
            self.window.showNormal()
        else:
            self.window.showMaximized()
