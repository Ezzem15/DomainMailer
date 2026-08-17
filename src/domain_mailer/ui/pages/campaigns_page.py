"""Campaigns list page with real-time execution controls, metrics, and stop conditions."""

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
    QProgressBar,
)
from domain_mailer.services.campaign_service import CampaignService
from domain_mailer.services.campaign_execution_service import CampaignExecutionService
from domain_mailer.database.models import Campaign, CampaignStatus
from domain_mailer.ui.modals.campaign_leads_status_modal import CampaignLeadsStatusModal

class CampaignCard(QFrame):
    open_requested = Signal(int)
    edit_requested = Signal(int)
    duplicate_requested = Signal(int)
    delete_requested = Signal(int)
    action_completed = Signal()

    def __init__(self, campaign: Campaign, metrics: dict | None = None, parent=None):
        super().__init__(parent)
        self.campaign_id = campaign.id
        self.setProperty("class", "card")
        self.setMinimumWidth(340)
        self._init_ui(campaign, metrics)

    def _init_ui(self, campaign: Campaign, metrics: dict | None = None):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        # 1. Top row: Domain & Status badge
        top_row = QHBoxLayout()
        domain_label = QLabel(campaign.domain_name)
        domain_label.setStyleSheet("font-size: 16px; font-weight: 700; color: #0F172A;")
        top_row.addWidget(domain_label)
        top_row.addStretch()

        status_str = campaign.status.value if hasattr(campaign.status, "value") else str(campaign.status)
        status_badge = QLabel(status_str.upper())
        if status_str == "Running":
            status_style = "background-color: #DCFCE7; color: #15803D; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;"
        elif status_str == "Paused":
            status_style = "background-color: #FEF3C7; color: #B45309; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;"
        elif status_str == "Completed":
            status_style = "background-color: #DBEAFE; color: #1E40AF; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;"
        elif status_str == "Stopped":
            status_style = "background-color: #F1F5F9; color: #64748B; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;"
        else:
            status_style = "background-color: #F1F5F9; color: #475569; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 700;"

        status_badge.setStyleSheet(status_style)
        top_row.addWidget(status_badge)
        layout.addLayout(top_row)

        # 2. Price and Metrics row
        card_metrics = metrics if metrics is not None else CampaignExecutionService.get_card_metrics(self.campaign_id)
        total_leads = card_metrics.get("total_leads", 0)
        initial_sent = card_metrics.get("initial_sent", 0)
        replies = card_metrics.get("replies", 0)

        mid_row = QHBoxLayout()
        price_lbl = QLabel(f"${campaign.asking_price:,}")
        price_lbl.setStyleSheet("font-size: 18px; font-weight: 800; color: #1E293B;")
        mid_row.addWidget(price_lbl)
        mid_row.addStretch()

        leads_lbl = QLabel(f"{total_leads} Leads ({initial_sent} Sent, {replies} Replies)")
        leads_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #64748B;")
        mid_row.addWidget(leads_lbl)
        layout.addLayout(mid_row)

        # Progress bar
        p_bar = QProgressBar()
        p_bar.setFixedHeight(6)
        p_bar.setTextVisible(False)
        p_bar.setStyleSheet("""
            QProgressBar {
                background-color: #F1F5F9;
                border: none;
                border-radius: 3px;
            }
            QProgressBar::chunk {
                background-color: #2563EB;
                border-radius: 3px;
            }
        """)
        progress_val = int((initial_sent / max(1, total_leads)) * 100) if total_leads > 0 else 0
        p_bar.setValue(progress_val)
        layout.addWidget(p_bar)

        # Divider
        div = QFrame()
        div.setStyleSheet("border-top: 1px solid #E2E8F0; margin-top: 2px; margin-bottom: 2px;")
        layout.addWidget(div)

        # 3. Actions row: Start / Pause / Resume / Stop / Recipients / Edit / Delete
        actions_row = QHBoxLayout()
        actions_row.setSpacing(6)

        if status_str == "Draft":
            start_btn = QPushButton("Start")
            start_btn.setStyleSheet("background-color: #16A34A; color: white; border: none; border-radius: 4px; padding: 5px 10px; font-size: 12px; font-weight: 600;")
            start_btn.clicked.connect(self._handle_start)
            actions_row.addWidget(start_btn)

            edit_btn = QPushButton("Edit")
            edit_btn.setProperty("class", "btn-secondary")
            edit_btn.setStyleSheet("padding: 5px 10px; font-size: 12px;")
            edit_btn.clicked.connect(lambda: self.edit_requested.emit(self.campaign_id))
            actions_row.addWidget(edit_btn)

        elif status_str == "Running":
            pause_btn = QPushButton("Pause")
            pause_btn.setStyleSheet("background-color: #F59E0B; color: white; border: none; border-radius: 4px; padding: 5px 10px; font-size: 12px; font-weight: 600;")
            pause_btn.clicked.connect(self._handle_pause)
            actions_row.addWidget(pause_btn)

            stop_btn = QPushButton("Stop")
            stop_btn.setStyleSheet("background-color: #EF4444; color: white; border: none; border-radius: 4px; padding: 5px 10px; font-size: 12px; font-weight: 600;")
            stop_btn.clicked.connect(self._handle_stop)
            actions_row.addWidget(stop_btn)

        elif status_str == "Paused":
            resume_btn = QPushButton("Resume")
            resume_btn.setStyleSheet("background-color: #16A34A; color: white; border: none; border-radius: 4px; padding: 5px 10px; font-size: 12px; font-weight: 600;")
            resume_btn.clicked.connect(self._handle_resume)
            actions_row.addWidget(resume_btn)

            stop_btn = QPushButton("Stop")
            stop_btn.setStyleSheet("background-color: #EF4444; color: white; border: none; border-radius: 4px; padding: 5px 10px; font-size: 12px; font-weight: 600;")
            stop_btn.clicked.connect(self._handle_stop)
            actions_row.addWidget(stop_btn)

            edit_btn = QPushButton("Edit")
            edit_btn.setProperty("class", "btn-secondary")
            edit_btn.setStyleSheet("padding: 5px 10px; font-size: 12px;")
            edit_btn.clicked.connect(lambda: self.edit_requested.emit(self.campaign_id))
            actions_row.addWidget(edit_btn)

        elif status_str in ("Completed", "Stopped"):
            rec_btn = QPushButton("Recipients")
            rec_btn.setProperty("class", "btn-secondary")
            rec_btn.setStyleSheet("padding: 5px 10px; font-size: 12px;")
            rec_btn.clicked.connect(self._open_recipients_modal)
            actions_row.addWidget(rec_btn)

            dup_btn = QPushButton("Duplicate")
            dup_btn.setProperty("class", "btn-secondary")
            dup_btn.setStyleSheet("padding: 5px 10px; font-size: 12px;")
            dup_btn.clicked.connect(lambda: self.duplicate_requested.emit(self.campaign_id))
            actions_row.addWidget(dup_btn)

        # Recipients Button for Active/Running/Paused
        if status_str in ("Running", "Paused"):
            rec_btn = QPushButton("Recipients")
            rec_btn.setProperty("class", "btn-secondary")
            rec_btn.setStyleSheet("padding: 5px 10px; font-size: 12px;")
            rec_btn.clicked.connect(self._open_recipients_modal)
            actions_row.addWidget(rec_btn)

        actions_row.addStretch()

        del_btn = QPushButton("Delete")
        del_btn.setStyleSheet("color: #EF4444; border: none; background: transparent; font-size: 12px; font-weight: 600; padding: 4px;")
        del_btn.clicked.connect(lambda: self.delete_requested.emit(self.campaign_id))
        actions_row.addWidget(del_btn)

        layout.addLayout(actions_row)

    def _handle_start(self):
        is_valid, issues = CampaignExecutionService.validate_campaign_for_start(self.campaign_id)
        if not is_valid:
            QMessageBox.warning(self, "Validation Issues", "\n".join(issues))
            return
        success, msg = CampaignExecutionService.start_campaign(self.campaign_id)
        if success:
            self.action_completed.emit()
        else:
            QMessageBox.warning(self, "Could Not Start", msg)

    def _handle_pause(self):
        success, msg = CampaignExecutionService.pause_campaign(self.campaign_id)
        if success:
            self.action_completed.emit()
        else:
            QMessageBox.warning(self, "Error", msg)

    def _handle_resume(self):
        success, msg = CampaignExecutionService.resume_campaign(self.campaign_id)
        if success:
            self.action_completed.emit()
        else:
            QMessageBox.warning(self, "Error", msg)

    def _handle_stop(self):
        reply = QMessageBox.question(
            self,
            "Stop Campaign",
            "Are you sure you want to stop this campaign? All pending follow-ups and messages will be cancelled.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            success, msg = CampaignExecutionService.stop_campaign(self.campaign_id)
            if success:
                self.action_completed.emit()
            else:
                QMessageBox.warning(self, "Error", msg)

    def _open_recipients_modal(self):
        modal = CampaignLeadsStatusModal(self.campaign_id, self)
        modal.exec()
        self.action_completed.emit()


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
        subtitle = QLabel("Manage, monitor, and control your domain cold email campaigns")
        subtitle.setProperty("class", "page-subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_layout.addLayout(title_box)

        header_layout.addStretch()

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

        campaign_ids = [c.id for c in campaigns]
        metrics_batch = CampaignExecutionService.get_all_card_metrics_batch(campaign_ids)

        cols = 2
        for idx, camp in enumerate(campaigns):
            card = CampaignCard(camp, metrics=metrics_batch.get(camp.id))
            card.open_requested.connect(self.open_campaign_requested.emit)
            card.edit_requested.connect(self.edit_campaign_requested.emit)
            card.duplicate_requested.connect(self._handle_duplicate)
            card.delete_requested.connect(self._handle_delete)
            card.action_completed.connect(self.refresh_campaigns)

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
