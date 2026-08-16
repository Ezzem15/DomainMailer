"""Campaigns list page for DomainMailer (Phase 1 shell)."""

from __future__ import annotations
from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QSpacerItem,
    QSizePolicy,
)

class CampaignsPage(QWidget):
    create_campaign_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(24)

        # Header
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Campaigns")
        title.setProperty("class", "page-title")
        subtitle = QLabel("Manage your domain cold email campaigns")
        subtitle.setProperty("class", "page-subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_layout.addLayout(title_box)

        header_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        new_btn = QPushButton("+ New Campaign")
        new_btn.setProperty("class", "btn-primary")
        new_btn.clicked.connect(self.create_campaign_requested.emit)
        header_layout.addWidget(new_btn)

        layout.addLayout(header_layout)

        # Empty state container
        empty_card = QFrame()
        empty_card.setProperty("class", "card")
        empty_layout = QVBoxLayout(empty_card)
        empty_layout.setContentsMargins(40, 60, 40, 60)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(12)

        icon_label = QLabel("🚀")
        icon_label.setStyleSheet("font-size: 48px; margin-bottom: 8px;")
        icon_label.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(icon_label)

        empty_title = QLabel("No active campaigns")
        empty_title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        empty_title.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(empty_title)

        empty_desc = QLabel("Your outreach campaigns will appear here once created.")
        empty_desc.setStyleSheet("font-size: 14px; color: #64748B; margin-bottom: 16px;")
        empty_desc.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(empty_desc)

        cta_btn = QPushButton("Create Your First Campaign")
        cta_btn.setProperty("class", "btn-primary")
        cta_btn.setFixedWidth(240)
        cta_btn.clicked.connect(self.create_campaign_requested.emit)
        empty_layout.addWidget(cta_btn, alignment=Qt.AlignCenter)

        layout.addWidget(empty_card)
        layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))
