"""New Campaign wizard page with full Step 3 AI Sequence Generation, A/B Testing, Spin Text, and persistence."""

from __future__ import annotations
from typing import Optional, Any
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
    QScrollArea,
    QComboBox,
    QCheckBox,
    QPlainTextEdit,
    QSpinBox,
    QButtonGroup,
    QRadioButton,
    QDateTimeEdit,
)
from domain_mailer.database.models import CampaignStatus, Lead
from domain_mailer.services.parser import normalize_domain, validate_price
from domain_mailer.services.campaign_service import CampaignService
from domain_mailer.services.settings_service import SettingsService
from domain_mailer.services.spin_service import SpinService
from domain_mailer.services.email_account_service import EmailAccountService
from domain_mailer.services.email_rotation_service import EmailRotationService
from domain_mailer.services.campaign_execution_service import CampaignExecutionService
from domain_mailer.ui.modals.add_lead_dialog import AddLeadDialog
from domain_mailer.ui.modals.paste_leads_dialog import PasteLeadsDialog
from domain_mailer.ui.modals.csv_import_dialog import CsvImportDialog
from domain_mailer.ui.widgets.email_step_card import EmailStepCard
from domain_mailer.ui.workers.ai_worker import FullSequenceWorker, SingleStepWorker, VariantGeneratorWorker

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
        self.ai_worker: Optional[FullSequenceWorker] = None
        self.single_worker: Optional[SingleStepWorker] = None
        self.variant_worker: Optional[VariantGeneratorWorker] = None
        self.email_cards: list[EmailStepCard] = []

        # Advanced options state
        self._selected_adv_step: int = 1
        self._selected_variant_key: str = "A"
        self._active_variants: dict[str, dict[str, Any]] = {
            "A": {"subject": "", "body": "", "allocation_percent": 50},
            "B": {"subject": "", "body": "", "allocation_percent": 50},
        }
        self._custom_allocation_enabled: bool = False
        self._adv_block_signals: bool = False

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(24)

        # Page Header
        self.header_title = QLabel("New Campaign")
        self.header_title.setProperty("class", "page-title")
        self.header_subtitle = QLabel("Set up your domain name, leads, and AI email outreach")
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
                divider = QLabel("›")
                divider.setStyleSheet("color: #CBD5E1; font-size: 18px; font-weight: 700;")
                steps_layout.addWidget(divider)

        layout.addWidget(steps_container)

        # Multi-step content stack
        self.step_stack = QStackedWidget()
        self.step1_widget = self._create_step1_widget()
        self.step2_widget = self._create_step2_widget()
        self.step3_widget = self._create_step3_widget()
        self.step4_widget = self._create_step4_widget()

        self.step_stack.addWidget(self.step1_widget)
        self.step_stack.addWidget(self.step2_widget)
        self.step_stack.addWidget(self.step3_widget)
        self.step_stack.addWidget(self.step4_widget)

        layout.addWidget(self.step_stack)

    # -------------------------------------------------------------------------
    # Step 1: Domain & Pricing
    # -------------------------------------------------------------------------
    def _create_step1_widget(self) -> QWidget:
        card = QFrame()
        card.setProperty("class", "card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(24)

        title = QLabel("Step 1 of 4: Domain & Pricing")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        layout.addWidget(title)

        form_layout = QVBoxLayout()
        form_layout.setSpacing(18)

        # Domain input
        domain_box = QVBoxLayout()
        domain_box.setSpacing(6)
        domain_lbl = QLabel("Domain Name for Sale")
        domain_lbl.setStyleSheet("font-weight: 600; color: #334155; font-size: 13px;")
        self.domain_input = QLineEdit()
        self.domain_input.setPlaceholderText("example.com or brandventure.ai")
        self.domain_error = QLabel("")
        self.domain_error.setStyleSheet("color: #EF4444; font-size: 12px;")
        self.domain_error.hide()
        domain_box.addWidget(domain_lbl)
        domain_box.addWidget(self.domain_input)
        domain_box.addWidget(self.domain_error)
        form_layout.addLayout(domain_box)

        # Price input
        price_box = QVBoxLayout()
        price_box.setSpacing(6)
        price_lbl = QLabel("Asking Price (USD)")
        price_lbl.setStyleSheet("font-weight: 600; color: #334155; font-size: 13px;")
        self.price_input = QLineEdit()
        self.price_input.setPlaceholderText("499")
        self.price_error = QLabel("")
        self.price_error.setStyleSheet("color: #EF4444; font-size: 12px;")
        self.price_error.hide()
        price_box.addWidget(price_lbl)
        price_box.addWidget(self.price_input)
        price_box.addWidget(self.price_error)
        form_layout.addLayout(price_box)

        layout.addLayout(form_layout)

        # Nav row
        btn_row = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setProperty("class", "btn-secondary")
        cancel_btn.clicked.connect(self.campaign_cancelled.emit)
        btn_row.addWidget(cancel_btn)

        btn_row.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        continue_btn = QPushButton("Continue to Leads →")
        continue_btn.setProperty("class", "btn-primary")
        continue_btn.clicked.connect(self._handle_step1_continue)
        btn_row.addWidget(continue_btn)

        layout.addLayout(btn_row)
        return card

    # -------------------------------------------------------------------------
    # Step 2: Leads Selection
    # -------------------------------------------------------------------------
    def _create_step2_widget(self) -> QWidget:
        card = QFrame()
        card.setProperty("class", "card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(20)

        header_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Step 2 of 4: Campaign Leads")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        desc = QLabel("Add prospective buyer contacts to this campaign.")
        desc.setStyleSheet("font-size: 13px; color: #64748B;")
        title_box.addWidget(title)
        title_box.addWidget(desc)
        header_row.addLayout(title_box)

        header_row.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        # Add leads action buttons
        paste_btn = QPushButton("Paste Leads")
        paste_btn.setProperty("class", "btn-secondary")
        paste_btn.clicked.connect(self._open_paste_leads_modal)
        header_row.addWidget(paste_btn)

        add_one_btn = QPushButton("+ Add One Lead")
        add_one_btn.setProperty("class", "btn-secondary")
        add_one_btn.clicked.connect(self._open_add_lead_modal)
        header_row.addWidget(add_one_btn)

        csv_btn = QPushButton("Import CSV")
        csv_btn.setProperty("class", "btn-secondary")
        csv_btn.clicked.connect(self._open_csv_import_modal)
        header_row.addWidget(csv_btn)

        layout.addLayout(header_row)

        self.lead_notice = QLabel("")
        self.lead_notice.setStyleSheet("background-color: #EFF6FF; color: #1E40AF; padding: 10px 14px; border-radius: 6px; font-size: 13px; font-weight: 500;")
        self.lead_notice.hide()
        layout.addWidget(self.lead_notice)

        # Leads Table
        self.leads_table = QTableWidget()
        self.leads_table.setColumnCount(4)
        self.leads_table.setHorizontalHeaderLabels(["Name", "Email", "Company", "Actions"])
        self.leads_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.leads_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.leads_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.leads_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.leads_table.setColumnWidth(3, 80)
        self.leads_table.setAlternatingRowColors(True)
        self.leads_table.verticalHeader().setVisible(False)
        self.leads_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.leads_table.setStyleSheet("border: 1px solid #E2E8F0; border-radius: 8px;")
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

    # -------------------------------------------------------------------------
    # Step 3: Emails Sequence Generation (Phase 3 Full Feature)
    # -------------------------------------------------------------------------
    def _create_step3_widget(self) -> QWidget:
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)

        card = QFrame()
        card.setProperty("class", "card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(20)

        # Step 3 Header
        title = QLabel("Step 3 of 4: Generate Emails")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        layout.addWidget(title)

        desc = QLabel("Generate, edit, and schedule your 5-email cold outreach sequence.")
        desc.setStyleSheet("font-size: 14px; color: #475569; margin-top: -10px;")
        layout.addWidget(desc)

        # Action Toolbar
        action_bar = QHBoxLayout()
        action_bar.setSpacing(12)

        self.generate_btn = QPushButton("✨ Generate with AI")
        self.generate_btn.setProperty("class", "btn-primary")
        self.generate_btn.setMinimumHeight(38)
        self.generate_btn.clicked.connect(self._handle_generate_all)
        action_bar.addWidget(self.generate_btn)

        self.regen_all_btn = QPushButton("↺ Regenerate All")
        self.regen_all_btn.setProperty("class", "btn-secondary")
        self.regen_all_btn.setMinimumHeight(38)
        self.regen_all_btn.clicked.connect(self._handle_generate_all)
        action_bar.addWidget(self.regen_all_btn)

        action_bar.addStretch()

        # Preview Lead Selector
        preview_lbl = QLabel("Preview Lead:")
        preview_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569;")
        action_bar.addWidget(preview_lbl)

        self.preview_lead_combo = QComboBox()
        self.preview_lead_combo.addItem("None (Template Variables)")
        self.preview_lead_combo.setMinimumWidth(180)
        self.preview_lead_combo.currentIndexChanged.connect(self._on_preview_lead_changed)
        action_bar.addWidget(self.preview_lead_combo)

        layout.addLayout(action_bar)

        # Status / Feedback Banner
        self.generation_status_label = QLabel("")
        self.generation_status_label.setStyleSheet("font-size: 13px; font-weight: 500; padding: 8px 12px; border-radius: 6px;")
        self.generation_status_label.hide()
        layout.addWidget(self.generation_status_label)

        # Collapsible Accordion: Optional Verified Data
        self.verified_data_container = self._create_verified_data_section()
        layout.addWidget(self.verified_data_container)

        # 5 Email Step Cards Container
        self.cards_container = QVBoxLayout()
        self.cards_container.setSpacing(14)

        self.email_cards = []
        for step_num in range(1, 6):
            card_widget = EmailStepCard(step_num, self)
            card_widget.step_changed.connect(self._handle_step_card_changed)
            card_widget.regenerate_requested.connect(self._handle_regenerate_single_step)
            self.email_cards.append(card_widget)
            self.cards_container.addWidget(card_widget)

        layout.addLayout(self.cards_container)

        # Collapsible Accordion: Advanced Options Placeholder (Phase 4)
        self.advanced_options_container = self._create_advanced_options_section()
        layout.addWidget(self.advanced_options_container)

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

        scroll_area.setWidget(card)
        return scroll_area

    def _create_verified_data_section(self) -> QFrame:
        """Create collapsed optional verified data accordion."""
        container = QFrame()
        container.setStyleSheet("background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px;")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(8)

        toggle_row = QHBoxLayout()
        title = QLabel("Optional Verified Data (Search Volume, CPC, Past Sales)")
        title.setStyleSheet("font-size: 13px; font-weight: 600; color: #334155;")
        toggle_row.addWidget(title)
        toggle_row.addStretch()

        self.vdata_toggle_btn = QPushButton("Show Fields ▼")
        self.vdata_toggle_btn.setStyleSheet("border: none; background: transparent; color: #2563EB; font-size: 12px; font-weight: 600;")
        self.vdata_toggle_btn.clicked.connect(self._toggle_verified_data)
        toggle_row.addWidget(self.vdata_toggle_btn)
        layout.addLayout(toggle_row)

        # Content fields (default hidden)
        self.vdata_fields_widget = QWidget()
        f_layout = QVBoxLayout(self.vdata_fields_widget)
        f_layout.setContentsMargins(0, 6, 0, 0)
        f_layout.setSpacing(10)

        help_lbl = QLabel("If left blank, AI will strictly omit these metrics to prevent inaccurate claims.")
        help_lbl.setStyleSheet("font-size: 12px; color: #64748B; font-style: italic;")
        f_layout.addWidget(help_lbl)

        row1 = QHBoxLayout()
        self.v_search_volume = QLineEdit()
        self.v_search_volume.setPlaceholderText("Monthly Search Volume (e.g., 15,000/mo)")
        self.v_cpc = QLineEdit()
        self.v_cpc.setPlaceholderText("CPC (e.g., $4.20)")
        row1.addWidget(self.v_search_volume)
        row1.addWidget(self.v_cpc)
        f_layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.v_comparable_sales = QLineEdit()
        self.v_comparable_sales.setPlaceholderText("Comparable Sales (e.g., brandhub.com sold for $18,000)")
        self.v_redirect_examples = QLineEdit()
        self.v_redirect_examples.setPlaceholderText("Redirect Examples (e.g., campaign landing page)")
        row2.addWidget(self.v_comparable_sales)
        row2.addWidget(self.v_redirect_examples)
        f_layout.addLayout(row2)

        self.vdata_fields_widget.hide()
        layout.addWidget(self.vdata_fields_widget)
        return container

    def _toggle_verified_data(self):
        is_hidden = self.vdata_fields_widget.isHidden()
        self.vdata_fields_widget.setVisible(is_hidden)
        self.vdata_toggle_btn.setText("Hide Fields ▲" if is_hidden else "Show Fields ▼")

    def _create_advanced_options_section(self) -> QFrame:
        """Create collapsible advanced options section for A/B Testing and Spin Text."""
        container = QFrame()
        container.setStyleSheet("background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px;")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(16, 12, 16, 16)
        layout.setSpacing(12)

        # Header Row (Always visible)
        toggle_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Advanced Options (A/B Testing & Spin Text)")
        title.setStyleSheet("font-size: 14px; font-weight: 700; color: #1E293B;")
        subtitle = QLabel("Configure per-email variant testing and spintax wording variations.")
        subtitle.setStyleSheet("font-size: 12px; color: #64748B;")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        toggle_row.addLayout(title_box)
        toggle_row.addStretch()

        self.adv_toggle_btn = QPushButton("Show Advanced Options ▼")
        self.adv_toggle_btn.setStyleSheet("""
            QPushButton {
                background-color: #EFF6FF;
                color: #2563EB;
                border: 1px solid #BFDBFE;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #DBEAFE;
            }
        """)
        self.adv_toggle_btn.clicked.connect(self._toggle_advanced_options)
        toggle_row.addWidget(self.adv_toggle_btn)
        layout.addLayout(toggle_row)

        # Expandable Container (Collapsed by default)
        self.adv_fields_widget = QWidget()
        adv_layout = QVBoxLayout(self.adv_fields_widget)
        adv_layout.setContentsMargins(0, 8, 0, 0)
        adv_layout.setSpacing(16)

        # Step Selector Bar
        step_sel_row = QHBoxLayout()
        step_sel_lbl = QLabel("Configure Step:")
        step_sel_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #334155;")
        step_sel_row.addWidget(step_sel_lbl)

        self.adv_step_combo = QComboBox()
        self.adv_step_combo.addItem("Step 1: Initial Email", 1)
        self.adv_step_combo.addItem("Step 2: Follow-up 1", 2)
        self.adv_step_combo.addItem("Step 3: Follow-up 2", 3)
        self.adv_step_combo.addItem("Step 4: Follow-up 3", 4)
        self.adv_step_combo.addItem("Step 5: Follow-up 4 / Final", 5)
        self.adv_step_combo.setMinimumWidth(220)
        self.adv_step_combo.currentIndexChanged.connect(self._on_adv_step_changed)
        step_sel_row.addWidget(self.adv_step_combo)
        step_sel_row.addStretch()
        adv_layout.addLayout(step_sel_row)

        # -------------------------------------------------------------
        # Sub-card 1: A/B Testing
        # -------------------------------------------------------------
        ab_card = QFrame()
        ab_card.setStyleSheet("background-color: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 14px;")
        ab_card_layout = QVBoxLayout(ab_card)
        ab_card_layout.setSpacing(12)

        ab_header = QHBoxLayout()
        ab_title_box = QVBoxLayout()
        ab_title = QLabel("A/B Testing")
        ab_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #0F172A;")
        ab_desc = QLabel("Test different subjects or messages with portions of your campaign audience.")
        ab_desc.setStyleSheet("font-size: 12px; color: #64748B;")
        ab_title_box.addWidget(ab_title)
        ab_title_box.addWidget(ab_desc)
        ab_header.addLayout(ab_title_box)
        ab_header.addStretch()

        self.ab_enable_cb = QCheckBox("Enable A/B Testing for this Step")
        self.ab_enable_cb.setStyleSheet("font-size: 13px; font-weight: 600; color: #2563EB;")
        self.ab_enable_cb.toggled.connect(self._on_ab_toggle_changed)
        ab_header.addWidget(self.ab_enable_cb)
        ab_card_layout.addLayout(ab_header)

        # A/B Controls (Shown only when A/B is enabled)
        self.ab_controls_widget = QWidget()
        ab_inner = QVBoxLayout(self.ab_controls_widget)
        ab_inner.setContentsMargins(0, 6, 0, 0)
        ab_inner.setSpacing(14)

        # Mode Selector
        mode_row = QHBoxLayout()
        mode_lbl = QLabel("Testing Mode:")
        mode_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569; min-width: 90px;")
        mode_row.addWidget(mode_lbl)

        self.ab_mode_combo = QComboBox()
        self.ab_mode_combo.addItem("Subject Only", "Subject Only")
        self.ab_mode_combo.addItem("Body Only", "Body Only")
        self.ab_mode_combo.addItem("Subject + Body", "Subject + Body")
        self.ab_mode_combo.currentIndexChanged.connect(self._on_ab_mode_changed)
        mode_row.addWidget(self.ab_mode_combo)

        mode_row.addStretch()

        self.gen_variants_ai_btn = QPushButton("✨ Generate Variants with AI")
        self.gen_variants_ai_btn.setStyleSheet("""
            QPushButton {
                background-color: #7C3AED;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #6D28D9;
            }
            QPushButton:disabled {
                background-color: #DDD6FE;
                color: #8B5CF6;
            }
        """)
        self.gen_variants_ai_btn.clicked.connect(self._handle_generate_variants_ai)
        mode_row.addWidget(self.gen_variants_ai_btn)
        ab_inner.addLayout(mode_row)

        # Variant Tabs Row
        tabs_row = QHBoxLayout()
        tabs_lbl = QLabel("Variants:")
        tabs_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569; min-width: 90px;")
        tabs_row.addWidget(tabs_lbl)

        self.variant_btn_group = QButtonGroup(self)
        self.variant_btn_group.setExclusive(True)

        self.variant_tab_btns: dict[str, QPushButton] = {}
        for vk in ["A", "B", "C", "D"]:
            btn = QPushButton(f"Variant {vk}")
            btn.setCheckable(True)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #F1F5F9;
                    color: #475569;
                    border: 1px solid #CBD5E1;
                    border-radius: 6px;
                    padding: 5px 12px;
                    font-size: 12px;
                    font-weight: 600;
                }
                QPushButton:checked {
                    background-color: #2563EB;
                    color: #FFFFFF;
                    border-color: #2563EB;
                }
                QPushButton:hover:!checked {
                    background-color: #E2E8F0;
                }
            """)
            btn.clicked.connect(lambda _, k=vk: self._select_variant(k))
            self.variant_btn_group.addButton(btn)
            self.variant_tab_btns[vk] = btn
            tabs_row.addWidget(btn)

        self.variant_tab_btns["A"].setChecked(True)

        self.add_variant_btn = QPushButton("+ Add Variant")
        self.add_variant_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #2563EB;
                border: 1px dashed #93C5FD;
                border-radius: 6px;
                padding: 5px 10px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #EFF6FF;
            }
        """)
        self.add_variant_btn.clicked.connect(self._add_variant)
        tabs_row.addWidget(self.add_variant_btn)

        tabs_row.addStretch()

        self.remove_variant_btn = QPushButton("✕ Remove Variant")
        self.remove_variant_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #DC2626;
                border: 1px solid #FECACA;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #FEE2E2;
            }
            QPushButton:disabled {
                color: #CBD5E1;
                border-color: #F1F5F9;
            }
        """)
        self.remove_variant_btn.clicked.connect(self._remove_variant)
        tabs_row.addWidget(self.remove_variant_btn)
        ab_inner.addLayout(tabs_row)

        # Active Variant Editor Box
        self.var_editor_box = QFrame()
        self.var_editor_box.setStyleSheet("background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 6px; padding: 12px;")
        var_editor_layout = QVBoxLayout(self.var_editor_box)
        var_editor_layout.setSpacing(8)

        self.var_editor_header = QLabel("Editing Variant A (Default)")
        self.var_editor_header.setStyleSheet("font-size: 13px; font-weight: 700; color: #1E293B;")
        var_editor_layout.addWidget(self.var_editor_header)

        # Variant Subject Row
        self.var_subject_label = QLabel("Subject Line:")
        self.var_subject_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569;")
        var_editor_layout.addWidget(self.var_subject_label)

        self.var_subject_input = QLineEdit()
        self.var_subject_input.setPlaceholderText("Enter variant subject line...")
        self.var_subject_input.textChanged.connect(self._on_variant_field_edited)
        var_editor_layout.addWidget(self.var_subject_input)

        # Variant Body Row
        self.var_body_label = QLabel("Email Body:")
        self.var_body_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569;")
        var_editor_layout.addWidget(self.var_body_label)

        self.var_body_edit = QPlainTextEdit()
        self.var_body_edit.setPlaceholderText("Enter variant email message...")
        self.var_body_edit.setMinimumHeight(110)
        self.var_body_edit.textChanged.connect(self._on_variant_field_edited)
        var_editor_layout.addWidget(self.var_body_edit)

        ab_inner.addWidget(self.var_editor_box)

        # Allocation Settings Row
        alloc_box = QFrame()
        alloc_box.setStyleSheet("background-color: #F1F5F9; border-radius: 6px; padding: 10px 12px;")
        alloc_layout = QVBoxLayout(alloc_box)
        alloc_layout.setSpacing(6)

        alloc_top_row = QHBoxLayout()
        alloc_title = QLabel("Audience Allocation:")
        alloc_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #334155;")
        alloc_top_row.addWidget(alloc_title)

        self.custom_alloc_cb = QCheckBox("Custom Allocation")
        self.custom_alloc_cb.setStyleSheet("font-size: 12px; color: #475569;")
        self.custom_alloc_cb.toggled.connect(self._on_custom_allocation_toggled)
        alloc_top_row.addWidget(self.custom_alloc_cb)

        alloc_top_row.addStretch()

        self.alloc_status_lbl = QLabel("Allocation: 50% / 50% (100% Total)")
        self.alloc_status_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #16A34A;")
        alloc_top_row.addWidget(self.alloc_status_lbl)
        alloc_layout.addLayout(alloc_top_row)

        # Dynamic Spinboxes row for allocations
        self.alloc_spinboxes_row = QHBoxLayout()
        self.alloc_spinboxes_row.setSpacing(12)

        self.alloc_spins: dict[str, QSpinBox] = {}
        for vk in ["A", "B", "C", "D"]:
            s_box = QFrame()
            s_box_l = QHBoxLayout(s_box)
            s_box_l.setContentsMargins(0, 0, 0, 0)
            s_box_l.setSpacing(4)
            s_lbl = QLabel(f"Var {vk}:")
            s_lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #475569;")
            spin = QSpinBox()
            spin.setRange(1, 100)
            spin.setValue(50)
            spin.setSuffix("%")
            spin.setEnabled(False)
            spin.valueChanged.connect(self._on_allocation_spin_changed)
            s_box_l.addWidget(s_lbl)
            s_box_l.addWidget(spin)
            self.alloc_spins[vk] = spin
            self.alloc_spinboxes_row.addWidget(s_box)

        self.alloc_spinboxes_row.addStretch()
        alloc_layout.addLayout(self.alloc_spinboxes_row)
        ab_inner.addWidget(alloc_box)

        self.ab_controls_widget.hide()
        ab_card_layout.addWidget(self.ab_controls_widget)
        adv_layout.addWidget(ab_card)

        # -------------------------------------------------------------
        # Sub-card 2: Spin Text
        # -------------------------------------------------------------
        spin_card = QFrame()
        spin_card.setStyleSheet("background-color: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 14px;")
        spin_card_layout = QVBoxLayout(spin_card)
        spin_card_layout.setSpacing(12)

        spin_header = QHBoxLayout()
        spin_title_box = QVBoxLayout()
        spin_title = QLabel("Spin Text")
        spin_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #0F172A;")
        spin_desc = QLabel("Create controlled wording variations in subjects and email text.")
        spin_desc.setStyleSheet("font-size: 12px; color: #64748B;")
        spin_title_box.addWidget(spin_title)
        spin_title_box.addWidget(spin_desc)
        spin_header.addLayout(spin_title_box)
        spin_header.addStretch()

        self.spin_enable_cb = QCheckBox("Enable Spin Text for this Step")
        self.spin_enable_cb.setStyleSheet("font-size: 13px; font-weight: 600; color: #059669;")
        self.spin_enable_cb.toggled.connect(self._on_spin_toggle_changed)
        spin_header.addWidget(self.spin_enable_cb)
        spin_card_layout.addLayout(spin_header)

        # Spin Controls (Shown only when Spin Text is enabled)
        self.spin_controls_widget = QWidget()
        spin_inner = QVBoxLayout(self.spin_controls_widget)
        spin_inner.setContentsMargins(0, 6, 0, 0)
        spin_inner.setSpacing(10)

        guide_frame = QFrame()
        guide_frame.setStyleSheet("background-color: #F0FDF4; border: 1px solid #BBF7D0; border-radius: 6px; padding: 10px;")
        g_layout = QVBoxLayout(guide_frame)
        g_layout.setSpacing(4)

        g_title = QLabel("Spin Text Syntax Guide:")
        g_title.setStyleSheet("font-size: 12px; font-weight: 700; color: #166534;")
        g_text = QLabel(
            "Use {{option1|option2|option3}} inside your subject line or email body.\n"
            "DomainMailer resolves variations dynamically for each recipient while keeping standard variables like {{domain}} and {{first_name}} intact."
        )
        g_text.setStyleSheet("font-size: 12px; color: #15803D;")
        g_layout.addWidget(g_title)
        g_layout.addWidget(g_text)
        spin_inner.addWidget(guide_frame)

        preview_act_row = QHBoxLayout()
        self.preview_spin_btn = QPushButton("🎲 Preview Variations")
        self.preview_spin_btn.setStyleSheet("""
            QPushButton {
                background-color: #059669;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #047857;
            }
        """)
        self.preview_spin_btn.clicked.connect(self._handle_preview_spin)
        preview_act_row.addWidget(self.preview_spin_btn)

        self.spin_error_lbl = QLabel("")
        self.spin_error_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #DC2626;")
        self.spin_error_lbl.hide()
        preview_act_row.addWidget(self.spin_error_lbl)
        preview_act_row.addStretch()
        spin_inner.addLayout(preview_act_row)

        # 3 Preview Cards Layout
        self.spin_previews_container = QWidget()
        sp_layout = QVBoxLayout(self.spin_previews_container)
        sp_layout.setContentsMargins(0, 4, 0, 0)
        sp_layout.setSpacing(8)

        self.spin_preview_cards: list[QFrame] = []
        for p_idx in range(1, 4):
            p_card = QFrame()
            p_card.setStyleSheet("background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 6px; padding: 10px;")
            p_c_l = QVBoxLayout(p_card)
            p_c_l.setSpacing(4)
            p_header = QLabel(f"Variation Preview {p_idx}")
            p_header.setStyleSheet("font-size: 11px; font-weight: 700; color: #64748B;")
            p_subj = QLabel("Subject: —")
            p_subj.setStyleSheet("font-size: 12px; font-weight: 600; color: #1E293B;")
            p_body = QLabel("Body: —")
            p_body.setStyleSheet("font-size: 12px; color: #475569;")
            p_body.setWordWrap(True)
            p_c_l.addWidget(p_header)
            p_c_l.addWidget(p_subj)
            p_c_l.addWidget(p_body)
            p_card._subj_lbl = p_subj
            p_card._body_lbl = p_body
            self.spin_preview_cards.append(p_card)
            sp_layout.addWidget(p_card)

        spin_inner.addWidget(self.spin_previews_container)

        self.spin_controls_widget.hide()
        spin_card_layout.addWidget(self.spin_controls_widget)
        adv_layout.addWidget(spin_card)

        self.adv_fields_widget.hide()
        layout.addWidget(self.adv_fields_widget)
        return container

    def _toggle_advanced_options(self):
        is_hidden = self.adv_fields_widget.isHidden()
        self.adv_fields_widget.setVisible(is_hidden)
        self.adv_toggle_btn.setText("Hide Advanced Options ▲" if is_hidden else "Show Advanced Options ▼")
        if is_hidden:
            self._load_adv_state_for_step(self._selected_adv_step)

    # -------------------------------------------------------------------------
    # Advanced Options Logic & Event Handlers
    # -------------------------------------------------------------------------
    def _on_adv_step_changed(self):
        step_num = self.adv_step_combo.currentData()
        if step_num and step_num != self._selected_adv_step:
            self._save_current_adv_state()
            self._selected_adv_step = step_num
            self._load_adv_state_for_step(step_num)

    def _load_adv_state_for_step(self, step_number: int):
        """Load A/B and Spin state from database/step card into Advanced Options UI."""
        if not (1 <= step_number <= len(self.email_cards)):
            return

        self._adv_block_signals = True
        try:
            card = self.email_cards[step_number - 1]
            step_data = card.get_step_data()

            # Load A/B Testing state
            ab_enabled = bool(step_data.get("ab_testing_enabled", False))
            self.ab_enable_cb.setChecked(ab_enabled)
            self.ab_controls_widget.setVisible(ab_enabled)

            ab_mode = step_data.get("ab_test_mode", "Subject Only") or "Subject Only"
            m_idx = self.ab_mode_combo.findText(ab_mode)
            if m_idx != -1:
                self.ab_mode_combo.setCurrentIndex(m_idx)

            # Load variants from database if available, else initialize default A & B
            variants_list = []
            if self.campaign_id:
                # Find step DB id
                steps = CampaignService.get_campaign_steps(self.campaign_id)
                for s in steps:
                    if s.step_number == step_number:
                        db_variants = CampaignService.get_step_variants(s.id)
                        if db_variants:
                            variants_list = [v.to_dict() for v in db_variants]
                        break

            if not variants_list:
                variants_list = [
                    {"variant_key": "A", "subject": step_data.get("subject", ""), "body": step_data.get("body", ""), "allocation_percent": 50},
                    {"variant_key": "B", "subject": "", "body": "", "allocation_percent": 50},
                ]

            self._active_variants = {}
            for v in variants_list:
                vk = v.get("variant_key", "A")
                self._active_variants[vk] = {
                    "subject": v.get("subject", ""),
                    "body": v.get("body", ""),
                    "allocation_percent": int(v.get("allocation_percent", 50)),
                }

            # If Variant A is empty, inherit from step card
            if not self._active_variants.get("A", {}).get("subject") and step_data.get("subject"):
                self._active_variants["A"]["subject"] = step_data.get("subject", "")
            if not self._active_variants.get("A", {}).get("body") and step_data.get("body"):
                self._active_variants["A"]["body"] = step_data.get("body", "")

            # Ensure at least A and B exist
            if "A" not in self._active_variants:
                self._active_variants["A"] = {"subject": step_data.get("subject", ""), "body": step_data.get("body", ""), "allocation_percent": 50}
            if "B" not in self._active_variants:
                self._active_variants["B"] = {"subject": "", "body": "", "allocation_percent": 50}

            self._update_variant_tabs_visibility()
            self._select_variant("A")
            self._update_allocations_display()

            # Load Spin Text state
            spin_enabled = bool(step_data.get("spin_text_enabled", False))
            self.spin_enable_cb.setChecked(spin_enabled)
            self.spin_controls_widget.setVisible(spin_enabled)
            self._handle_preview_spin()
        finally:
            self._adv_block_signals = False

    def _update_variant_tabs_visibility(self):
        """Show or hide variant tab buttons based on active keys."""
        for vk, btn in self.variant_tab_btns.items():
            is_active = vk in self._active_variants
            btn.setVisible(is_active)
            self.alloc_spins[vk].parent().setVisible(is_active)

        can_add = len(self._active_variants) < 4
        self.add_variant_btn.setVisible(can_add)

    def _select_variant(self, variant_key: str):
        """Switch active variant in editor."""
        if variant_key not in self._active_variants:
            variant_key = "A"

        self._selected_variant_key = variant_key
        btn = self.variant_tab_btns.get(variant_key)
        if btn:
            btn.setChecked(True)

        self._adv_block_signals = True
        try:
            self.var_editor_header.setText(f"Editing Variant {variant_key}" + (" (Default)" if variant_key == "A" else ""))
            v_data = self._active_variants.get(variant_key, {})
            self.var_subject_input.setText(v_data.get("subject", ""))
            self.var_body_edit.setPlainText(v_data.get("body", ""))

            # Disable delete on Variant A or if only 2 variants remain
            self.remove_variant_btn.setEnabled(variant_key != "A" and len(self._active_variants) > 2)

            mode = self.ab_mode_combo.currentText()
            card = self.email_cards[self._selected_adv_step - 1]
            step_subj = card.subject_input.text()
            step_body = card.body_edit.toPlainText()

            if mode == "Subject Only":
                self.var_subject_input.setEnabled(True)
                self.var_body_edit.setEnabled(False)
                if variant_key != "A":
                    self.var_body_edit.setPlainText(step_body or "[Inherited from Step Body]")
            elif mode == "Body Only":
                self.var_subject_input.setEnabled(False)
                self.var_body_edit.setEnabled(True)
                if variant_key != "A":
                    self.var_subject_input.setText(step_subj or "[Inherited from Step Subject]")
            else:
                self.var_subject_input.setEnabled(True)
                self.var_body_edit.setEnabled(True)
        finally:
            self._adv_block_signals = False

    def _add_variant(self):
        """Add next variant (C or D)."""
        available = ["A", "B", "C", "D"]
        for k in available:
            if k not in self._active_variants:
                self._active_variants[k] = {"subject": "", "body": "", "allocation_percent": 0}
                self._redistribute_equal_allocations()
                self._update_variant_tabs_visibility()
                self._select_variant(k)
                self._save_current_adv_state()
                break

    def _remove_variant(self):
        """Remove currently selected variant (if not A and count > 2)."""
        vk = self._selected_variant_key
        if vk == "A" or len(self._active_variants) <= 2:
            return

        if vk in self._active_variants:
            del self._active_variants[vk]
            self._redistribute_equal_allocations()
            self._update_variant_tabs_visibility()
            self._select_variant("A")
            self._save_current_adv_state()

    def _on_variant_field_edited(self):
        if self._adv_block_signals:
            return
        vk = self._selected_variant_key
        if vk in self._active_variants:
            self._active_variants[vk]["subject"] = self.var_subject_input.text()
            self._active_variants[vk]["body"] = self.var_body_edit.toPlainText()

            # If editing Variant A, sync directly to the email step card
            if vk == "A" and 1 <= self._selected_adv_step <= len(self.email_cards):
                card = self.email_cards[self._selected_adv_step - 1]
                card.subject_input.setText(self.var_subject_input.text())
                card.body_edit.setPlainText(self.var_body_edit.toPlainText())

            self._save_current_adv_state()

    def _on_ab_toggle_changed(self, enabled: bool):
        self.ab_controls_widget.setVisible(enabled)
        if 1 <= self._selected_adv_step <= len(self.email_cards):
            card = self.email_cards[self._selected_adv_step - 1]
            card.set_ab_badge(enabled)
        self._save_current_adv_state()

    def _on_ab_mode_changed(self):
        self._select_variant(self._selected_variant_key)
        self._save_current_adv_state()

    def _on_custom_allocation_toggled(self, checked: bool):
        self._custom_allocation_enabled = checked
        for spin in self.alloc_spins.values():
            spin.setEnabled(checked)
        if not checked:
            self._redistribute_equal_allocations()
            self._update_allocations_display()
            self._save_current_adv_state()

    def _redistribute_equal_allocations(self):
        count = len(self._active_variants)
        if count == 0:
            return
        base = 100 // count
        remainder = 100 % count
        keys = sorted(list(self._active_variants.keys()))
        for idx, k in enumerate(keys):
            alloc = base + (1 if idx < remainder else 0)
            self._active_variants[k]["allocation_percent"] = alloc
            if k in self.alloc_spins:
                self.alloc_spins[k].blockSignals(True)
                self.alloc_spins[k].setValue(alloc)
                self.alloc_spins[k].blockSignals(False)

    def _on_allocation_spin_changed(self):
        if self._adv_block_signals:
            return
        for vk, spin in self.alloc_spins.items():
            if vk in self._active_variants:
                self._active_variants[vk]["allocation_percent"] = spin.value()
        self._update_allocations_display()
        self._save_current_adv_state()

    def _update_allocations_display(self):
        total = sum(v.get("allocation_percent", 0) for v in self._active_variants.values())
        keys = sorted(list(self._active_variants.keys()))
        parts = [f"{self._active_variants[k]['allocation_percent']}%" for k in keys]
        summary_str = " / ".join(parts)

        for k in keys:
            if k in self.alloc_spins:
                self.alloc_spins[k].blockSignals(True)
                self.alloc_spins[k].setValue(self._active_variants[k]["allocation_percent"])
                self.alloc_spins[k].blockSignals(False)

        if total == 100:
            self.alloc_status_lbl.setText(f"Allocation: {summary_str} (100% Total ✓)")
            self.alloc_status_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #16A34A;")
        else:
            self.alloc_status_lbl.setText(f"Allocation: {total}% total. Variant allocation must total 100%.")
            self.alloc_status_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #DC2626;")

    def _on_spin_toggle_changed(self, enabled: bool):
        self.spin_controls_widget.setVisible(enabled)
        if 1 <= self._selected_adv_step <= len(self.email_cards):
            card = self.email_cards[self._selected_adv_step - 1]
            card.set_spin_badge(enabled)
        self._save_current_adv_state()
        if enabled:
            self._handle_preview_spin()

    def _handle_preview_spin(self):
        """Generate 3 dynamic variations locally from the current step's text."""
        if not (1 <= self._selected_adv_step <= len(self.email_cards)):
            return

        card = self.email_cards[self._selected_adv_step - 1]
        subj = card.subject_input.text()
        body = card.body_edit.toPlainText()

        # Validate syntax
        is_valid_subj, err_s = SpinService.validate_syntax(subj)
        is_valid_body, err_b = SpinService.validate_syntax(body)

        if not is_valid_subj or not is_valid_body:
            self.spin_error_lbl.setText("Check the Spin Text syntax.")
            self.spin_error_lbl.show()
        else:
            self.spin_error_lbl.hide()

        # Generate preview variations
        subj_previews = SpinService.generate_previews(subj, count=3, base_seed=11)
        body_previews = SpinService.generate_previews(body, count=3, base_seed=23)

        for idx, p_card in enumerate(self.spin_preview_cards):
            s_text = subj_previews[idx] if idx < len(subj_previews) else (subj or "—")
            b_text = body_previews[idx] if idx < len(body_previews) else (body or "—")
            p_card._subj_lbl.setText(f"Subject: {s_text}")
            p_card._body_lbl.setText(f"Body: {b_text}")

    def _handle_generate_variants_ai(self):
        """Trigger background worker to generate alternate variants B/C/D."""
        if not self.campaign_id or not (1 <= self._selected_adv_step <= len(self.email_cards)):
            return

        camp = CampaignService.get_campaign(self.campaign_id)
        if not camp:
            return

        ai_settings = SettingsService.get_ai_settings()
        prompts = SettingsService.get_prompts()

        if not ai_settings.get("api_key") or not ai_settings.get("base_url"):
            QMessageBox.warning(
                self,
                "AI Settings Required",
                "Please configure your AI Base URL and API Key in Settings → AI.",
            )
            return

        card = self.email_cards[self._selected_adv_step - 1]
        card_data = card.get_step_data()

        self.gen_variants_ai_btn.setEnabled(False)
        self.gen_variants_ai_btn.setText("Generating Variants...")

        verified_data = self._get_verified_data_dict()
        mode = self.ab_mode_combo.currentText()
        count = len(self._active_variants)

        self.variant_worker = VariantGeneratorWorker(
            base_url=ai_settings["base_url"],
            api_key=ai_settings["api_key"],
            model=ai_settings["model"],
            domain=camp.domain_name,
            price=camp.asking_price,
            step_number=self._selected_adv_step,
            original_subject=card_data.get("subject", ""),
            original_body=card_data.get("body", ""),
            test_mode=mode,
            variant_count=count,
            master_prompt=prompts["domain_sales_prompt"],
            verified_data=verified_data,
        )
        self.variant_worker.finished.connect(self._on_variants_generated_ai)
        self.variant_worker.error.connect(self._on_variants_generated_ai_error)
        self.variant_worker.start()

    def _on_variants_generated_ai(self, step_number: int, gen_variants: list):
        self.gen_variants_ai_btn.setEnabled(True)
        self.gen_variants_ai_btn.setText("✨ Generate Variants with AI")

        if step_number == self._selected_adv_step:
            for gv in gen_variants:
                vk = gv.get("variant_key")
                if vk and vk in self._active_variants:
                    self._active_variants[vk]["subject"] = gv.get("subject", "")
                    self._active_variants[vk]["body"] = gv.get("body", "")

            self._select_variant(self._selected_variant_key)
            self._save_current_adv_state()
            self.generation_status_label.setText(f"✓ A/B Variants for Step {step_number} generated successfully.")
            self.generation_status_label.setStyleSheet("background-color: #DCFCE7; color: #15803D; padding: 8px 12px; border-radius: 6px; font-weight: 600;")
            self.generation_status_label.show()

    def _on_variants_generated_ai_error(self, step_number: int, err_msg: str):
        self.gen_variants_ai_btn.setEnabled(True)
        self.gen_variants_ai_btn.setText("✨ Generate Variants with AI")
        friendly_msg = f"Could not generate variants for Step {step_number}: {err_msg}."
        QMessageBox.warning(self, "Variant Generation Failed", friendly_msg)

    def _save_current_adv_state(self):
        """Save current step's A/B and Spin options into step card and database."""
        if not self.campaign_id or not (1 <= self._selected_adv_step <= len(self.email_cards)):
            return

        step_num = self._selected_adv_step
        card = self.email_cards[step_num - 1]
        card._ab_testing_enabled = self.ab_enable_cb.isChecked()
        card._ab_test_mode = self.ab_mode_combo.currentText()
        card._spin_text_enabled = self.spin_enable_cb.isChecked()
        card._variants_data = [
            {"variant_key": k, "subject": v["subject"], "body": v["body"], "allocation_percent": v["allocation_percent"]}
            for k, v in self._active_variants.items()
        ]

        # Sync to database
        steps = CampaignService.get_campaign_steps(self.campaign_id)
        step_id = None
        for s in steps:
            if s.step_number == step_num:
                step_id = s.id
                break

        if step_id:
            try:
                CampaignService.save_step_variants(
                    step_id=step_id,
                    variants_data=card._variants_data,
                    ab_testing_enabled=card._ab_testing_enabled,
                    ab_test_mode=card._ab_test_mode,
                    spin_text_enabled=card._spin_text_enabled,
                )
            except Exception:
                pass

        card.set_ab_badge(card._ab_testing_enabled)
        card.set_spin_badge(card._spin_text_enabled)

    # -------------------------------------------------------------------------
    # Step 4: Review & Sending Settings
    # -------------------------------------------------------------------------
    def _create_step4_widget(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 32)
        layout.setSpacing(20)

        # Title & Subtitle
        header_box = QVBoxLayout()
        header_box.setSpacing(4)
        title = QLabel("Step 4 of 4: Review & Sending Settings")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #0F172A;")
        desc = QLabel("Configure delivery limits, rotation strategies, and review preflight checks before launch.")
        desc.setStyleSheet("font-size: 13px; color: #64748B;")
        header_box.addWidget(title)
        header_box.addWidget(desc)
        layout.addLayout(header_box)

        # 1. Campaign Summary Card
        summary_card = QFrame()
        summary_card.setStyleSheet("background-color: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 18px;")
        summary_layout = QVBoxLayout(summary_card)
        summary_layout.setSpacing(12)

        sum_title = QLabel("Campaign Summary")
        sum_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #1E293B;")
        summary_layout.addWidget(sum_title)

        sum_grid = QHBoxLayout()
        self.sum_domain_lbl = QLabel("Domain: —")
        self.sum_domain_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #2563EB;")
        self.sum_price_lbl = QLabel("Asking Price: —")
        self.sum_price_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #16A34A;")
        self.sum_leads_lbl = QLabel("Recipients: 0 leads")
        self.sum_leads_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #475569;")
        self.sum_steps_lbl = QLabel("Sequence: 5 steps")
        self.sum_steps_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #475569;")

        sum_grid.addWidget(self.sum_domain_lbl)
        sum_grid.addWidget(self.sum_price_lbl)
        sum_grid.addWidget(self.sum_leads_lbl)
        sum_grid.addWidget(self.sum_steps_lbl)
        summary_layout.addLayout(sum_grid)
        layout.addWidget(summary_card)

        # 2. Sending Settings Form Card
        settings_card = QFrame()
        settings_card.setStyleSheet("background-color: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 18px;")
        settings_layout = QVBoxLayout(settings_card)
        settings_layout.setSpacing(16)

        set_title = QLabel("Sending & Delivery Configuration")
        set_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #1E293B;")
        settings_layout.addWidget(set_title)

        # Rotation Strategy Toggle
        strat_row = QHBoxLayout()
        strat_lbl = QLabel("Sending Mode:")
        strat_lbl.setStyleSheet("font-weight: 600; color: #334155; min-width: 140px;")
        self.mode_single_rb = QRadioButton("Single Primary Account")
        self.mode_rot_rb = QRadioButton("Multi-Inbox Rotation")
        self.mode_single_rb.setChecked(True)
        self.mode_single_rb.toggled.connect(self._on_send_mode_toggled)

        strat_row.addWidget(strat_lbl)
        strat_row.addWidget(self.mode_single_rb)
        strat_row.addWidget(self.mode_rot_rb)
        strat_row.addStretch()
        settings_layout.addLayout(strat_row)

        # Single Account Selector
        self.single_acc_widget = QWidget()
        single_acc_layout = QHBoxLayout(self.single_acc_widget)
        single_acc_layout.setContentsMargins(0, 0, 0, 0)
        acc_lbl = QLabel("Sending Account:")
        acc_lbl.setStyleSheet("font-weight: 600; color: #334155; min-width: 140px;")
        self.single_acc_combo = QComboBox()
        self.single_acc_combo.setMinimumWidth(320)
        self.single_acc_combo.currentIndexChanged.connect(self._on_sending_settings_changed)
        single_acc_layout.addWidget(acc_lbl)
        single_acc_layout.addWidget(self.single_acc_combo)
        single_acc_layout.addStretch()
        settings_layout.addWidget(self.single_acc_widget)

        # Rotation Settings Box (Collapsible)
        self.rot_widget = QWidget()
        rot_layout = QVBoxLayout(self.rot_widget)
        rot_layout.setContentsMargins(0, 0, 0, 0)
        rot_layout.setSpacing(10)

        rot_strat_row = QHBoxLayout()
        rot_strat_lbl = QLabel("Rotation Strategy:")
        rot_strat_lbl.setStyleSheet("font-weight: 600; color: #334155; min-width: 140px;")
        self.rot_strat_combo = QComboBox()
        self.rot_strat_combo.addItem("Round Robin (Equal alternating)", "RoundRobin")
        self.rot_strat_combo.addItem("Weighted (Proportional distribution)", "Weighted")
        self.rot_strat_combo.currentIndexChanged.connect(self._on_sending_settings_changed)
        rot_strat_row.addWidget(rot_strat_lbl)
        rot_strat_row.addWidget(self.rot_strat_combo)
        rot_strat_row.addStretch()
        rot_layout.addLayout(rot_strat_row)

        self.rot_info_lbl = QLabel("Rotation will cycle through all active sender accounts configured in Settings.")
        self.rot_info_lbl.setStyleSheet("font-size: 12px; color: #64748B; font-style: italic;")
        rot_layout.addWidget(self.rot_info_lbl)

        self.rot_widget.hide()
        settings_layout.addWidget(self.rot_widget)

        # Daily Sending Limit
        limit_row = QHBoxLayout()
        limit_lbl = QLabel("Daily Limit:")
        limit_lbl.setStyleSheet("font-weight: 600; color: #334155; min-width: 140px;")
        self.daily_limit_spin = QSpinBox()
        self.daily_limit_spin.setRange(1, 2000)
        self.daily_limit_spin.setValue(50)
        self.daily_limit_spin.setSuffix(" emails / day")
        self.daily_limit_spin.setMinimumWidth(160)
        self.daily_limit_spin.valueChanged.connect(self._on_sending_settings_changed)
        limit_row.addWidget(limit_lbl)
        limit_row.addWidget(self.daily_limit_spin)
        limit_row.addStretch()
        settings_layout.addLayout(limit_row)

        # Delay Between Emails
        delay_row = QHBoxLayout()
        delay_lbl = QLabel("Delay Between Sends:")
        delay_lbl.setStyleSheet("font-weight: 600; color: #334155; min-width: 140px;")
        self.send_delay_spin = QSpinBox()
        self.send_delay_spin.setRange(0, 3600)
        self.send_delay_spin.setValue(30)
        self.send_delay_unit = QComboBox()
        self.send_delay_unit.addItems(["Seconds", "Minutes"])
        self.send_delay_spin.valueChanged.connect(self._on_sending_settings_changed)
        self.send_delay_unit.currentIndexChanged.connect(self._on_sending_settings_changed)
        delay_row.addWidget(delay_lbl)
        delay_row.addWidget(self.send_delay_spin)
        delay_row.addWidget(self.send_delay_unit)
        delay_row.addStretch()
        settings_layout.addLayout(delay_row)

        # Start Schedule Mode
        start_row = QHBoxLayout()
        start_lbl = QLabel("Launch Mode:")
        start_lbl.setStyleSheet("font-weight: 600; color: #334155; min-width: 140px;")
        self.start_mode_combo = QComboBox()
        self.start_mode_combo.addItem("Start Immediately", "Immediate")
        self.start_mode_combo.addItem("Schedule for Later", "Schedule")
        self.start_mode_combo.currentIndexChanged.connect(self._on_start_mode_changed)
        start_row.addWidget(start_lbl)
        start_row.addWidget(self.start_mode_combo)
        start_row.addStretch()
        settings_layout.addLayout(start_row)

        # Scheduled DateTime Picker (default hidden)
        self.sched_dt_widget = QWidget()
        sched_dt_layout = QHBoxLayout(self.sched_dt_widget)
        sched_dt_layout.setContentsMargins(0, 0, 0, 0)
        sched_lbl = QLabel("Launch Date & Time:")
        sched_lbl.setStyleSheet("font-weight: 600; color: #334155; min-width: 140px;")
        self.sched_dt_edit = QDateTimeEdit()
        self.sched_dt_edit.setDateTime(datetime.now() + timedelta(hours=1))
        self.sched_dt_edit.setCalendarPopup(True)
        self.sched_dt_edit.dateTimeChanged.connect(self._on_sending_settings_changed)
        sched_dt_layout.addWidget(sched_lbl)
        sched_dt_layout.addWidget(self.sched_dt_edit)
        sched_dt_layout.addStretch()
        self.sched_dt_widget.hide()
        settings_layout.addWidget(self.sched_dt_widget)

        layout.addWidget(settings_card)

        # 3. Preflight Checklist Card
        self.preflight_card = QFrame()
        self.preflight_card.setStyleSheet("background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 18px;")
        pf_layout = QVBoxLayout(self.preflight_card)
        pf_layout.setSpacing(10)

        self.pf_title = QLabel("Preflight Verification")
        self.pf_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #1E293B;")
        pf_layout.addWidget(self.pf_title)

        self.pf_status_box = QVBoxLayout()
        self.pf_status_box.setSpacing(6)
        pf_layout.addLayout(self.pf_status_box)

        layout.addWidget(self.preflight_card)

        # 4. Actions Row
        actions_card = QFrame()
        actions_card.setStyleSheet("background-color: transparent;")
        act_layout = QHBoxLayout(actions_card)
        act_layout.setContentsMargins(0, 8, 0, 0)
        act_layout.setSpacing(12)

        back_btn = QPushButton("← Back to Emails")
        back_btn.setProperty("class", "btn-secondary")
        back_btn.clicked.connect(lambda: self.go_to_step(3))
        act_layout.addWidget(back_btn)

        act_layout.addStretch()

        save_draft_btn = QPushButton("Save as Draft")
        save_draft_btn.setProperty("class", "btn-secondary")
        save_draft_btn.clicked.connect(self._handle_save_draft)
        act_layout.addWidget(save_draft_btn)

        self.start_campaign_btn = QPushButton("🚀 Start Campaign")
        self.start_campaign_btn.setStyleSheet("""
            QPushButton {
                background-color: #16A34A;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 10px 24px;
                font-size: 14px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #15803D;
            }
            QPushButton:disabled {
                background-color: #CBD5E1;
                color: #94A3B8;
            }
        """)
        self.start_campaign_btn.clicked.connect(self._handle_start_campaign)
        act_layout.addWidget(self.start_campaign_btn)

        layout.addWidget(actions_card)

        scroll.setWidget(container)
        return scroll

    def _on_send_mode_toggled(self, is_single: bool):
        self.single_acc_widget.setVisible(is_single)
        self.rot_widget.setVisible(not is_single)
        self._on_sending_settings_changed()

    def _on_start_mode_changed(self):
        is_sched = (self.start_mode_combo.currentData() == "Schedule")
        self.sched_dt_widget.setVisible(is_sched)
        self._on_sending_settings_changed()

    def _on_sending_settings_changed(self):
        self._save_step4_data()
        self._run_step4_preflight()

    def _load_step4_data(self):
        """Load summary and sending settings into Step 4 UI."""
        if not self.campaign_id:
            return

        camp = CampaignService.get_campaign(self.campaign_id)
        if not camp:
            return

        leads = CampaignService.get_campaign_leads(self.campaign_id)
        self.sum_domain_lbl.setText(f"Domain: {camp.domain_name}")
        self.sum_price_lbl.setText(f"Asking Price: ${camp.asking_price:,}")
        self.sum_leads_lbl.setText(f"Recipients: {len(leads)} leads")
        self.sum_steps_lbl.setText("Sequence: 5 steps")

        # Populate email accounts dropdown
        accounts = EmailAccountService.list_accounts()
        self.single_acc_combo.blockSignals(True)
        self.single_acc_combo.clear()
        for acc in accounts:
            status_tag = "" if acc.is_enabled else " (Disabled)"
            self.single_acc_combo.addItem(f"{acc.account_name} <{acc.email_address}>{status_tag}", acc.id)
        self.single_acc_combo.blockSignals(False)

        # Load sending settings
        settings = CampaignService.ensure_default_sending_settings(self.campaign_id)
        if settings:
            self.mode_single_rb.blockSignals(True)
            self.mode_rot_rb.blockSignals(True)
            if settings.rotation_enabled:
                self.mode_rot_rb.setChecked(True)
                self.single_acc_widget.hide()
                self.rot_widget.show()
            else:
                self.mode_single_rb.setChecked(True)
                self.single_acc_widget.show()
                self.rot_widget.hide()
            self.mode_single_rb.blockSignals(False)
            self.mode_rot_rb.blockSignals(False)

            if settings.primary_email_account_id:
                idx = self.single_acc_combo.findData(settings.primary_email_account_id)
                if idx >= 0:
                    self.single_acc_combo.setCurrentIndex(idx)

            self.daily_limit_spin.setValue(settings.daily_limit or 50)
            self.send_delay_spin.setValue(settings.delay_value or 30)
            unit_idx = self.send_delay_unit.findText(settings.delay_unit or "Seconds")
            if unit_idx >= 0:
                self.send_delay_unit.setCurrentIndex(unit_idx)

            strat_idx = self.rot_strat_combo.findData(settings.rotation_strategy or "RoundRobin")
            if strat_idx >= 0:
                self.rot_strat_combo.setCurrentIndex(strat_idx)

            mode_idx = self.start_mode_combo.findData(settings.start_mode or "Immediate")
            if mode_idx >= 0:
                self.start_mode_combo.setCurrentIndex(mode_idx)
            self.sched_dt_widget.setVisible(settings.start_mode == "Schedule")

            if settings.scheduled_datetime:
                self.sched_dt_edit.setDateTime(settings.scheduled_datetime)

        self._run_step4_preflight()

    def _save_step4_data(self):
        """Persist sending settings to database."""
        if not self.campaign_id:
            return

        rot_enabled = self.mode_rot_rb.isChecked()
        primary_acc_id = self.single_acc_combo.currentData() if not rot_enabled else None
        rot_strat = self.rot_strat_combo.currentData()
        daily_limit = self.daily_limit_spin.value()
        delay_val = self.send_delay_spin.value()
        delay_unit = self.send_delay_unit.currentText()
        start_mode = self.start_mode_combo.currentData()
        sched_dt = self.sched_dt_edit.dateTime().toPython() if start_mode == "Schedule" else None

        # If rotation enabled, populate active accounts
        rot_accounts_data = None
        if rot_enabled:
            active_accs = [a for a in EmailAccountService.list_accounts() if a.is_enabled]
            rot_accounts_data = [{"email_account_id": a.id, "weight": 10} for a in active_accs]

        CampaignService.save_sending_settings(
            campaign_id=self.campaign_id,
            primary_email_account_id=primary_acc_id,
            rotation_enabled=rot_enabled,
            rotation_strategy=rot_strat,
            daily_limit=daily_limit,
            delay_value=delay_val,
            delay_unit=delay_unit,
            start_mode=start_mode,
            scheduled_datetime=sched_dt,
            rotation_accounts_data=rot_accounts_data,
        )

    def _run_step4_preflight(self):
        """Validate preflight requirements and update UI checklist."""
        if not self.campaign_id:
            return

        is_valid, issues = CampaignExecutionService.validate_campaign_for_start(self.campaign_id)

        # Clear old checklist items
        while self.pf_status_box.count() > 0:
            item = self.pf_status_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if is_valid:
            self.preflight_card.setStyleSheet("background-color: #F0FDF4; border: 1px solid #BBF7D0; border-radius: 8px; padding: 18px;")
            self.pf_title.setText("✓ Preflight Verification Passed — Ready to Launch")
            self.pf_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #15803D;")

            ok_lbl = QLabel("All requirements are fulfilled: domain name, leads, email sequence, spin text syntax, and sender configurations are verified.")
            ok_lbl.setStyleSheet("font-size: 13px; color: #166534;")
            ok_lbl.setWordWrap(True)
            self.pf_status_box.addWidget(ok_lbl)
            self.start_campaign_btn.setEnabled(True)
        else:
            self.preflight_card.setStyleSheet("background-color: #FEF2F2; border: 1px solid #FECACA; border-radius: 8px; padding: 18px;")
            self.pf_title.setText("⚠ Preflight Issues to Resolve Before Launch:")
            self.pf_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #B91C1C;")

            for issue in issues:
                lbl = QLabel(f"• {issue}")
                lbl.setStyleSheet("font-size: 13px; color: #DC2626; font-weight: 600;")
                lbl.setWordWrap(True)
                self.pf_status_box.addWidget(lbl)

            self.start_campaign_btn.setEnabled(False)

    def _handle_save_draft(self):
        """Save campaign as draft and navigate back."""
        self._save_step4_data()
        self.campaign_saved.emit(self.campaign_id)

    def _handle_start_campaign(self):
        """Show launch confirmation and trigger campaign start."""
        if not self.campaign_id:
            return

        camp = CampaignService.get_campaign(self.campaign_id)
        if not camp:
            return

        leads = CampaignService.get_campaign_leads(self.campaign_id)
        rot_enabled = self.mode_rot_rb.isChecked()
        strategy_str = "Multi-Account Rotation" if rot_enabled else f"Primary Account ({self.single_acc_combo.currentText()})"

        confirm_msg = (
            f"Launch cold email outreach campaign for '{camp.domain_name}'?\n\n"
            f"• Domain: {camp.domain_name} (${camp.asking_price:,})\n"
            f"• Target Audience: {len(leads)} leads\n"
            f"• Sequence: 5 email steps\n"
            f"• Sending Strategy: {strategy_str}\n"
            f"• Daily Limit: {self.daily_limit_spin.value()} emails/day\n\n"
            f"Outreach will begin sending initial messages according to your schedule and rate limits."
        )

        reply = QMessageBox.question(
            self,
            "Confirm Campaign Launch",
            confirm_msg,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )

        if reply == QMessageBox.Yes:
            self._save_step4_data()
            success, msg = CampaignExecutionService.start_campaign(self.campaign_id)
            if success:
                QMessageBox.information(self, "Campaign Launched", msg)
                self.campaign_saved.emit(self.campaign_id)
            else:
                QMessageBox.warning(self, "Could Not Start Campaign", msg)
                self._run_step4_preflight()

    # -------------------------------------------------------------------------
    # Handlers & Workflow Management
    # -------------------------------------------------------------------------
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

        for idx, ind in enumerate(self.step_indicators, start=1):
            ind.set_state(is_active=(idx == step_num), is_completed=(idx < step_num))

        if step_num == 2 and self.campaign_id:
            self.refresh_campaign_leads()
        elif step_num == 3 and self.campaign_id:
            self._load_campaign_steps_into_ui()
            self._refresh_preview_leads_dropdown()
        elif step_num == 4 and self.campaign_id:
            self._load_step4_data()

    def _refresh_preview_leads_dropdown(self):
        if not self.campaign_id:
            return
        leads = CampaignService.get_campaign_leads(self.campaign_id)
        self.preview_lead_combo.blockSignals(True)
        self.preview_lead_combo.clear()
        self.preview_lead_combo.addItem("None (Template Variables)", None)
        for lead in leads:
            label = f"{lead.full_name} ({lead.email})" if lead.full_name else lead.email
            self.preview_lead_combo.addItem(label, lead.to_dict())
        self.preview_lead_combo.blockSignals(False)

    def _on_preview_lead_changed(self):
        # Optional variable replacement preview helper
        pass

    def _load_campaign_steps_into_ui(self):
        if not self.campaign_id:
            return
        steps = CampaignService.ensure_default_steps(self.campaign_id)
        for step in steps:
            s_num = step.step_number
            if 1 <= s_num <= len(self.email_cards):
                CampaignService.ensure_default_variants(step.id)
                step_dict = step.to_dict()
                variants = CampaignService.get_step_variants(step.id)
                step_dict["variants"] = [v.to_dict() for v in variants]
                self.email_cards[s_num - 1].load_step_data(step_dict)

        if not self.adv_fields_widget.isHidden():
            self._load_adv_state_for_step(self._selected_adv_step)

    def _handle_step_card_changed(self, step_number: int):
        """Auto-save changes made to an individual email card."""
        if not self.campaign_id or not (1 <= step_number <= len(self.email_cards)):
            return
        card_data = self.email_cards[step_number - 1].get_step_data()
        CampaignService.save_campaign_step(
            campaign_id=self.campaign_id,
            step_number=step_number,
            subject=card_data["subject"],
            body=card_data["body"],
            timing_mode=card_data["timing_mode"],
            delay_value=card_data["delay_value"],
            delay_unit=card_data["delay_unit"],
            scheduled_datetime=card_data["scheduled_datetime"],
        )

    def _get_verified_data_dict(self) -> dict[str, str]:
        v_data = {}
        if self.v_search_volume.text().strip():
            v_data["search_volume"] = self.v_search_volume.text().strip()
        if self.v_cpc.text().strip():
            v_data["cpc"] = self.v_cpc.text().strip()
        if self.v_comparable_sales.text().strip():
            v_data["comparable_sales"] = self.v_comparable_sales.text().strip()
        if self.v_redirect_examples.text().strip():
            v_data["redirect_examples"] = self.v_redirect_examples.text().strip()
        return v_data

    def _handle_generate_all(self):
        """Trigger background worker to generate the complete 5-email sequence."""
        if not self.campaign_id:
            QMessageBox.warning(self, "No Campaign", "Please complete Step 1 first.")
            return

        camp = CampaignService.get_campaign(self.campaign_id)
        if not camp:
            return

        ai_settings = SettingsService.get_ai_settings()
        prompts = SettingsService.get_prompts()

        if not ai_settings.get("api_key") or not ai_settings.get("base_url"):
            QMessageBox.warning(
                self,
                "AI Settings Required",
                "Please configure your AI Base URL and API Key in Settings → AI before generating.",
            )
            return

        self.generate_btn.setEnabled(False)
        self.generate_btn.setText("Generating...")
        self.regen_all_btn.setEnabled(False)
        self.generation_status_label.setText("✨ AI is generating your 5-email outreach sequence...")
        self.generation_status_label.setStyleSheet("background-color: #EFF6FF; color: #1E40AF; padding: 8px 12px; border-radius: 6px; font-weight: 500;")
        self.generation_status_label.show()

        for card in self.email_cards:
            card.set_loading(True)

        verified_data = self._get_verified_data_dict()

        self.ai_worker = FullSequenceWorker(
            base_url=ai_settings["base_url"],
            api_key=ai_settings["api_key"],
            model=ai_settings["model"],
            domain=camp.domain_name,
            price=camp.asking_price,
            master_prompt=prompts["domain_sales_prompt"],
            verified_data=verified_data,
        )
        self.ai_worker.finished.connect(self._on_full_sequence_generated)
        self.ai_worker.error.connect(self._on_full_sequence_error)
        self.ai_worker.start()

    def _on_full_sequence_generated(self, result: dict):
        self.generate_btn.setEnabled(True)
        self.generate_btn.setText("✨ Generate with AI")
        self.regen_all_btn.setEnabled(True)
        for card in self.email_cards:
            card.set_loading(False)

        key_to_step = {
            1: result.get("initial", {}),
            2: result.get("followup_1", {}),
            3: result.get("followup_2", {}),
            4: result.get("followup_3", {}),
            5: result.get("followup_4", {}),
        }

        # Update and auto-save each card
        for step_num, step_dict in key_to_step.items():
            if 1 <= step_num <= len(self.email_cards) and step_dict:
                card = self.email_cards[step_num - 1]
                card_data = card.get_step_data()
                card_data["subject"] = step_dict.get("subject", "")
                card_data["body"] = step_dict.get("body", "")
                card.load_step_data(card_data)
                self._handle_step_card_changed(step_num)

        self.generation_status_label.setText("✓ 5-email sequence generated and saved successfully!")
        self.generation_status_label.setStyleSheet("background-color: #DCFCE7; color: #15803D; padding: 8px 12px; border-radius: 6px; font-weight: 600;")

    def _on_full_sequence_error(self, err_msg: str):
        self.generate_btn.setEnabled(True)
        self.generate_btn.setText("✨ Generate with AI")
        self.regen_all_btn.setEnabled(True)
        for card in self.email_cards:
            card.set_loading(False)

        friendly_msg = f"Could not generate emails: {err_msg}. Your existing drafts were kept."
        self.generation_status_label.setText(friendly_msg)
        self.generation_status_label.setStyleSheet("background-color: #FEE2E2; color: #B91C1C; padding: 8px 12px; border-radius: 6px; font-weight: 500;")
        QMessageBox.warning(self, "Generation Failed", friendly_msg)

    def _handle_regenerate_single_step(self, step_number: int):
        """Trigger background worker to regenerate a single step without wiping the other 4."""
        if not self.campaign_id or not (1 <= step_number <= len(self.email_cards)):
            return

        camp = CampaignService.get_campaign(self.campaign_id)
        if not camp:
            return

        ai_settings = SettingsService.get_ai_settings()
        prompts = SettingsService.get_prompts()

        if not ai_settings.get("api_key") or not ai_settings.get("base_url"):
            QMessageBox.warning(
                self,
                "AI Settings Required",
                "Please configure your AI Base URL and API Key in Settings → AI.",
            )
            return

        card = self.email_cards[step_number - 1]
        card.set_loading(True)

        existing_steps = [c.get_step_data() for c in self.email_cards]
        verified_data = self._get_verified_data_dict()

        self.single_worker = SingleStepWorker(
            base_url=ai_settings["base_url"],
            api_key=ai_settings["api_key"],
            model=ai_settings["model"],
            domain=camp.domain_name,
            price=camp.asking_price,
            step_number=step_number,
            master_prompt=prompts["domain_sales_prompt"],
            existing_steps=existing_steps,
            verified_data=verified_data,
        )
        self.single_worker.finished.connect(self._on_single_step_generated)
        self.single_worker.error.connect(self._on_single_step_error)
        self.single_worker.start()

    def _on_single_step_generated(self, step_number: int, res: dict):
        if 1 <= step_number <= len(self.email_cards):
            card = self.email_cards[step_number - 1]
            card.set_loading(False)
            card_data = card.get_step_data()
            card_data["subject"] = res.get("subject", "")
            card_data["body"] = res.get("body", "")
            card.load_step_data(card_data)
            self._handle_step_card_changed(step_number)

            self.generation_status_label.setText(f"✓ Step {step_number} regenerated successfully.")
            self.generation_status_label.setStyleSheet("background-color: #DCFCE7; color: #15803D; padding: 8px 12px; border-radius: 6px; font-weight: 600;")
            self.generation_status_label.show()

    def _on_single_step_error(self, step_number: int, err_msg: str):
        if 1 <= step_number <= len(self.email_cards):
            card = self.email_cards[step_number - 1]
            card.set_loading(False)

        friendly_msg = f"Could not regenerate Step {step_number}: {err_msg}. Existing draft was kept."
        self.generation_status_label.setText(friendly_msg)
        self.generation_status_label.setStyleSheet("background-color: #FEE2E2; color: #B91C1C; padding: 8px 12px; border-radius: 6px; font-weight: 500;")
        QMessageBox.warning(self, "Regeneration Failed", friendly_msg)

    # -------------------------------------------------------------------------
    # Lead management modals
    # -------------------------------------------------------------------------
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
        self.generation_status_label.hide()
        self.leads_table.setRowCount(0)
        self.lead_count_label.setText("0 leads")
        for card in self.email_cards:
            card.load_step_data({"subject": "", "body": ""})
        self.go_to_step(1)
