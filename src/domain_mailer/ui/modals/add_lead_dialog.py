"""Modal dialog for adding or editing a single lead."""

from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QComboBox,
    QMessageBox,
)
from domain_mailer.database.models import LeadStatus
from domain_mailer.services.lead_service import LeadService, DuplicateLeadError, InvalidEmailError

class AddLeadDialog(QDialog):
    def __init__(self, parent=None, lead=None):
        super().__init__(parent)
        self.lead = lead
        self.setWindowTitle("Edit Lead" if lead else "Add Lead")
        self.setFixedWidth(460)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(16)

        title = QLabel("Edit Lead" if self.lead else "Add One Lead")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A; margin-bottom: 8px;")
        layout.addWidget(title)

        # First Name
        fn_label = QLabel("First Name")
        fn_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.first_name_input = QLineEdit()
        self.first_name_input.setPlaceholderText("John")
        if self.lead and self.lead.first_name:
            self.first_name_input.setText(self.lead.first_name)
        layout.addWidget(fn_label)
        layout.addWidget(self.first_name_input)

        # Last Name
        ln_label = QLabel("Last Name")
        ln_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.last_name_input = QLineEdit()
        self.last_name_input.setPlaceholderText("Smith")
        if self.lead and self.lead.last_name:
            self.last_name_input.setText(self.lead.last_name)
        layout.addWidget(ln_label)
        layout.addWidget(self.last_name_input)

        # Email (Required)
        email_label = QLabel("Email Address *")
        email_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("john@example.com")
        if self.lead:
            self.email_input.setText(self.lead.email)
        layout.addWidget(email_label)
        layout.addWidget(self.email_input)

        # Company
        co_label = QLabel("Company")
        co_label.setStyleSheet("font-weight: 600; color: #334155;")
        self.company_input = QLineEdit()
        self.company_input.setPlaceholderText("Acme Inc.")
        if self.lead and self.lead.company:
            self.company_input.setText(self.lead.company)
        layout.addWidget(co_label)
        layout.addWidget(self.company_input)

        # Status (if editing)
        if self.lead:
            st_label = QLabel("Status")
            st_label.setStyleSheet("font-weight: 600; color: #334155;")
            self.status_combo = QComboBox()
            for s in LeadStatus:
                self.status_combo.addItem(s.value, s)
            current_status = self.lead.status.value if hasattr(self.lead.status, "value") else str(self.lead.status)
            self.status_combo.setCurrentText(current_status)
            layout.addWidget(st_label)
            layout.addWidget(self.status_combo)

        # Error display label
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #DC2626; font-size: 13px;")
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        # Buttons
        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setProperty("class", "btn-secondary")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        save_btn = QPushButton("Save Changes" if self.lead else "Add Lead")
        save_btn.setProperty("class", "btn-primary")
        save_btn.clicked.connect(self._handle_save)
        btn_layout.addWidget(save_btn)

        layout.addSpacing(12)
        layout.addLayout(btn_layout)

    def _handle_save(self):
        email = self.email_input.text().strip()
        first_name = self.first_name_input.text().strip()
        last_name = self.last_name_input.text().strip()
        company = self.company_input.text().strip()

        if not email:
            self.error_label.setText("Please enter an email address.")
            self.error_label.setVisible(True)
            return

        try:
            if self.lead:
                status = self.status_combo.currentData()
                LeadService.update_lead(
                    lead_id=self.lead.id,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    company=company,
                    status=status,
                )
            else:
                LeadService.create_lead(
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    company=company,
                )
            self.accept()
        except DuplicateLeadError:
            self.error_label.setText("This email already exists.")
            self.error_label.setVisible(True)
        except InvalidEmailError:
            self.error_label.setText("Please enter a valid email.")
            self.error_label.setVisible(True)
        except Exception as e:
            self.error_label.setText(str(e))
            self.error_label.setVisible(True)
