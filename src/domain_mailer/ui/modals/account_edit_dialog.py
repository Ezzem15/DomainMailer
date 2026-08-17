"""Dialog for adding or editing SMTP email sender accounts with presets and connection testing."""

from __future__ import annotations
from typing import Optional, Dict, Any
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QComboBox,
    QSpinBox,
    QCheckBox,
    QFrame,
    QMessageBox,
    QFormLayout,
)
from domain_mailer.services.email_account_service import (
    EmailAccountService,
    SMTP_PRESETS,
)
from domain_mailer.ui.workers.smtp_test_worker import SMTPTestWorker
from domain_mailer.database.models import EmailAccount


class AccountEditDialog(QDialog):
    account_saved = Signal(int)

    def __init__(self, parent=None, account_id: Optional[int] = None):
        super().__init__(parent)
        self.account_id = account_id
        self.setWindowTitle("Edit Email Account" if account_id else "Add Email Account")
        self.setMinimumWidth(520)
        self.setModal(True)
        self._init_ui()
        if account_id:
            self._load_account_data(account_id)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Header
        title = QLabel("Edit Email Account" if self.account_id else "Add Email Account")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        subtitle = QLabel("Configure your SMTP credentials and delivery limits.")
        subtitle.setStyleSheet("font-size: 13px; color: #64748B;")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        # Form card
        form_frame = QFrame()
        form_frame.setStyleSheet("background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px;")
        form_layout = QFormLayout(form_frame)
        form_layout.setSpacing(12)
        form_layout.setLabelAlignment(Qt.AlignLeft)

        # Preset Selector
        self.preset_combo = QComboBox()
        for p in SMTP_PRESETS:
            self.preset_combo.addItem(p["name"], p["id"])
        self.preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        form_layout.addRow("Service Preset:", self.preset_combo)

        # Account Label / Name
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Primary Gmail or Outbound SES")
        form_layout.addRow("Account Name*:", self.name_input)

        # Sender Name
        self.sender_name_input = QLineEdit()
        self.sender_name_input.setPlaceholderText("e.g. Alex Turner")
        form_layout.addRow("Sender Name:", self.sender_name_input)

        # Email Address
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("e.g. alex@brandventure.com")
        form_layout.addRow("Email Address*:", self.email_input)

        # SMTP Host
        self.host_input = QLineEdit()
        self.host_input.setPlaceholderText("e.g. smtp.gmail.com")
        form_layout.addRow("SMTP Host*:", self.host_input)

        # Port & Security Row
        port_sec_widget = QFrame()
        port_sec_layout = QHBoxLayout(port_sec_widget)
        port_sec_layout.setContentsMargins(0, 0, 0, 0)
        port_sec_layout.setSpacing(8)

        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(587)
        self.port_spin.setFixedWidth(90)

        self.security_combo = QComboBox()
        self.security_combo.addItems(["STARTTLS", "SSL/TLS", "None"])

        port_sec_layout.addWidget(QLabel("Port:"))
        port_sec_layout.addWidget(self.port_spin)
        port_sec_layout.addSpacing(12)
        port_sec_layout.addWidget(QLabel("Security:"))
        port_sec_layout.addWidget(self.security_combo)
        port_sec_layout.addStretch()

        form_layout.addRow("Port & Security:", port_sec_widget)

        # SMTP Username
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("Usually your email address")
        form_layout.addRow("Username*:", self.user_input)

        # SMTP Password
        self.pass_input = QLineEdit()
        self.pass_input.setEchoMode(QLineEdit.Password)
        self.pass_input.setPlaceholderText("App password or SMTP password")
        form_layout.addRow("Password*:", self.pass_input)

        # Daily Limit & Delay
        limits_widget = QFrame()
        limits_layout = QHBoxLayout(limits_widget)
        limits_layout.setContentsMargins(0, 0, 0, 0)
        limits_layout.setSpacing(8)

        self.daily_limit_spin = QSpinBox()
        self.daily_limit_spin.setRange(1, 5000)
        self.daily_limit_spin.setValue(100)
        self.daily_limit_spin.setSuffix(" /day")
        self.daily_limit_spin.setFixedWidth(110)

        self.delay_spin = QSpinBox()
        self.delay_spin.setRange(0, 3600)
        self.delay_spin.setValue(30)
        self.delay_spin.setSuffix(" sec")
        self.delay_spin.setFixedWidth(90)

        limits_layout.addWidget(QLabel("Daily Max:"))
        limits_layout.addWidget(self.daily_limit_spin)
        limits_layout.addSpacing(12)
        limits_layout.addWidget(QLabel("Min Delay:"))
        limits_layout.addWidget(self.delay_spin)
        limits_layout.addStretch()

        form_layout.addRow("Safety Limits:", limits_widget)

        # Rotation Weight & Active status
        options_widget = QFrame()
        options_layout = QHBoxLayout(options_widget)
        options_layout.setContentsMargins(0, 0, 0, 0)
        options_layout.setSpacing(12)

        self.enabled_cb = QCheckBox("Account Active")
        self.enabled_cb.setChecked(True)

        self.weight_spin = QSpinBox()
        self.weight_spin.setRange(1, 100)
        self.weight_spin.setValue(10)
        self.weight_spin.setFixedWidth(70)

        options_layout.addWidget(self.enabled_cb)
        options_layout.addSpacing(16)
        options_layout.addWidget(QLabel("Rotation Weight:"))
        options_layout.addWidget(self.weight_spin)
        options_layout.addStretch()

        form_layout.addRow("Options:", options_widget)
        layout.addWidget(form_frame)

        # Status / Feedback label
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("font-size: 12px; font-weight: 600;")
        self.status_lbl.hide()
        layout.addWidget(self.status_lbl)

        # Action Buttons
        btn_row = QHBoxLayout()
        self.test_btn = QPushButton("Test Connection")
        self.test_btn.setStyleSheet("""
            QPushButton {
                background-color: #F1F5F9;
                color: #334155;
                border: 1px solid #CBD5E1;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 600;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #E2E8F0;
            }
        """)
        self.test_btn.clicked.connect(self._handle_test_connection)
        btn_row.addWidget(self.test_btn)

        btn_row.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #64748B;
                border: none;
                padding: 8px 16px;
                font-weight: 600;
                font-size: 13px;
            }
            QPushButton:hover {
                color: #0F172A;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        save_btn = QPushButton("Save Account")
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #2563EB;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 8px 20px;
                font-weight: 600;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #1D4ED8;
            }
        """)
        save_btn.clicked.connect(self._handle_save)
        btn_row.addWidget(save_btn)

        layout.addLayout(btn_row)

    def _on_preset_changed(self):
        preset_id = self.preset_combo.currentData()
        for p in SMTP_PRESETS:
            if p["id"] == preset_id:
                if p["host"]:
                    self.host_input.setText(p["host"])
                self.port_spin.setValue(p["port"])
                idx = self.security_combo.findText(p["security"])
                if idx >= 0:
                    self.security_combo.setCurrentIndex(idx)
                break

    def _load_account_data(self, account_id: int):
        account = EmailAccountService.get_account_by_id(account_id)
        if not account:
            return

        self.name_input.setText(account.account_name)
        self.sender_name_input.setText(account.sender_name or "")
        self.email_input.setText(account.email_address)
        self.host_input.setText(account.smtp_host)
        self.port_spin.setValue(account.smtp_port)

        idx = self.security_combo.findText(account.smtp_security)
        if idx >= 0:
            self.security_combo.setCurrentIndex(idx)

        self.user_input.setText(account.smtp_username)
        pwd = EmailAccountService.get_password(account.id)
        if pwd:
            self.pass_input.setText(pwd)

        self.daily_limit_spin.setValue(account.daily_limit)
        self.delay_spin.setValue(account.minimum_delay_seconds)
        self.weight_spin.setValue(account.rotation_weight)
        self.enabled_cb.setChecked(account.is_enabled)

    def _handle_test_connection(self):
        host = self.host_input.text().strip()
        port = self.port_spin.value()
        security = self.security_combo.currentText()
        user = self.user_input.text().strip()
        pwd = self.pass_input.text()

        if not host or not user or not pwd:
            QMessageBox.warning(self, "Missing Details", "Please fill in Host, Username, and Password to test connection.")
            return

        self.test_btn.setEnabled(False)
        self.test_btn.setText("Testing...")
        self.status_lbl.setText("Connecting to SMTP server...")
        self.status_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #2563EB;")
        self.status_lbl.show()

        # Perform test on background worker thread
        self._test_worker = SMTPTestWorker(
            host=host,
            port=port,
            security=security,
            username=user,
            password=pwd,
            parent=self,
        )
        self._test_worker.result_ready.connect(self._on_test_result)
        self._test_worker.finished_testing.connect(self._on_test_finished)
        self._test_worker.start()

    def _on_test_result(self, success: bool, msg: str):
        if success:
            self.status_lbl.setText("✓ Connection & Authentication Successful!")
            self.status_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #16A34A;")
        else:
            self.status_lbl.setText(f"✗ Failed: {msg}")
            self.status_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #DC2626;")

    def _on_test_finished(self):
        self.test_btn.setEnabled(True)
        self.test_btn.setText("Test Connection")

    def _handle_save(self):
        name = self.name_input.text().strip()
        sender_name = self.sender_name_input.text().strip()
        email = self.email_input.text().strip()
        host = self.host_input.text().strip()
        port = self.port_spin.value()
        security = self.security_combo.currentText()
        user = self.user_input.text().strip()
        pwd = self.pass_input.text()

        if not name or not email or not host or not user:
            QMessageBox.warning(self, "Validation Error", "Please fill in all required fields marked with *.")
            return

        if not self.account_id and not pwd:
            QMessageBox.warning(self, "Validation Error", "Password is required for new email accounts.")
            return

        try:
            if self.account_id:
                acc = EmailAccountService.update_account(
                    account_id=self.account_id,
                    account_name=name,
                    email_address=email,
                    sender_name=sender_name,
                    smtp_host=host,
                    smtp_port=port,
                    smtp_security=security,
                    smtp_username=user,
                    password=pwd if pwd else None,
                    daily_limit=self.daily_limit_spin.value(),
                    delay_seconds=self.delay_spin.value(),
                    rotation_weight=self.weight_spin.value(),
                    is_enabled=self.enabled_cb.isChecked(),
                )
                saved_id = acc.id
            else:
                acc = EmailAccountService.create_account(
                    account_name=name,
                    email_address=email,
                    sender_name=sender_name,
                    smtp_host=host,
                    smtp_port=port,
                    smtp_security=security,
                    smtp_username=user,
                    password=pwd,
                    daily_limit=self.daily_limit_spin.value(),
                    delay_seconds=self.delay_spin.value(),
                    rotation_weight=self.weight_spin.value(),
                    is_enabled=self.enabled_cb.isChecked(),
                )
                saved_id = acc.id

            self.account_saved.emit(saved_id)
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Could not save account: {e}")
