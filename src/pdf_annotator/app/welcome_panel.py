"""The empty document surface, hosted below the existing tab chrome."""

from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtGui import QAction, QFont, QIcon
from PySide6.QtWidgets import (QLabel, QPushButton, QScrollArea, QSizePolicy, QSpacerItem,
                               QVBoxLayout, QWidget)

from .branding import APPLICATION_NAME, ICON_PATH, application_version
from .typography import status_font
from .ui_chrome import CHROME, icon


class WelcomePanel(QScrollArea):
    def __init__(self, parent: QWidget, chrome_height: int, open_action: QAction) -> None:
        super().__init__(parent)
        self._chrome_height = chrome_height
        self.setObjectName("welcomePanel")
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setStyleSheet(f"""
            QScrollArea#welcomePanel, QWidget#welcomeSurface {{ background: {CHROME.background}; }}
            QLabel#welcomeTitle {{ color: {CHROME.primary}; }}
            QLabel#welcomeHint {{ color: {CHROME.secondary}; }}
            QPushButton#welcomeOpen {{ background: {CHROME.accent}; color: {CHROME.background};
                border: 1px solid transparent; border-radius: 8px; padding: 8px 14px; font-weight: 600; }}
            QPushButton#welcomeOpen:hover {{ background: {CHROME.accent_hover}; }}
            QPushButton#welcomeOpen:pressed {{ background: {CHROME.accent_pressed}; }}
            QPushButton#welcomeOpen:focus {{ border-color: {CHROME.primary}; }}
        """)
        surface = QWidget()
        surface.setObjectName("welcomeSurface")
        self.setWidget(surface)
        layout = QVBoxLayout(surface)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(0)
        center = Qt.AlignmentFlag.AlignHCenter

        group = QVBoxLayout()
        group.setSpacing(0)
        logo = QLabel()
        # The official ICO is already cropped from the original PNG and shipped.
        logo.setPixmap(QIcon(str(ICON_PATH.with_suffix(".ico"))).pixmap(QSize(90, 90), 3.0))
        logo.setFixedSize(90, 90)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        group.addWidget(logo, alignment=center)
        group.addSpacing(10)
        title = QLabel("Apri un PDF")
        title.setObjectName("welcomeTitle")
        title_font = QFont(self.font())
        title_font.setPixelSize(26)
        title_font.setWeight(QFont.Weight.DemiBold)
        title.setFont(title_font)
        group.addWidget(title, alignment=center)
        group.addSpacing(4)
        hint = QLabel("Trascina un documento in questa finestra")
        hint.setObjectName("welcomeHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        group.addWidget(hint)
        group.addSpacing(12)
        self.open_button = QPushButton("Apri PDF…")
        self.open_button.setObjectName("welcomeOpen")
        self.open_button.setIcon(icon("open-folder", size=18, color=CHROME.background))
        self.open_button.setIconSize(QSize(18, 18))
        self.open_button.clicked.connect(open_action.trigger)
        group.addWidget(self.open_button, alignment=center)
        group.addSpacing(6)
        shortcut = QLabel(open_action.shortcut().toString())
        shortcut.setObjectName("welcomeHint")
        shortcut.setFont(status_font(self.font()))
        group.addWidget(shortcut, alignment=center)

        footer = QLabel(f"{APPLICATION_NAME} · v{application_version()}")
        footer.setObjectName("welcomeHint")
        footer.setFont(status_font(self.font()))
        # Balance the footer vertically, giving back its mirror space in short windows.
        layout.addSpacerItem(QSpacerItem(0, footer.sizeHint().height() + 4,
                                         QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Preferred))
        layout.addStretch()
        layout.addLayout(group)
        layout.addStretch()
        layout.addSpacing(4)
        layout.addWidget(footer, alignment=center)
        parent.installEventFilter(self)
        self._fit_parent()

    def _fit_parent(self) -> None:
        parent = self.parentWidget()
        self.setGeometry(0, self._chrome_height, parent.width(),
                         max(0, parent.height() - self._chrome_height))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.parentWidget() and event.type() == QEvent.Type.Resize:
            self._fit_parent()
        return super().eventFilter(watched, event)
