"""Modal dialog for viewing recipient statuses, sent email history, and applying stop conditions."""

from __future__ import annotations
from typing import Optional
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QMessageBox,
    QFrame,
    QComboBox,
)

from domain_mailer.database.models import Campaign, CampaignLead, EmailMessage
from domain_mailer.database.session import get_db
from domain_mailer.services.campaign_service import CampaignService
from domain_mailer.services.campaign_execution_service import CampaignExecutionService

class CampaignLeadsStatusModal(QDialog):
    def __init__(self, campaign_id: int, parent=None):
        super().__init__(parent)
        self.campaign_id = campaign_id
        self.setWindowTitle("Recipient Statuses & Manual Stop Actions")
        self.resize(850, 550)
        self._init_ui()
        self._load_leads()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Header
        camp = CampaignService.get_campaign(self.campaign_id)
        domain_name = camp.domain_name if camp else "Campaign"

        header_box = QVBoxLayout()
        title = QLabel(f"Recipients for {domain_name}")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        desc = QLabel("Track delivery progress, view sequence status, and manually record replies or opt-outs.")
        desc.setStyleSheet("font-size: 13px; color: #64748B;")
        header_box.addWidget(title)
        header_box.addWidget(desc)
        layout.addLayout(header_box)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Recipient", "Company", "Current Stage", "Status", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        # Bottom row
        bottom_row = QHBoxLayout()
        bottom_row.addStretch()

        close_btn = QPushButton("Close")
        close_btn.setProperty("class", "btn-secondary")
        close_btn.clicked.connect(self.accept)
        bottom_row.addWidget(close_btn)

        layout.addLayout(bottom_row)

    def _load_leads(self):
        leads = CampaignService.get_campaign_leads(self.campaign_id)
        self.table.setRowCount(len(leads))

        for row, cl in enumerate(leads):
            # Lead email & name
            name_str = f"{cl.lead.full_name} <{cl.lead.email}>" if cl.lead.full_name else cl.lead.email
            self.table.setItem(row, 0, QTableWidgetItem(name_str))
            self.table.setItem(row, 1, QTableWidgetItem(cl.lead.company or "—"))
            self.table.setItem(row, 2, QTableWidgetItem(f"Step {cl.current_step}"))

            # Status Badge
            status_item = QTableWidgetItem(cl.status)
            status_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 3, status_item)

            # Actions combo
            actions_widget = QWidget()
            a_layout = QHBoxLayout(actions_widget)
            a_layout.setContentsMargins(4, 2, 4, 2)
            a_layout.setSpacing(6)

            action_combo = QComboBox()
            action_combo.addItem("Update Status...", None)
            action_combo.addItem("Mark Replied (Stop)", "Replied")
            action_combo.addItem("Mark Interested (Stop)", "Interested")
            action_combo.addItem("Mark Not Interested (Stop)", "NotInterested")
            action_combo.addItem("Mark Unsubscribed (Stop & Suppress)", "Unsubscribed")
            action_combo.addItem("Mark Bounced (Stop & Suppress)", "Bounced")

            cl_id = cl.id
            action_combo.currentIndexChanged.connect(lambda idx, c=action_combo, cid=cl_id: self._handle_status_change(c, cid))
            a_layout.addWidget(action_combo)

            self.table.setCellWidget(row, 4, actions_widget)

    def _handle_status_change(self, combo: QComboBox, cl_id: int):
        action_val = combo.currentData()
        if not action_val:
            return

        if action_val == "Replied":
            CampaignExecutionService.mark_lead_replied(self.campaign_id, cl_id)
        elif action_val == "Interested":
            CampaignExecutionService.mark_lead_interested(self.campaign_id, cl_id)
        elif action_val == "NotInterested":
            CampaignExecutionService.mark_lead_not_interested(self.campaign_id, cl_id)
        elif action_val == "Unsubscribed":
            CampaignExecutionService.mark_lead_unsubscribed(self.campaign_id, cl_id)
        elif action_val == "Bounced":
            CampaignExecutionService.mark_lead_bounced(self.campaign_id, cl_id)

        combo.blockSignals(True)
        combo.setCurrentIndex(0)
        combo.blockSignals(False)

        self._load_leads()
