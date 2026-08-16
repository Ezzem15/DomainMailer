"""New Campaign wizard page (Phase 2 full workflow)."""

from __future__ import annotations
from typing import Optional
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QFrame,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QStackedWidget,
    QSpacerItem,
    QSizePolicy,
    QMessageBox,
)
from domain_mailer.database.models import CampaignStatus, Lead
from domain_mailer.services.parser import normalize_domain, validate_price
from domain_mailer.services.campaign_service import CampaignService
from domain_mailer.ui.modals.add_lead_dialog import AddLeadDialog
from domain_mailer.ui.modals.paste_leads_dialog import PasteLeadsDialog
from domain_mailer.ui.modals.csv_import_dialog import CsvImportDialog

class StepIndicator(QFrame):
    def __init__(self, step_num: int, title: str, is_active: bool = False, is_completed: bool = False):
        super().__init__()
        self.step_num = step_num
        self.title = title
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        self.num_label = QLabel(str(step_num))
        self.title_label = QLabel(title)
        layout.addWidget(self.num_label)
        layout.addWidget(self.title_label)
        self.set_state(is_active, is_completed)

    def set_state(self, is_active: bool, is_completed: bool):
        if is_active:
            self.num_label.setStyleSheet(
                "background-color: #2563EB; color: white; border-radius: 12px; "
                "font-weight: 700; min-width: 24px; max-width: 24px; min-height: 24px; max-height: 24px; qproperty-alignment: AlignCenter;"
            )
            self.title_label.setStyleSheet("font-size: 13px; font-weight: 700; color: #2563EB;")
        elif is_completed:
            self.num_label.setStyleSheet(
                "background-color: #E2E8F0; color: #1E293B; border-radius: 12px; "
                "font-weight: 700; min-width: 24px; max-width: 24px; min-height: 24px; max-height: 24px; qproperty-alignment: AlignCenter;"
            )
            self.title_label.setStyleSheet("font-size: 13px; font-weight: 600; color: #1E293B;")
        else:
            self.num_label.setStyleSheet(
                "background-color: #F1F5F9; color: #94A3B8; border-radius: 12px; "
                "font-weight: 600; min-width: 24px; max-width: 24px; min-height: 24px; max-height: 24px; qproperty-alignment: AlignCenter;"
            )
            self.title_label.setStyleSheet("font-size: 13px; font-weight: 500; color: #94A3B8;")

class NewCampaignPage(QWidget):
    campaign_cancelled = Signal()
    campaign_saved = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_step = 1
        self.campaign_id: Optional[int] = None
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(24)

        # Page Header
        self.header_title = QLabel("New Campaign")
        self.header_title.setProperty("class", "page-title")
        self.header_subtitle = QLabel("Set up your domain name and outreach parameters")
        self.header_subtitle.setProperty("class", "page-subtitle")
        layout.addWidget(self.header_title)
        layout.addWidget(self.header_subtitle)

        # Progress Steps Container
        steps_container = QFrame()
        steps_container.setProperty("class", "card")
        steps_layout = QHBoxLayout(steps_container)
        steps_layout.setContentsMargins(16, 12, 16, 12)
        steps_layout.setSpacing(8)

        self.step_indicators = [
            StepIndicator(1, "Domain", is_active=True),
            StepIndicator(2, "Leads", is_active=False),
            StepIndicator(3, "Emails", is_active=False),
            StepIndicator(4, "Send", is_active=False),
        ]
        for idx, sw in enumerate(self.step_indicators):
            steps_layout.addWidget(sw)
            if idx < len(self.step_indicators) - 1:
                sep = QLabel("→")
                sep.setStyleSheet("color: #CBD5E1; font-weight: bold;")
                steps_layout.addWidget(sep)

        layout.addWidget(steps_container)

        # Step Stack Container
        self.step_stack = QStackedWidget()

        # Step 1: Domain
        self.step1_widget = self._create_step1_widget()
        # Step 2: Leads
        self.step2_widget = self._create_step2_widget()
        # Step 3: Emails (Placeholder)
        self.step3_widget = self._create_step3_widget()
        # Step 4: Send (Placeholder)
        self.step4_widget = self._create_step4_widget()

        self.step_stack.addWidget(self.step1_widget)
        self.step_stack.addWidget(self.step2_widget)
        self.step_stack.addWidget(self.step3_widget)
        self.step_stack.addWidget(self.step4_widget)

        layout.addWidget(self.step_stack)
        layout.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Minimum, QSizePolicy.Expanding))

    def _create_step1_widget(self) -> QWidget:
        card = QFrame()
        card.setProperty("class", "card")
        form_layout = QVBoxLayout(card)
        form_layout.setContentsMargins(32, 32, 32, 32)
        form_layout.setSpacing(16)

        title = QLabel("Step 1 of 4: Domain Details")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        form_layout.addWidget(title)

        desc = QLabel("Enter the domain name you are offering and your target asking price.")
        desc.setStyleSheet("font-size: 13px; color: #64748B; margin-top: -8px; margin-bottom: 8px;")
        form_layout.addWidget(desc)

        # Domain input
        domain_label = QLabel("Domain Name")
        domain_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.domain_input = QLineEdit()
        self.domain_input.setPlaceholderText("exampledomain.com")
        self.domain_input.setMinimumHeight(44)
        form_layout.addWidget(domain_label)
        form_layout.addWidget(self.domain_input)

        self.domain_error = QLabel("")
        self.domain_error.setStyleSheet("color: #EF4444; font-size: 12px;")
        self.domain_error.hide()
        form_layout.addWidget(self.domain_error)

        # Price input
        price_label = QLabel("Asking Price (USD)")
        price_label.setStyleSheet("font-weight: 600; color: #334155; margin-top: 8px;")
        form_layout.addWidget(price_label)

        price_row = QHBoxLayout()
        usd_prefix = QLabel("$")
        usd_prefix.setStyleSheet("font-size: 18px; font-weight: 700; color: #475569; padding-right: 4px;")
        price_row.addWidget(usd_prefix)

        self.price_input = QLineEdit()
        self.price_input.setPlaceholderText("499")
        self.price_input.setMinimumHeight(44)
        price_row.addWidget(self.price_input)
        form_layout.addLayout(price_row)

        self.price_error = QLabel("")
        self.price_error.setStyleSheet("color: #EF4444; font-size: 12px;")
        self.price_error.hide()
        form_layout.addWidget(self.price_error)

        # Navigation buttons
        btn_row = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setProperty("class", "btn-secondary")
        cancel_btn.clicked.connect(self.campaign_cancelled.emit)
        btn_row.addWidget(cancel_btn)

        btn_row.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        self.step1_next_btn = QPushButton("Continue to Leads →")
        self.step1_next_btn.setProperty("class", "btn-primary")
        self.step1_next_btn.clicked.connect(self._handle_step1_continue)
        btn_row.addWidget(self.step1_next_btn)

        form_layout.addSpacing(16)
        form_layout.addLayout(btn_row)
        return card

    def _create_step2_widget(self) -> QWidget:
        card = QFrame()
        card.setProperty("class", "card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(16)

        header_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Step 2 of 4: Campaign Leads")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        desc = QLabel("Add prospective buyer leads for this domain.")
        desc.setStyleSheet("font-size: 13px; color: #64748B;")
        title_box.addWidget(title)
        title_box.addWidget(desc)
        header_row.addLayout(title_box)
        header_row.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        # 3 Lead Action Buttons
        paste_btn = QPushButton("Paste Leads")
        paste_btn.setProperty("class", "btn-secondary")
        paste_btn.clicked.connect(self._open_paste_leads_modal)
        header_row.addWidget(paste_btn)

        add_btn = QPushButton("+ Add One Lead")
        add_btn.setProperty("class", "btn-secondary")
        add_btn.clicked.connect(self._open_add_lead_modal)
        header_row.addWidget(add_btn)

        csv_btn = QPushButton("Import CSV")
        csv_btn.setProperty("class", "btn-secondary")
        csv_btn.clicked.connect(self._open_csv_import_modal)
        header_row.addWidget(csv_btn)

        layout.addLayout(header_row)

        # Notification banner for lead operations
        self.lead_notice = QLabel("")
        self.lead_notice.setStyleSheet("padding: 8px 12px; background-color: #EFF6FF; color: #1D4ED8; border-radius: 6px; font-size: 13px; font-weight: 500;")
        self.lead_notice.hide()
        layout.addWidget(self.lead_notice)

        # Table
        self.leads_table = QTableWidget()
        self.leads_table.setColumnCount(4)
        self.leads_table.setHorizontalHeaderLabels(["Name", "Email", "Company", "Actions"])
        self.leads_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.leads_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.leads_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.leads_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.leads_table.setColumnWidth(3, 100)
        self.leads_table.setMinimumHeight(240)
        layout.addWidget(self.leads_table)

        # Bottom stats & nav
        bottom_row = QHBoxLayout()
        self.lead_count_label = QLabel("0 leads")
        self.lead_count_label.setStyleSheet("font-weight: 600; color: #475569; font-size: 13px;")
        bottom_row.addWidget(self.lead_count_label)

        bottom_row.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        back_btn = QPushButton("← Back to Domain")
        back_btn.setProperty("class", "btn-secondary")
        back_btn.clicked.connect(lambda: self.go_to_step(1))
        bottom_row.addWidget(back_btn)

        next_btn = QPushButton("Continue to Emails →")
        next_btn.setProperty("class", "btn-primary")
        next_btn.clicked.connect(lambda: self.go_to_step(3))
        bottom_row.addWidget(next_btn)

        layout.addLayout(bottom_row)
        return card

    def _create_step3_widget(self) -> QWidget:
        card = QFrame()
        card.setProperty("class", "card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(16)

        title = QLabel("Step 3 of 4: Generate Emails")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        layout.addWidget(title)

        desc = QLabel("Your email sequence will be generated here.")
        desc.setStyleSheet("font-size: 14px; color: #475569; margin-top: -8px;")
        layout.addWidget(desc)

        ai_btn_row = QHBoxLayout()
        ai_btn = QPushButton("✨ Generate with AI")
        ai_btn.setEnabled(False)
        ai_btn.setStyleSheet("background-color: #E2E8F0; color: #94A3B8; border: none; padding: 10px 20px; border-radius: 8px; font-weight: 600;")
        ai_btn_row.addWidget(ai_btn)

        helper_text = QLabel("Available in the next phase")
        helper_text.setStyleSheet("font-size: 12px; color: #94A3B8; font-style: italic; margin-left: 8px;")
        ai_btn_row.addWidget(helper_text)
        ai_btn_row.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))
        layout.addLayout(ai_btn_row)

        # 5 Empty sequence cards
        sequence_names = [
            "Initial Email",
            "Follow-up 1",
            "Follow-up 2",
            "Follow-up 3",
            "Follow-up 4",
        ]
        seq_container = QVBoxLayout()
        seq_container.setSpacing(10)
        for name in sequence_names:
            seq_frame = QFrame()
            seq_frame.setStyleSheet("background-color: #F8FAFC; border: 1px dashed #CBD5E1; border-radius: 8px; padding: 12px;")
            seq_layout = QHBoxLayout(seq_frame)
            seq_layout.setContentsMargins(12, 8, 12, 8)
            seq_title = QLabel(name)
            seq_title.setStyleSheet("font-weight: 600; color: #64748B; font-size: 13px;")
            seq_status = QLabel("Pending generation")
            seq_status.setStyleSheet("color: #94A3B8; font-size: 12px;")
            seq_layout.addWidget(seq_title)
            seq_layout.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))
            seq_layout.addWidget(seq_status)
            seq_container.addWidget(seq_frame)

        layout.addLayout(seq_container)

        # Nav row
        btn_row = QHBoxLayout()
        back_btn = QPushButton("← Back to Leads")
        back_btn.setProperty("class", "btn-secondary")
        back_btn.clicked.connect(lambda: self.go_to_step(2))
        btn_row.addWidget(back_btn)

        btn_row.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        next_btn = QPushButton("Continue to Send →")
        next_btn.setProperty("class", "btn-primary")
        next_btn.clicked.connect(lambda: self.go_to_step(4))
        btn_row.addWidget(next_btn)

        layout.addLayout(btn_row)
        return card

    def _create_step4_widget(self) -> QWidget:
        card = QFrame()
        card.setProperty("class", "card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(20)

        title = QLabel("Step 4 of 4: Send Settings")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        layout.addWidget(title)

        desc = QLabel("Configure your delivery schedule and sending limits.")
        desc.setStyleSheet("font-size: 13px; color: #64748B; margin-top: -12px;")
        layout.addWidget(desc)

        # Future placeholder controls
        form_box = QVBoxLayout()
        form_box.setSpacing(12)

        fields = [
            ("From Account", "Default SMTP Account (configured in settings)"),
            ("Daily Sending Limit", "50 emails / day"),
            ("Delay Between Emails", "90 - 150 seconds (anti-spam randomization)"),
            ("Schedule", "Start immediately upon generation"),
        ]
        for f_label, f_val in fields:
            row = QHBoxLayout()
            lbl = QLabel(f_label)
            lbl.setStyleSheet("font-weight: 600; color: #334155; min-width: 160px;")
            val = QLabel(f_val)
            val.setStyleSheet("color: #64748B; font-size: 13px;")
            row.addWidget(lbl)
            row.addWidget(val)
            row.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))
            form_box.addLayout(row)

        layout.addLayout(form_box)

        # Start button
        start_btn = QPushButton("Start Campaign")
        start_btn.setEnabled(False)
        start_btn.setStyleSheet("background-color: #E2E8F0; color: #94A3B8; border: none; padding: 12px 24px; border-radius: 8px; font-weight: 700; font-size: 14px;")
        layout.addWidget(start_btn, alignment=Qt.AlignLeft)

        helper = QLabel("Configure email generation and sending in the next phases.")
        helper.setStyleSheet("font-size: 12px; color: #94A3B8; font-style: italic;")
        layout.addWidget(helper)

        # Nav row
        btn_row = QHBoxLayout()
        back_btn = QPushButton("← Back to Emails")
        back_btn.setProperty("class", "btn-secondary")
        back_btn.clicked.connect(lambda: self.go_to_step(3))
        btn_row.addWidget(back_btn)

        btn_row.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        done_btn = QPushButton("Return to Campaigns")
        done_btn.setProperty("class", "btn-secondary")
        done_btn.clicked.connect(self.campaign_cancelled.emit)
        btn_row.addWidget(done_btn)

        layout.addLayout(btn_row)
        return card

    def _handle_step1_continue(self):
        domain = self.domain_input.text().strip()
        price_str = self.price_input.text().strip()

        norm_domain = normalize_domain(domain)
        if not norm_domain:
            self.domain_error.setText("Please enter a domain name.")
            self.domain_error.show()
            return
        self.domain_error.hide()

        is_valid, price_val, err = validate_price(price_str)
        if not is_valid or price_val is None:
            self.price_error.setText(err or "Please enter a valid positive asking price.")
            self.price_error.show()
            return
        self.price_error.hide()

        # Save or update campaign in SQLite
        if self.campaign_id:
            CampaignService.update_campaign(
                self.campaign_id,
                domain_name=norm_domain,
                asking_price=price_val,
                current_step=2,
            )
        else:
            camp = CampaignService.create_campaign(
                domain_name=norm_domain,
                asking_price=price_val,
                status=CampaignStatus.DRAFT,
                current_step=2,
            )
            self.campaign_id = camp.id

        self.campaign_saved.emit(self.campaign_id)
        self.go_to_step(2)

    def go_to_step(self, step_num: int):
        self.current_step = step_num
        self.step_stack.setCurrentIndex(step_num - 1)

        # Update step indicator styles
        for idx, ind in enumerate(self.step_indicators, start=1):
            ind.set_state(is_active=(idx == step_num), is_completed=(idx < step_num))

        if step_num == 2 and self.campaign_id:
            self.refresh_campaign_leads()

    def refresh_campaign_leads(self):
        if not self.campaign_id:
            return
        leads = CampaignService.get_campaign_leads(self.campaign_id)
        self.leads_table.setRowCount(len(leads))
        for row, lead in enumerate(leads):
            self.leads_table.setItem(row, 0, QTableWidgetItem(lead.full_name or "—"))
            self.leads_table.setItem(row, 1, QTableWidgetItem(lead.email))
            self.leads_table.setItem(row, 2, QTableWidgetItem(lead.company or "—"))

            remove_btn = QPushButton("Remove")
            remove_btn.setStyleSheet("color: #EF4444; font-size: 12px; font-weight: 600; border: none; background: transparent;")
            remove_btn.clicked.connect(lambda _, lid=lead.id: self._remove_lead(lid))
            self.leads_table.setCellWidget(row, 3, remove_btn)

        self.lead_count_label.setText(f"{len(leads)} leads")

    def _remove_lead(self, lead_id: int):
        if not self.campaign_id:
            return
        CampaignService.remove_lead_from_campaign(self.campaign_id, lead_id)
        self.refresh_campaign_leads()

    def _open_paste_leads_modal(self):
        if not self.campaign_id:
            return
        dialog = PasteLeadsDialog(self)
        if dialog.exec():
            text = dialog.get_text()
            res = CampaignService.paste_leads_to_campaign(self.campaign_id, text)
            msg = f"{res['added']} leads added"
            if res.get("skipped_duplicates", 0) > 0:
                msg += f", {res['skipped_duplicates']} duplicates skipped"
            if res.get("error_count", 0) > 0:
                msg += f", {res['error_count']} rows could not be added"
            self.lead_notice.setText(msg)
            self.lead_notice.show()
            self.refresh_campaign_leads()

    def _open_add_lead_modal(self):
        if not self.campaign_id:
            return
        dialog = AddLeadDialog(self)
        if dialog.exec():
            data = dialog.get_lead_data()
            try:
                CampaignService.add_one_lead_to_campaign(
                    self.campaign_id,
                    email=data["email"],
                    first_name=data.get("first_name", ""),
                    last_name=data.get("last_name", ""),
                    company=data.get("company", ""),
                )
                self.lead_notice.setText(f"Lead {data['email']} added to campaign")
                self.lead_notice.show()
                self.refresh_campaign_leads()
            except Exception as e:
                self.lead_notice.setText(str(e))
                self.lead_notice.show()

    def _open_csv_import_modal(self):
        if not self.campaign_id:
            return
        dialog = CsvImportDialog(self)
        if dialog.exec():
            csv_text = dialog.get_csv_content()
            mapping = dialog.get_column_mapping()
            res = CampaignService.import_csv_leads_to_campaign(self.campaign_id, csv_text, mapping)
            msg = f"{res['added']} leads imported"
            if res.get("skipped_duplicates", 0) > 0:
                msg += f", {res['skipped_duplicates']} duplicates skipped"
            if res.get("error_count", 0) > 0:
                msg += f", {res['error_count']} rows had issues"
            self.lead_notice.setText(msg)
            self.lead_notice.show()
            self.refresh_campaign_leads()

    def load_campaign(self, campaign_id: int):
        """Load an existing campaign for editing."""
        self.campaign_id = campaign_id
        camp = CampaignService.get_campaign(campaign_id)
        if not camp:
            return
        self.header_title.setText(f"Edit Campaign: {camp.domain_name}")
        self.domain_input.setText(camp.domain_name)
        self.price_input.setText(str(camp.asking_price))
        self.go_to_step(camp.current_step or 1)

    def reset_form(self):
        self.campaign_id = None
        self.header_title.setText("New Campaign")
        self.domain_input.clear()
        self.price_input.clear()
        self.domain_error.hide()
        self.price_error.hide()
        self.lead_notice.hide()
        self.leads_table.setRowCount(0)
        self.lead_count_label.setText("0 leads")
        self.go_to_step(1)

