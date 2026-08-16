"""Modal dialog for pasting multiple leads."""

from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QFrame,
    QScrollArea,
    QWidget,
)
from domain_mailer.services.parser import parse_pasted_leads
from domain_mailer.services.lead_service import LeadService

class PasteLeadsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Paste Leads")
        self.setMinimumSize(560, 480)
        self._init_ui()

    def _init_ui(self):
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(28, 28, 28, 28)
        self.layout.setSpacing(16)

        title = QLabel("Paste Leads")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        self.layout.addWidget(title)

        hint = QLabel(
            "Paste one lead per line. Supported formats:\n"
            "• john@example.com\n"
            "• John Smith, john@example.com, ABC Ltd"
        )
        hint.setStyleSheet("font-size: 13px; color: #64748B; line-height: 1.4;")
        self.layout.addWidget(hint)

        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText(
            "john@example.com\nSarah Connor, sarah@cyberdyne.com, Cyberdyne Systems\nAlex Ray, alex@startup.io"
        )
        self.text_edit.setMinimumHeight(220)
        self.layout.addWidget(self.text_edit)

        # Result box (shown after import)
        self.result_frame = QFrame()
        self.result_frame.setStyleSheet("background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 12px;")
        self.result_layout = QVBoxLayout(self.result_frame)
        self.result_label = QLabel("")
        self.result_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.result_layout.addWidget(self.result_label)

        self.issues_label = QLabel("")
        self.issues_label.setStyleSheet("font-size: 12px; color: #DC2626; margin-top: 4px;")
        self.issues_label.setVisible(False)
        self.result_layout.addWidget(self.issues_label)

        self.result_frame.setVisible(False)
        self.layout.addWidget(self.result_frame)

        # Buttons
        self.btn_layout = QHBoxLayout()
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setProperty("class", "btn-secondary")
        self.cancel_btn.clicked.connect(self.reject)
        self.btn_layout.addWidget(self.cancel_btn)

        self.btn_layout.addStretch()

        self.import_btn = QPushButton("Import Leads")
        self.import_btn.setProperty("class", "btn-primary")
        self.import_btn.clicked.connect(self._handle_import)
        self.btn_layout.addWidget(self.import_btn)

        self.layout.addLayout(self.btn_layout)

    def _handle_import(self):
        content = self.text_edit.toPlainText().strip()
        if not content:
            return

        parse_result = parse_pasted_leads(content)
        insert_result = LeadService.batch_insert_leads(parse_result.leads)

        added = insert_result["added"]
        skipped = insert_result["skipped_duplicates"]
        errors = parse_result.errors + insert_result["errors"]

        msg_parts = [f"{added} lead{'s' if added != 1 else ''} added."]
        if skipped > 0:
            msg_parts.append(f"{skipped} duplicate{'s' if skipped != 1 else ''} skipped.")
        if errors:
            msg_parts.append(f"{len(errors)} row{'s' if len(errors) != 1 else ''} could not be added.")

        self.result_label.setText(" • ".join(msg_parts))
        if errors:
            self.issues_label.setText("\n".join(errors[:5]) + ("..." if len(errors) > 5 else ""))
            self.issues_label.setVisible(True)
        else:
            self.issues_label.setVisible(False)

        self.result_frame.setVisible(True)
        self.import_btn.setText("Done")
        self.import_btn.clicked.disconnect()
        self.import_btn.clicked.connect(self.accept)
