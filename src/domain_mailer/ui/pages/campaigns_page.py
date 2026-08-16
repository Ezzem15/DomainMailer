"""Campaigns list page for DomainMailer (Phase 2 real cards & actions)."""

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
    QMessageBox,
)
from domain_mailer.services.campaign_service import CampaignService
from domain_mailer.database.models import Campaign

class CampaignCard(QFrame):
    open_requested = Signal(int)
    edit_requested = Signal(int)
    duplicate_requested = Signal(int)
    delete_requested = Signal(int)

    def __init__(self, campaign: Campaign, lead_count: int, parent=None):
        super().__init__(parent)
        self.campaign_id = campaign.id
        self.setProperty("class", "card")
        self.setMinimumWidth(320)
        self._init_ui(campaign, lead_count)

    def _init_ui(self, campaign: Campaign, lead_count: int):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Top row: Domain & Status badge
        top_row = QHBoxLayout()
        domain_label = QLabel(campaign.domain_name)
        domain_label.setStyleSheet("font-size: 17px; font-weight: 700; color: #0F172A;")
        top_row.addWidget(domain_label)

        top_row.addSpacerItem(QSpacerItem(10, 10, QSizePolicy.Expanding, QSizePolicy.Minimum))

        status_badge = QLabel(campaign.status.value if hasattr(campaign.status, "value") else str(campaign.status))
        status_style = (
            "background-color: #F1F5F9; color: #475569; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; text-transform: uppercase;"
        )
        if campaign.status.value == "Running":
            status_style = "background-color: #ECFDF5; color: #059669; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;"
        elif campaign.status.value == "Ready":
            status_style = "background-color: #EFF6FF; color: #2563EB; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;"

        status_badge.setStyleSheet(status_style)
        top_row.addWidget(status_badge)
        layout.addLayout(top_row)

        # Price row
        price_label = QLabel(f"${campaign.asking_price}")
        price_label.setStyleSheet("font-size: 20px; font-weight: 800; color: #1E293B;")
        layout.addWidget(price_label)

        # Leads count row
        leads_label = QLabel(f"{lead_count} Leads")
        leads_label.setStyleSheet("font-size: 14px; font-weight: 600; color: #64748B;")
        layout.addWidget(leads_label)

        # Divider
        div = QFrame()
        div.setStyleSheet("border-top: 1px solid #E2E8F0; margin-top: 4px; margin-bottom: 4px;")
        layout.addWidget(div)

        # Actions row: [ Open ] [ Edit ] [ Duplicate ] [ Delete ]
        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)

        open_btn = QPushButton("Open")
        open_btn.setProperty("class", "btn-secondary")
        open_btn.setStyleSheet("padding: 6px 12px; font-size: 12px;")
        open_btn.clicked.connect(lambda: self.open_requested.emit(self.campaign_id))
        actions_row.addWidget(open_btn)

        edit_btn = QPushButton("Edit")
        edit_btn.setProperty("class", "btn-secondary")
        edit_btn.setStyleSheet("padding: 6px 12px; font-size: 12px;")
        edit_btn.clicked.connect(lambda: self.edit_requested.emit(self.campaign_id))
        actions_row.addWidget(edit_btn)

        dup_btn = QPushButton("Duplicate")
        dup_btn.setProperty("class", "btn-secondary")
        dup_btn.setStyleSheet("padding: 6px 12px; font-size: 12px;")
        dup_btn.clicked.connect(lambda: self.duplicate_requested.emit(self.campaign_id))
        actions_row.addWidget(dup_btn)

        actions_row.addSpacerItem(QSpacerItem(10, 10, QSizePolicy.Expanding, QSizePolicy.Minimum))

        del_btn = QPushButton("Delete")
        del_btn.setStyleSheet("color: #EF4444; border: none; background: transparent; font-size: 12px; font-weight: 600; padding: 6px;")
        del_btn.clicked.connect(lambda: self.delete_requested.emit(self.campaign_id))
        actions_row.addWidget(del_btn)

        layout.addLayout(actions_row)

class CampaignsPage(QWidget):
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

        # Empty state container
        self.empty_card = QFrame()
        self.empty_card.setProperty("class", "card")
        empty_layout = QVBoxLayout(self.empty_card)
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

        layout.addWidget(self.empty_card)
        self.refresh_campaigns()

    def refresh_campaigns(self):
        # Clear existing card widgets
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

        cols = 2
        for idx, camp in enumerate(campaigns):
            lead_count = CampaignService.get_campaign_lead_count(camp.id)
            card = CampaignCard(camp, lead_count)
            card.open_requested.connect(self.open_campaign_requested.emit)
            card.edit_requested.connect(self.edit_campaign_requested.emit)
            card.duplicate_requested.connect(self._handle_duplicate)
            card.delete_requested.connect(self._handle_delete)

            row = idx // cols
            col = idx % cols
            self.cards_layout.addWidget(card, row, col)

    def _handle_duplicate(self, campaign_id: int):
        CampaignService.duplicate_campaign(campaign_id)
        self.refresh_campaigns()

    def _handle_delete(self, campaign_id: int):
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
            self.refresh_campaigns()

