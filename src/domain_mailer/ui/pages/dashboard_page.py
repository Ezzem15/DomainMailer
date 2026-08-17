"""Dashboard page for DomainMailer (Phase 2 real campaign cards & overview)."""

from __future__ import annotations
from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QFrame,
    QScrollArea,
    QSpacerItem,
    QSizePolicy,
)
from domain_mailer.services.campaign_service import CampaignService
from domain_mailer.ui.pages.campaigns_page import CampaignCard

class DashboardPage(QWidget):
    create_campaign_requested = Signal()
    edit_campaign_requested = Signal(int)
    open_campaign_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(24)

        # Header Row
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Dashboard")
        title.setProperty("class", "page-title")
        subtitle = QLabel("Overview of your active domain sales campaigns")
        subtitle.setProperty("class", "page-subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_layout.addLayout(title_box)

        header_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        new_campaign_btn = QPushButton("+ New Campaign")
        new_campaign_btn.setProperty("class", "btn-primary")
        new_campaign_btn.clicked.connect(self.create_campaign_requested.emit)
        header_layout.addWidget(new_campaign_btn)

        layout.addLayout(header_layout)

        # Scrollable container for cards
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self.cards_widget = QWidget()
        self.cards_layout = QGridLayout(self.cards_widget)
        self.cards_layout.setContentsMargins(0, 0, 0, 0)
        self.cards_layout.setSpacing(20)
        self.scroll_area.setWidget(self.cards_widget)

        layout.addWidget(self.scroll_area)

        # Campaign Area Empty State Card
        self.empty_card = QFrame()
        self.empty_card.setProperty("class", "card")
        empty_layout = QVBoxLayout(self.empty_card)
        empty_layout.setContentsMargins(40, 60, 40, 60)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(12)

        icon_label = QLabel("📬")
        icon_label.setStyleSheet("font-size: 48px; margin-bottom: 8px;")
        icon_label.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(icon_label)

        empty_title = QLabel("No campaigns yet")
        empty_title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        empty_title.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(empty_title)

        empty_desc = QLabel("Create your first domain outreach campaign.")
        empty_desc.setStyleSheet("font-size: 14px; color: #64748B; margin-bottom: 16px;")
        empty_desc.setAlignment(Qt.AlignCenter)
        empty_layout.addWidget(empty_desc)

        cta_btn = QPushButton("Create Campaign")
        cta_btn.setProperty("class", "btn-primary")
        cta_btn.setFixedWidth(180)
        cta_btn.clicked.connect(self.create_campaign_requested.emit)
        empty_layout.addWidget(cta_btn, alignment=Qt.AlignCenter)

        layout.addWidget(self.empty_card)
        self.refresh_dashboard()

    def refresh_dashboard(self):
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        campaigns = CampaignService.list_campaigns()
        if not campaigns:
            self.empty_card.show()
            self.scroll_area.hide()
            return

        self.empty_card.hide()
        self.scroll_area.show()

        campaign_ids = [c.id for c in campaigns]
        from domain_mailer.services.campaign_execution_service import CampaignExecutionService
        metrics_batch = CampaignExecutionService.get_all_card_metrics_batch(campaign_ids)

        cols = 2
        for idx, camp in enumerate(campaigns):
            card = CampaignCard(camp, metrics=metrics_batch.get(camp.id))
            card.open_requested.connect(self.open_campaign_requested.emit)
            card.edit_requested.connect(self.edit_campaign_requested.emit)
            card.duplicate_requested.connect(lambda cid: (CampaignService.duplicate_campaign(cid), self.refresh_dashboard()))
            card.delete_requested.connect(self._handle_delete)
            card.action_completed.connect(self.refresh_dashboard)

            row = idx // cols
            col = idx % cols
            self.cards_layout.addWidget(card, row, col)

    def _handle_delete(self, campaign_id: int):
        from PySide6.QtWidgets import QMessageBox
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Delete Campaign")
        msg_box.setText("Delete this campaign?")
        msg_box.setInformativeText("Your leads will not be deleted.")
        msg_box.setStandardButtons(QMessageBox.Cancel | QMessageBox.Yes)
        msg_box.button(QMessageBox.Yes).setText("Delete")
        msg_box.setDefaultButton(QMessageBox.Cancel)
        msg_box.setIcon(QMessageBox.Warning)

        if msg_box.exec() == QMessageBox.Yes:
            CampaignService.delete_campaign(campaign_id)
            self.refresh_dashboard()

