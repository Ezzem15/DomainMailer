"""Modal dialog for CSV file import with automatic column header detection."""

from __future__ import annotations
import csv
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QComboBox,
    QFrame,
    QGridLayout,
)
from domain_mailer.services.parser import detect_csv_headers, parse_csv_content
from domain_mailer.services.lead_service import LeadService

class CsvImportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Import CSV Leads")
        self.setMinimumSize(540, 420)
        self.file_path = None
        self.csv_text = ""
        self.headers = []
        self._init_ui()

    def _init_ui(self):
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(28, 28, 28, 28)
        self.layout.setSpacing(16)

        title = QLabel("Import Leads from CSV")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #0F172A;")
        self.layout.addWidget(title)

        subtitle = QLabel("Select a .csv file. Column headers are automatically detected.")
        subtitle.setStyleSheet("font-size: 13px; color: #64748B;")
        self.layout.addWidget(subtitle)

        # File Select Box
        file_box = QFrame()
        file_box.setStyleSheet("background-color: #F8FAFC; border: 1px dashed #CBD5E1; border-radius: 8px; padding: 20px;")
        fb_layout = QVBoxLayout(file_box)
        fb_layout.setAlignment(Qt.AlignCenter)

        self.file_label = QLabel("No file selected")
        self.file_label.setStyleSheet("color: #64748B; font-weight: 500; margin-bottom: 8px;")
        fb_layout.addWidget(self.file_label, alignment=Qt.AlignCenter)

        self.browse_btn = QPushButton("Choose CSV File")
        self.browse_btn.setProperty("class", "btn-secondary")
        self.browse_btn.clicked.connect(self._handle_browse)
        fb_layout.addWidget(self.browse_btn, alignment=Qt.AlignCenter)

        self.layout.addWidget(file_box)

        # Column Mapping Section (only shown if needed)
        self.mapping_frame = QFrame()
        self.mapping_frame.setStyleSheet("background-color: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px;")
        self.mapping_layout = QGridLayout(self.mapping_frame)

        self.email_combo = QComboBox()
        self.first_name_combo = QComboBox()
        self.last_name_combo = QComboBox()
        self.company_combo = QComboBox()

        self.mapping_layout.addWidget(QLabel("Email Column *:"), 0, 0)
        self.mapping_layout.addWidget(self.email_combo, 0, 1)
        self.mapping_layout.addWidget(QLabel("First Name:"), 1, 0)
        self.mapping_layout.addWidget(self.first_name_combo, 1, 1)
        self.mapping_layout.addWidget(QLabel("Last Name:"), 2, 0)
        self.mapping_layout.addWidget(self.last_name_combo, 2, 1)
        self.mapping_layout.addWidget(QLabel("Company:"), 3, 0)
        self.mapping_layout.addWidget(self.company_combo, 3, 1)

        self.mapping_frame.setVisible(False)
        self.layout.addWidget(self.mapping_frame)

        # Result display
        self.result_label = QLabel("")
        self.result_label.setStyleSheet("font-size: 13px; font-weight: 600; color: #166534;")
        self.result_label.setVisible(False)
        self.layout.addWidget(self.result_label)

        # Buttons
        self.btn_layout = QHBoxLayout()
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setProperty("class", "btn-secondary")
        self.cancel_btn.clicked.connect(self.reject)
        self.btn_layout.addWidget(self.cancel_btn)

        self.btn_layout.addStretch()

        self.import_btn = QPushButton("Import Leads")
        self.import_btn.setProperty("class", "btn-primary")
        self.import_btn.setEnabled(False)
        self.import_btn.clicked.connect(self._handle_import)
        self.btn_layout.addWidget(self.import_btn)

        self.layout.addLayout(self.btn_layout)

    def _handle_browse(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Select CSV File", "", "CSV Files (*.csv);;All Files (*)")
        if not file_path:
            return

        self.file_path = file_path
        self.file_label.setText(Path(file_path).name)

        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                self.csv_text = f.read()

            import io
            reader = csv.reader(io.StringIO(self.csv_text.strip()))
            self.headers = next(reader, [])
            
            detected = detect_csv_headers(self.headers)
            self._setup_mapping_combos(detected)

            # If email column was automatically detected, keep mapping hidden or show preview
            if "email" in detected:
                self.mapping_frame.setVisible(False)
                self.import_btn.setEnabled(True)
            else:
                self.mapping_frame.setVisible(True)
                self.import_btn.setEnabled(True)

        except Exception as e:
            self.result_label.setText(f"Error reading file: {e}")
            self.result_label.setStyleSheet("color: #DC2626;")
            self.result_label.setVisible(True)

    def _setup_mapping_combos(self, detected: dict[str, str]):
        combos = [
            (self.email_combo, detected.get("email")),
            (self.first_name_combo, detected.get("first_name")),
            (self.last_name_combo, detected.get("last_name")),
            (self.company_combo, detected.get("company")),
        ]

        for combo, auto_val in combos:
            combo.clear()
            combo.addItem("-- Select Column --", "")
            for h in self.headers:
                combo.addItem(h, h)
            if auto_val:
                combo.setCurrentText(auto_val)

    def _handle_import(self):
        if not self.csv_text:
            return

        mapping = {
            "email": self.email_combo.currentData(),
            "first_name": self.first_name_combo.currentData(),
            "last_name": self.last_name_combo.currentData(),
            "company": self.company_combo.currentData(),
        }

        parse_res = parse_csv_content(self.csv_text, column_mapping=mapping)
        if not parse_res.leads:
            self.result_label.setText("No valid leads found in CSV.")
            self.result_label.setStyleSheet("color: #DC2626;")
            self.result_label.setVisible(True)
            return

        insert_res = LeadService.batch_insert_leads(parse_res.leads)
        added = insert_res["added"]
        skipped = insert_res["skipped_duplicates"]

        self.result_label.setText(f"{added} leads added. {skipped} duplicates skipped.")
        self.result_label.setStyleSheet("color: #166534; font-weight: 600;")
        self.result_label.setVisible(True)

        self.import_btn.setText("Done")
        self.import_btn.clicked.disconnect()
        self.import_btn.clicked.connect(self.accept)
