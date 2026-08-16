"""Settings page for DomainMailer (AI, Email Accounts, Prompts, General)."""

from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QComboBox,
    QTabWidget,
    QFrame,
    QSpinBox,
    QGridLayout,
    QMessageBox,
    QSpacerItem,
    QSizePolicy,
    QScrollArea,
)
from domain_mailer.services.settings_service import SettingsService

class SettingsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self.load_settings()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(40, 40, 40, 40)
        main_layout.setSpacing(20)

        # Header
        title_box = QVBoxLayout()
        title = QLabel("Settings")
        title.setProperty("class", "page-title")
        subtitle = QLabel("Configure outreach AI, prompts, accounts, and application preferences")
        subtitle.setProperty("class", "page-subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        main_layout.addLayout(title_box)

        # Tabs container
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #E2E8F0;
                border-radius: 12px;
                background-color: #FFFFFF;
                padding: 24px;
            }
            QTabBar::tab {
                background-color: transparent;
                color: #64748B;
                font-weight: 600;
                font-size: 14px;
                padding: 10px 20px;
                margin-right: 4px;
                border-bottom: 2px solid transparent;
            }
            QTabBar::tab:selected {
                color: #2563EB;
                border-bottom: 2px solid #2563EB;
            }
            QTabBar::tab:hover {
                color: #1E293B;
            }
        """)

        self.ai_tab = self._create_ai_tab()
        self.accounts_tab = self._create_accounts_tab()
        self.prompts_tab = self._create_prompts_tab()
        self.general_tab = self._create_general_tab()

        self.tabs.addTab(self.ai_tab, "AI Configuration")
        self.tabs.addTab(self.accounts_tab, "Email Accounts")
        self.tabs.addTab(self.prompts_tab, "Prompts")
        self.tabs.addTab(self.general_tab, "General")

        main_layout.addWidget(self.tabs)

    def _create_ai_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(18)

        section_title = QLabel("AI Model Settings")
        section_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #0F172A;")
        layout.addWidget(section_title)

        # Base URL
        url_label = QLabel("API Base URL")
        url_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.ai_base_url_input = QLineEdit()
        self.ai_base_url_input.setPlaceholderText("https://api.openai.com/v1")
        layout.addWidget(url_label)
        layout.addWidget(self.ai_base_url_input)

        # API Key
        key_label = QLabel("API Key")
        key_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.ai_key_input = QLineEdit()
        self.ai_key_input.setEchoMode(QLineEdit.Password)
        self.ai_key_input.setPlaceholderText("sk-...")
        layout.addWidget(key_label)
        layout.addWidget(self.ai_key_input)

        # Model
        model_label = QLabel("Model")
        model_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.ai_model_input = QLineEdit()
        self.ai_model_input.setPlaceholderText("gpt-4o-mini")
        layout.addWidget(model_label)
        layout.addWidget(self.ai_model_input)

        # Save Button
        save_btn = QPushButton("Save AI Settings")
        save_btn.setProperty("class", "btn-primary")
        save_btn.setFixedWidth(160)
        save_btn.clicked.connect(self._save_ai_settings)
        layout.addWidget(save_btn)

        layout.addStretch()
        return widget

    def _create_accounts_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(18)

        header_row = QHBoxLayout()
        section_title = QLabel("Connected Email Accounts")
        section_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #0F172A;")
        header_row.addWidget(section_title)
        header_row.addStretch()

        add_account_btn = QPushButton("+ Add Account")
        add_account_btn.setProperty("class", "btn-secondary")
        add_account_btn.clicked.connect(self._show_add_account_notice)
        header_row.addWidget(add_account_btn)
        layout.addLayout(header_row)

        empty_box = QFrame()
        empty_box.setStyleSheet("background-color: #F8FAFC; border: 1px dashed #CBD5E1; border-radius: 8px; padding: 40px;")
        eb_layout = QVBoxLayout(empty_box)
        eb_layout.setAlignment(Qt.AlignCenter)

        msg = QLabel("No email accounts configured.")
        msg.setStyleSheet("color: #64748B; font-weight: 600; font-size: 14px;")
        eb_layout.addWidget(msg, alignment=Qt.AlignCenter)

        layout.addWidget(empty_box)
        layout.addStretch()
        return widget

    def _create_prompts_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(18)

        # Domain Sales Master Prompt
        sales_title = QLabel("Domain Sales Master Prompt")
        sales_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #0F172A;")
        sales_hint = QLabel("Instructions used for generating the initial email and follow-up sequence. Obey strict factuality rules.")
        sales_hint.setStyleSheet("font-size: 12px; color: #64748B;")
        self.sales_prompt_edit = QPlainTextEdit()
        self.sales_prompt_edit.setMinimumHeight(200)

        layout.addWidget(sales_title)
        layout.addWidget(sales_hint)
        layout.addWidget(self.sales_prompt_edit)

        # Follow-up Master Prompt
        fu_title = QLabel("Follow-up Master Prompt")
        fu_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #0F172A;")
        fu_hint = QLabel("Default prompt for short follow-up messages.")
        fu_hint.setStyleSheet("font-size: 12px; color: #64748B;")
        self.fu_prompt_edit = QPlainTextEdit()
        self.fu_prompt_edit.setMinimumHeight(140)

        layout.addWidget(fu_title)
        layout.addWidget(fu_hint)
        layout.addWidget(self.fu_prompt_edit)

        save_btn = QPushButton("Save Prompts")
        save_btn.setProperty("class", "btn-primary")
        save_btn.setFixedWidth(160)
        save_btn.clicked.connect(self._save_prompts)
        layout.addWidget(save_btn)

        layout.addStretch()
        scroll.setWidget(widget)
        return scroll

    def _create_general_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(20)

        section_title = QLabel("General Outreach Settings")
        section_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #0F172A;")
        layout.addWidget(section_title)

        # Default Follow-ups
        fu_label = QLabel("Default Follow-ups Count")
        fu_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.fu_count_spin = QSpinBox()
        self.fu_count_spin.setRange(1, 10)
        self.fu_count_spin.setValue(4)
        self.fu_count_spin.setFixedWidth(100)
        layout.addWidget(fu_label)
        layout.addWidget(self.fu_count_spin)

        # Timing Schedule
        timing_label = QLabel("Default Sequence Timing")
        timing_label.setStyleSheet("font-weight: 600; color: #334155; margin-top: 8px;")
        layout.addWidget(timing_label)

        grid = QGridLayout()
        grid.setSpacing(12)

        self.fu1_spin = QSpinBox()
        self.fu1_spin.setValue(3)
        self.fu2_spin = QSpinBox()
        self.fu2_spin.setValue(4)
        self.fu3_spin = QSpinBox()
        self.fu3_spin.setValue(5)
        self.fu4_spin = QSpinBox()
        self.fu4_spin.setValue(7)

        grid.addWidget(QLabel("Follow-up 1 Delay (days):"), 0, 0)
        grid.addWidget(self.fu1_spin, 0, 1)
        grid.addWidget(QLabel("Follow-up 2 Delay (days):"), 1, 0)
        grid.addWidget(self.fu2_spin, 1, 1)
        grid.addWidget(QLabel("Follow-up 3 Delay (days):"), 2, 0)
        grid.addWidget(self.fu3_spin, 2, 1)
        grid.addWidget(QLabel("Follow-up 4 Delay (days):"), 3, 0)
        grid.addWidget(self.fu4_spin, 3, 1)

        layout.addLayout(grid)

        save_btn = QPushButton("Save General Settings")
        save_btn.setProperty("class", "btn-primary")
        save_btn.setFixedWidth(200)
        save_btn.clicked.connect(self._save_general_settings)
        layout.addWidget(save_btn)

        layout.addSpacing(16)

        # Data Management
        data_title = QLabel("Data Management")
        data_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #0F172A;")
        layout.addWidget(data_title)

        data_row = QHBoxLayout()
        backup_btn = QPushButton("Backup Data")
        backup_btn.setProperty("class", "btn-secondary")
        backup_btn.clicked.connect(lambda: QMessageBox.information(self, "Backup", "Database is saved locally in %LOCALAPPDATA%\\DomainMailer\\"))
        data_row.addWidget(backup_btn)

        restore_btn = QPushButton("Restore Data")
        restore_btn.setProperty("class", "btn-secondary")
        restore_btn.clicked.connect(lambda: QMessageBox.information(self, "Restore", "Restore functionality will be available in Phase 2."))
        data_row.addWidget(restore_btn)
        data_row.addStretch()

        layout.addLayout(data_row)
        layout.addStretch()
        return widget

    def load_settings(self):
        # AI
        ai = SettingsService.get_ai_settings()
        self.ai_base_url_input.setText(ai["base_url"])
        self.ai_model_input.setText(ai["model"])
        self.ai_key_input.setText(ai["api_key"])

        # Prompts
        prompts = SettingsService.get_prompts()
        self.sales_prompt_edit.setPlainText(prompts["domain_sales_prompt"])
        self.fu_prompt_edit.setPlainText(prompts["followup_prompt"])

        # General
        gen = SettingsService.get_general_settings()
        self.fu_count_spin.setValue(gen["default_followups"])
        timings = gen["timings"]
        self.fu1_spin.setValue(timings.get("followup_1", 3))
        self.fu2_spin.setValue(timings.get("followup_2", 4))
        self.fu3_spin.setValue(timings.get("followup_3", 5))
        self.fu4_spin.setValue(timings.get("followup_4", 7))

    def _save_ai_settings(self):
        SettingsService.save_ai_settings(
            self.ai_base_url_input.text(),
            self.ai_model_input.text(),
            self.ai_key_input.text(),
        )
        QMessageBox.information(self, "Settings Saved", "AI settings saved successfully.")

    def _save_prompts(self):
        SettingsService.save_prompts(
            self.sales_prompt_edit.toPlainText(),
            self.fu_prompt_edit.toPlainText(),
        )
        QMessageBox.information(self, "Settings Saved", "Prompts saved successfully.")

    def _save_general_settings(self):
        timings = {
            "followup_1": self.fu1_spin.value(),
            "followup_2": self.fu2_spin.value(),
            "followup_3": self.fu3_spin.value(),
            "followup_4": self.fu4_spin.value(),
        }
        SettingsService.save_general_settings(self.fu_count_spin.value(), timings)
        QMessageBox.information(self, "Settings Saved", "General settings saved successfully.")

    def _show_add_account_notice(self):
        QMessageBox.information(
            self,
            "Email Accounts",
            "SMTP account configuration will be fully connected in the sending module (Phase 2).",
        )
