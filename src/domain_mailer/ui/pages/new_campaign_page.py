"""New Campaign wizard page (Phase 1 shell)."""

from __future__ import annotations
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QFrame,
    QSpacerItem,
    QSizePolicy,
)

class StepIndicator(QFrame):
    def __init__(self, step_num: int, title: str, is_active: bool = False, is_completed: bool = False):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(8)

        # Number circle
        num_label = QLabel(str(step_num))
        if is_active:
            num_label.setStyleSheet(
                "background-color: #2563EB; color: white; border-radius: 12px; "
                "font-weight: 700; min-width: 24px; max-width: 24px; min-height: 24px; max-height: 24px; qproperty-alignment: AlignCenter;"
            )
        else:
            num_label.setStyleSheet(
                "background-color: #E2E8F0; color: #64748B; border-radius: 12px; "
                "font-weight: 600; min-width: 24px; max-width: 24px; min-height: 24px; max-height: 24px; qproperty-alignment: AlignCenter;"
            )
        layout.addWidget(num_label)

        title_label = QLabel(title)
        title_label.setStyleSheet(
            f"font-size: 13px; font-weight: {'700' if is_active else '500'}; color: {'#0F172A' if is_active else '#64748B'};"
        )
        layout.addWidget(title_label)

class NewCampaignPage(QWidget):
    campaign_cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_step = 1
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(24)

        # Page Header
        title = QLabel("New Campaign")
        title.setProperty("class", "page-title")
        subtitle = QLabel("Set up your domain name and sales outreach parameters")
        subtitle.setProperty("class", "page-subtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Progress Steps Container
        steps_container = QFrame()
        steps_container.setProperty("class", "card")
        steps_layout = QHBoxLayout(steps_container)
        steps_layout.setContentsMargins(16, 12, 16, 12)
        steps_layout.setSpacing(8)

        self.step_widgets = [
            StepIndicator(1, "Domain", is_active=True),
            StepIndicator(2, "Leads", is_active=False),
            StepIndicator(3, "Emails", is_active=False),
            StepIndicator(4, "Send", is_active=False),
        ]
        for idx, sw in enumerate(self.step_widgets):
            steps_layout.addWidget(sw)
            if idx < len(self.step_widgets) - 1:
                sep = QLabel("→")
                sep.setStyleSheet("color: #CBD5E1; font-weight: bold;")
                steps_layout.addWidget(sep)

        layout.addWidget(steps_container)

        # Step 1 Card: Domain & Asking Price
        self.step1_card = QFrame()
        self.step1_card.setProperty("class", "card")
        form_layout = QVBoxLayout(self.step1_card)
        form_layout.setContentsMargins(32, 32, 32, 32)
        form_layout.setSpacing(20)

        step1_title = QLabel("Step 1: Domain Details")
        step1_title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        form_layout.addWidget(step1_title)

        # Domain input
        domain_label = QLabel("Domain Name")
        domain_label.setStyleSheet("font-weight: 600; color: #334155; margin-bottom: 2px;")
        self.domain_input = QLineEdit()
        self.domain_input.setPlaceholderText("exampledomain.com")
        self.domain_input.setMinimumHeight(44)
        form_layout.addWidget(domain_label)
        form_layout.addWidget(self.domain_input)

        # Asking Price input (USD strictly)
        price_label = QLabel("Asking Price (USD)")
        price_label.setStyleSheet("font-weight: 600; color: #334155; margin-bottom: 2px;")
        form_layout.addWidget(price_label)

        price_row = QHBoxLayout()
        usd_prefix = QLabel("$")
        usd_prefix.setStyleSheet(
            "font-size: 18px; font-weight: 700; color: #475569; padding-right: 4px;"
        )
        price_row.addWidget(usd_prefix)

        self.price_input = QLineEdit()
        self.price_input.setPlaceholderText("499")
        self.price_input.setMinimumHeight(44)
        price_row.addWidget(self.price_input)
        form_layout.addLayout(price_row)

        price_hint = QLabel("Enter price in USD (e.g. 499)")
        price_hint.setStyleSheet("font-size: 12px; color: #64748B; margin-top: -8px;")
        form_layout.addWidget(price_hint)

        # Navigation buttons inside step
        btn_row = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setProperty("class", "btn-secondary")
        cancel_btn.clicked.connect(self.campaign_cancelled.emit)
        btn_row.addWidget(cancel_btn)

        btn_row.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        self.next_btn = QPushButton("Continue to Leads →")
        self.next_btn.setProperty("class", "btn-primary")
        btn_row.addWidget(self.next_btn)

        form_layout.addSpacing(16)
        form_layout.addLayout(btn_row)

        layout.addWidget(self.step1_card)
        layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))

    def reset_form(self):
        self.domain_input.clear()
        self.price_input.clear()
