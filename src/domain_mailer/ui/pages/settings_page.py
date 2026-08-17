"""Settings page for DomainMailer (AI, Email Accounts, Prompts, General, Backup & Restore)."""

from __future__ import annotations
import os
from pathlib import Path
from PySide6.QtCore import Qt, Signal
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
    QFileDialog,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
)
from domain_mailer.services.settings_service import SettingsService
from domain_mailer.services.ai_service import AIService
from domain_mailer.services.email_account_service import EmailAccountService
from domain_mailer.services.backup_service import BackupService, BackupError
from domain_mailer.config import (
    DEFAULT_DOMAIN_SALES_PROMPT,
    DEFAULT_FOLLOWUP_PROMPT,
    get_app_data_dir,
)
from domain_mailer.ui.modals.account_edit_dialog import AccountEditDialog
from domain_mailer.ui.workers.smtp_test_worker import SMTPTestWorker, TestEmailSendWorker


class SettingsPage(QWidget):
    settings_updated = Signal()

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
        title_box.setSpacing(4)
        title = QLabel("Settings")
        title.setProperty("class", "page-title")
        subtitle = QLabel("Configure outreach AI, sender accounts, prompt templates, and data backups.")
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
        self.tabs.addTab(self.general_tab, "General & Backup")

        main_layout.addWidget(self.tabs)

    # -------------------------------------------------------------------------
    # 1. AI Configuration Tab
    # -------------------------------------------------------------------------
    def _create_ai_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(18)

        section_title = QLabel("AI Model & Provider Settings")
        section_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #0F172A;")
        section_desc = QLabel("Connect any OpenAI-compatible endpoint (OpenAI, OpenRouter, Local Ollama, Groq).")
        section_desc.setStyleSheet("font-size: 13px; color: #64748B;")
        layout.addWidget(section_title)
        layout.addWidget(section_desc)

        # Base URL
        url_label = QLabel("API Base URL*")
        url_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.ai_base_url_input = QLineEdit()
        self.ai_base_url_input.setPlaceholderText("https://api.openai.com/v1")
        layout.addWidget(url_label)
        layout.addWidget(self.ai_base_url_input)

        # API Key
        key_label = QLabel("API Key*")
        key_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.ai_key_input = QLineEdit()
        self.ai_key_input.setEchoMode(QLineEdit.Password)
        self.ai_key_input.setPlaceholderText("sk-...")
        layout.addWidget(key_label)
        layout.addWidget(self.ai_key_input)

        # Model
        model_label = QLabel("Model Name*")
        model_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.ai_model_input = QLineEdit()
        self.ai_model_input.setPlaceholderText("gpt-4o-mini")
        layout.addWidget(model_label)
        layout.addWidget(self.ai_model_input)

        # Button row
        btn_row = QHBoxLayout()
        save_btn = QPushButton("Save AI Settings")
        save_btn.setProperty("class", "btn-primary")
        save_btn.setFixedWidth(160)
        save_btn.clicked.connect(self._save_ai_settings)
        btn_row.addWidget(save_btn)

        self.test_conn_btn = QPushButton("Test Connection")
        self.test_conn_btn.setProperty("class", "btn-secondary")
        self.test_conn_btn.setFixedWidth(160)
        self.test_conn_btn.clicked.connect(self._test_ai_connection)
        btn_row.addWidget(self.test_conn_btn)
        btn_row.addStretch()

        layout.addLayout(btn_row)

        self.test_status_label = QLabel("")
        self.test_status_label.setStyleSheet("font-size: 13px; font-weight: 500; margin-top: 4px;")
        self.test_status_label.hide()
        layout.addWidget(self.test_status_label)

        layout.addStretch()
        return widget

    # -------------------------------------------------------------------------
    # 2. Email Accounts Tab
    # -------------------------------------------------------------------------
    def _create_accounts_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(16)

        header_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        section_title = QLabel("Connected Email Accounts")
        section_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #0F172A;")
        section_desc = QLabel("Manage outbound SMTP sender accounts for direct and rotated campaign outreach.")
        section_desc.setStyleSheet("font-size: 13px; color: #64748B;")
        title_box.addWidget(section_title)
        title_box.addWidget(section_desc)
        header_row.addLayout(title_box)
        header_row.addStretch()

        add_account_btn = QPushButton("+ Add Email Account")
        add_account_btn.setProperty("class", "btn-primary")
        add_account_btn.clicked.connect(self._open_add_account_dialog)
        header_row.addWidget(add_account_btn)
        layout.addLayout(header_row)

        # Accounts Table
        self.accounts_table = QTableWidget()
        self.accounts_table.setColumnCount(6)
        self.accounts_table.setHorizontalHeaderLabels([
            "Account Name", "Email Address", "SMTP Host", "Daily Limit", "Status", "Actions"
        ])
        self.accounts_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.accounts_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.accounts_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.accounts_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.accounts_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.accounts_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.accounts_table.setAlternatingRowColors(True)
        self.accounts_table.verticalHeader().setVisible(False)
        self.accounts_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                background-color: #FFFFFF;
                gridline-color: #F1F5F9;
            }
            QHeaderView::section {
                background-color: #F8FAFC;
                padding: 8px 12px;
                border: none;
                border-bottom: 1px solid #E2E8F0;
                font-weight: 600;
                color: #475569;
                font-size: 12px;
            }
        """)

        layout.addWidget(self.accounts_table)

        # Empty state container
        self.accounts_empty_box = QFrame()
        self.accounts_empty_box.setStyleSheet("background-color: #F8FAFC; border: 1px dashed #CBD5E1; border-radius: 8px; padding: 40px;")
        eb_layout = QVBoxLayout(self.accounts_empty_box)
        eb_layout.setAlignment(Qt.AlignCenter)
        eb_layout.setSpacing(8)

        msg = QLabel("No email sender accounts configured.")
        msg.setStyleSheet("color: #475569; font-weight: 600; font-size: 14px;")
        sub_msg = QLabel("Add your SMTP account (Gmail, Outlook, SES, SendGrid, Mailgun) to start sending outreach campaigns.")
        sub_msg.setStyleSheet("color: #64748B; font-size: 13px;")
        
        eb_add_btn = QPushButton("+ Add First Account")
        eb_add_btn.setProperty("class", "btn-primary")
        eb_add_btn.setFixedWidth(180)
        eb_add_btn.clicked.connect(self._open_add_account_dialog)

        eb_layout.addWidget(msg, alignment=Qt.AlignCenter)
        eb_layout.addWidget(sub_msg, alignment=Qt.AlignCenter)
        eb_layout.addSpacing(8)
        eb_layout.addWidget(eb_add_btn, alignment=Qt.AlignCenter)

        layout.addWidget(self.accounts_empty_box)
        return widget

    def _open_add_account_dialog(self):
        dlg = AccountEditDialog(self)
        dlg.account_saved.connect(self._on_account_saved)
        dlg.exec()

    def _open_edit_account_dialog(self, account_id: int):
        dlg = AccountEditDialog(self, account_id=account_id)
        dlg.account_saved.connect(self._on_account_saved)
        dlg.exec()

    def _on_account_saved(self, account_id: int):
        self._load_accounts_table()
        self.settings_updated.emit()

    def _delete_account(self, account_id: int, name: str):
        reply = QMessageBox.question(
            self,
            "Delete Account",
            f"Are you sure you want to remove sender account '{name}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            EmailAccountService.delete_account(account_id)
            self._load_accounts_table()
            self.settings_updated.emit()

    def _test_account_connection(self, account_id: int, test_btn: QPushButton | None = None):
        acc = EmailAccountService.get_account_by_id(account_id)
        if not acc:
            return

        if test_btn:
            test_btn.setEnabled(False)
            test_btn.setText("Testing...")

        if not hasattr(self, "_active_test_workers"):
            self._active_test_workers = []

        worker = SMTPTestWorker(account_id=account_id, parent=self)

        def _on_ready(success: bool, msg: str):
            if success:
                QMessageBox.information(self, "SMTP Test", f"✓ Connection successful for {acc.email_address}!\n\n{msg}")
            else:
                QMessageBox.warning(self, "SMTP Test Failed", f"✗ Connection failed for {acc.email_address}:\n\n{msg}")

        def _on_finished():
            if test_btn:
                test_btn.setEnabled(True)
                test_btn.setText("Test")
            if worker in self._active_test_workers:
                self._active_test_workers.remove(worker)

        worker.result_ready.connect(_on_ready)
        worker.finished_testing.connect(_on_finished)
        self._active_test_workers.append(worker)
        worker.start()

    def _load_accounts_table(self):
        accounts = SettingsService.get_email_accounts()
        if not accounts:
            self.accounts_table.hide()
            self.accounts_empty_box.show()
            return

        self.accounts_empty_box.hide()
        self.accounts_table.show()
        self.accounts_table.setRowCount(len(accounts))

        for row_idx, acc in enumerate(accounts):
            # Name
            name_item = QTableWidgetItem(acc.account_name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
            self.accounts_table.setItem(row_idx, 0, name_item)

            # Email
            email_item = QTableWidgetItem(acc.email_address)
            email_item.setFlags(email_item.flags() & ~Qt.ItemIsEditable)
            self.accounts_table.setItem(row_idx, 1, email_item)

            # Host:port
            host_str = f"{acc.smtp_host}:{acc.smtp_port}"
            host_item = QTableWidgetItem(host_str)
            host_item.setFlags(host_item.flags() & ~Qt.ItemIsEditable)
            self.accounts_table.setItem(row_idx, 2, host_item)

            # Limit
            limit_item = QTableWidgetItem(f"{acc.daily_limit} / day")
            limit_item.setFlags(limit_item.flags() & ~Qt.ItemIsEditable)
            self.accounts_table.setItem(row_idx, 3, limit_item)

            # Status
            status_item = QTableWidgetItem("Active" if acc.is_enabled else "Disabled")
            status_item.setFlags(status_item.flags() & ~Qt.ItemIsEditable)
            if acc.is_enabled:
                status_item.setForeground(Qt.darkGreen)
            else:
                status_item.setForeground(Qt.gray)
            self.accounts_table.setItem(row_idx, 4, status_item)

            # Action buttons
            act_widget = QWidget()
            act_layout = QHBoxLayout(act_widget)
            act_layout.setContentsMargins(4, 2, 4, 2)
            act_layout.setSpacing(6)

            test_btn = QPushButton("Test")
            test_btn.setStyleSheet("padding: 3px 8px; font-size: 11px; border: 1px solid #CBD5E1; border-radius: 4px;")
            test_btn.clicked.connect(lambda _, aid=acc.id, btn=test_btn: self._test_account_connection(aid, test_btn=btn))

            edit_btn = QPushButton("Edit")
            edit_btn.setStyleSheet("padding: 3px 8px; font-size: 11px; border: 1px solid #CBD5E1; border-radius: 4px;")
            edit_btn.clicked.connect(lambda _, aid=acc.id: self._open_edit_account_dialog(aid))

            del_btn = QPushButton("Delete")
            del_btn.setStyleSheet("padding: 3px 8px; font-size: 11px; border: 1px solid #FECACA; color: #DC2626; border-radius: 4px;")
            del_btn.clicked.connect(lambda _, aid=acc.id, an=acc.account_name: self._delete_account(aid, an))

            act_layout.addWidget(test_btn)
            act_layout.addWidget(edit_btn)
            act_layout.addWidget(del_btn)
            self.accounts_table.setCellWidget(row_idx, 5, act_widget)

    # -------------------------------------------------------------------------
    # 3. Prompts Tab
    # -------------------------------------------------------------------------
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
        fu_hint = QLabel("Default prompt for generating concise, high-converting follow-up steps.")
        fu_hint.setStyleSheet("font-size: 12px; color: #64748B;")
        self.fu_prompt_edit = QPlainTextEdit()
        self.fu_prompt_edit.setMinimumHeight(140)

        layout.addWidget(fu_title)
        layout.addWidget(fu_hint)
        layout.addWidget(self.fu_prompt_edit)

        btn_row = QHBoxLayout()
        save_btn = QPushButton("Save Prompts")
        save_btn.setProperty("class", "btn-primary")
        save_btn.setFixedWidth(160)
        save_btn.clicked.connect(self._save_prompts)
        btn_row.addWidget(save_btn)

        reset_btn = QPushButton("Reset to Defaults")
        reset_btn.setProperty("class", "btn-secondary")
        reset_btn.setFixedWidth(160)
        reset_btn.clicked.connect(self._reset_prompts_to_default)
        btn_row.addWidget(reset_btn)
        btn_row.addStretch()

        layout.addLayout(btn_row)
        layout.addStretch()
        scroll.setWidget(widget)
        return scroll

    # -------------------------------------------------------------------------
    # 4. General & Backup Tab
    # -------------------------------------------------------------------------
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

        # Data Management & Backup/Restore
        data_title = QLabel("Backup & Restore Data")
        data_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #0F172A;")
        data_desc = QLabel("Export a secure backup zip containing your campaigns, leads, and outreach history, or restore from an existing backup archive.")
        data_desc.setStyleSheet("font-size: 13px; color: #64748B;")
        layout.addWidget(data_title)
        layout.addWidget(data_desc)

        data_row = QHBoxLayout()
        backup_btn = QPushButton("Create Backup (.zip)")
        backup_btn.setProperty("class", "btn-secondary")
        backup_btn.clicked.connect(self._handle_create_backup)
        data_row.addWidget(backup_btn)

        restore_btn = QPushButton("Restore Data...")
        restore_btn.setProperty("class", "btn-secondary")
        restore_btn.clicked.connect(self._handle_restore_backup)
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

        # Accounts
        self._load_accounts_table()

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
        self.test_status_label.hide()
        QMessageBox.information(self, "Settings Saved", "AI settings saved successfully.")
        self.settings_updated.emit()

    def _test_ai_connection(self):
        base_url = self.ai_base_url_input.text().strip()
        model = self.ai_model_input.text().strip()
        api_key = self.ai_key_input.text().strip()

        if not base_url or not model or not api_key:
            QMessageBox.warning(
                self,
                "Missing Fields",
                "Please provide Base URL, Model, and API Key before testing the connection.",
            )
            return

        self.test_conn_btn.setEnabled(False)
        self.test_conn_btn.setText("Testing...")
        self.test_status_label.setText("Connecting to AI endpoint...")
        self.test_status_label.setStyleSheet("font-size: 13px; font-weight: 500; color: #2563EB;")
        self.test_status_label.show()

        success, msg = AIService.test_connection(base_url, api_key, model)

        self.test_conn_btn.setEnabled(True)
        self.test_conn_btn.setText("Test Connection")

        if success:
            self.test_status_label.setText(f"✓ {msg}")
            self.test_status_label.setStyleSheet("font-size: 13px; font-weight: 600; color: #16A34A;")
            QMessageBox.information(self, "Connection Successful", msg)
        else:
            self.test_status_label.setText(f"✗ {msg}")
            self.test_status_label.setStyleSheet("font-size: 13px; font-weight: 600; color: #DC2626;")
            QMessageBox.warning(self, "Connection Failed", msg)

    def _save_prompts(self):
        SettingsService.save_prompts(
            self.sales_prompt_edit.toPlainText(),
            self.fu_prompt_edit.toPlainText(),
        )
        QMessageBox.information(self, "Settings Saved", "Prompts saved successfully.")
        self.settings_updated.emit()

    def _reset_prompts_to_default(self):
        reply = QMessageBox.question(
            self,
            "Reset Prompts",
            "Reset both Master Prompts to default templates?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.sales_prompt_edit.setPlainText(DEFAULT_DOMAIN_SALES_PROMPT)
            self.fu_prompt_edit.setPlainText(DEFAULT_FOLLOWUP_PROMPT)
            SettingsService.save_prompts(DEFAULT_DOMAIN_SALES_PROMPT, DEFAULT_FOLLOWUP_PROMPT)
            QMessageBox.information(self, "Prompts Reset", "Prompts restored to defaults.")
            self.settings_updated.emit()

    def _save_general_settings(self):
        timings = {
            "followup_1": self.fu1_spin.value(),
            "followup_2": self.fu2_spin.value(),
            "followup_3": self.fu3_spin.value(),
            "followup_4": self.fu4_spin.value(),
        }
        SettingsService.save_general_settings(self.fu_count_spin.value(), timings)
        QMessageBox.information(self, "Settings Saved", "General settings saved successfully.")
        self.settings_updated.emit()

    # -------------------------------------------------------------------------
    # Backup & Restore Handlers
    # -------------------------------------------------------------------------
    def _handle_create_backup(self):
        default_name = BackupService.generate_backup_filename()
        default_path = str(BackupService.get_default_backup_dir() / default_name)

        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Backup Archive",
            default_path,
            "Zip Archive (*.zip)",
        )
        if not save_path:
            return

        try:
            target = BackupService.create_backup(save_path)
            QMessageBox.information(
                self,
                "Backup Created",
                f"Backup created successfully at:\n{target}",
            )
        except Exception as e:
            QMessageBox.critical(
                self,
                "Backup Error",
                f"Failed to create backup: {e}",
            )

    def _handle_restore_backup(self):
        open_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Backup Archive to Restore",
            str(BackupService.get_default_backup_dir()),
            "Zip Archive (*.zip)",
        )
        if not open_path:
            return

        is_valid, msg, meta = BackupService.validate_backup(open_path)
        if not is_valid:
            QMessageBox.warning(
                self,
                "Invalid Backup Archive",
                f"Cannot restore from this file:\n{msg}",
            )
            return

        stats = meta.get("stats", {})
        stats_str = f"- Campaigns: {stats.get('campaigns', 0)}\n- Leads: {stats.get('leads', 0)}\n- Accounts: {stats.get('email_accounts', 0)}"

        confirm_msg = (
            f"Are you sure you want to restore from this backup archive?\n\n"
            f"Archive Date: {meta.get('created_at', 'Unknown')}\n"
            f"Contents:\n{stats_str}\n\n"
            f"WARNING: Your current local database will be replaced. A safety backup (.bak) will be created automatically."
        )

        reply = QMessageBox.warning(
            self,
            "Confirm Data Restore",
            confirm_msg,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        success, res_msg = BackupService.restore_backup(open_path)
        if success:
            QMessageBox.information(self, "Restore Completed", res_msg)
            self.load_settings()
            self.settings_updated.emit()
        else:
            QMessageBox.critical(self, "Restore Failed", res_msg)
