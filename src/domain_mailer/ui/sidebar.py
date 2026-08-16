"""Navigation sidebar widget for DomainMailer."""

from __future__ import annotations
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QSpacerItem,
    QSizePolicy,
)

class Sidebar(QFrame):
    page_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.buttons = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 20)
        layout.setSpacing(4)

        # Title
        title = QLabel("DomainMailer")
        title.setObjectName("SidebarTitle")
        subtitle = QLabel("Domain Outreach")
        subtitle.setObjectName("SidebarSubtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Nav items
        nav_items = [
            ("Dashboard", 0),
            ("New Campaign", 1),
            ("Campaigns", 2),
            ("Leads", 3),
            ("Settings", 4),
        ]

        for text, index in nav_items:
            btn = QPushButton(text)
            btn.setProperty("class", "nav-button")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, idx=index: self.set_active_page(idx))
            self.buttons.append(btn)
            layout.addWidget(btn)

        layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))

        if self.buttons:
            self.buttons[0].setChecked(True)

    def set_active_page(self, index: int):
        for i, btn in enumerate(self.buttons):
            btn.setChecked(i == index)
        self.page_changed.emit(index)
