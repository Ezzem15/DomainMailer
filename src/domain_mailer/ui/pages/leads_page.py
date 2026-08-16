"""Leads management page for DomainMailer."""

from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QFrame,
    QMessageBox,
    QSpacerItem,
    QSizePolicy,
)
from domain_mailer.database.models import Lead, LeadStatus
from domain_mailer.services.lead_service import LeadService
from domain_mailer.ui.modals.add_lead_dialog import AddLeadDialog
from domain_mailer.ui.modals.paste_leads_dialog import PasteLeadsDialog
from domain_mailer.ui.modals.csv_import_dialog import CsvImportDialog

class LeadsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.leads: list[Lead] = []
        self._init_ui()
        self.refresh_leads()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)

        # Header Row
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Leads")
        title.setProperty("class", "page-title")
        subtitle = QLabel("Manage your domain buyer prospect list")
        subtitle.setProperty("class", "page-subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header_layout.addLayout(title_box)

        header_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        # Action Buttons
        paste_btn = QPushButton("📋 Paste Leads")
        paste_btn.setProperty("class", "btn-secondary")
        paste_btn.clicked.connect(self._open_paste_leads)
        header_layout.addWidget(paste_btn)

        csv_btn = QPushButton("📁 Import CSV")
        csv_btn.setProperty("class", "btn-secondary")
        csv_btn.clicked.connect(self._open_csv_import)
        header_layout.addWidget(csv_btn)

        add_btn = QPushButton("+ Add Lead")
        add_btn.setProperty("class", "btn-primary")
        add_btn.clicked.connect(self._open_add_lead)
        header_layout.addWidget(add_btn)

        layout.addLayout(header_layout)

        # Search Bar
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search leads by name, email, or company...")
        self.search_input.setMinimumHeight(40)
        self.search_input.textChanged.connect(self._handle_search)
        search_layout.addWidget(self.search_input)
        layout.addLayout(search_layout)

        # Leads Table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Name", "Email", "Company", "Status", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)

        layout.addWidget(self.table)

    def refresh_leads(self, search_term: str = ""):
        self.leads = LeadService.get_all_leads(search=search_term)
        self.table.setRowCount(len(self.leads))

        for row, lead in enumerate(self.leads):
            # Name
            name_item = QTableWidgetItem(lead.full_name or "—")
            name_item.setFlags(name_item.flags() ^ Qt.ItemIsEditable)
            self.table.setItem(row, 0, name_item)

            # Email
            email_item = QTableWidgetItem(lead.email)
            email_item.setFlags(email_item.flags() ^ Qt.ItemIsEditable)
            self.table.setItem(row, 1, email_item)

            # Company
            comp_item = QTableWidgetItem(lead.company or "—")
            comp_item.setFlags(comp_item.flags() ^ Qt.ItemIsEditable)
            self.table.setItem(row, 2, comp_item)

            # Status Badge
            status_val = lead.status.value if hasattr(lead.status, "value") else str(lead.status)
            status_widget = QWidget()
            s_layout = QHBoxLayout(status_widget)
            s_layout.setContentsMargins(8, 4, 8, 4)
            badge = QLabel(status_val)
            badge.setAlignment(Qt.AlignCenter)
            
            # Badge styling
            if status_val == "New":
                badge.setStyleSheet("background-color: #DBEAFE; color: #1E40AF; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: 12px;")
            elif status_val in ("Contacted", "Replied"):
                badge.setStyleSheet("background-color: #FEF3C7; color: #92400E; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: 12px;")
            elif status_val == "Interested":
                badge.setStyleSheet("background-color: #DCFCE7; color: #166534; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: 12px;")
            else:
                badge.setStyleSheet("background-color: #F1F5F9; color: #475569; border-radius: 4px; padding: 2px 8px; font-weight: 600; font-size: 12px;")

            s_layout.addWidget(badge)
            self.table.setCellWidget(row, 3, status_widget)

            # Actions (Edit, Delete)
            actions_widget = QWidget()
            a_layout = QHBoxLayout(actions_widget)
            a_layout.setContentsMargins(4, 4, 4, 4)
            a_layout.setSpacing(6)

            edit_btn = QPushButton("Edit")
            edit_btn.setProperty("class", "btn-secondary")
            edit_btn.setFixedHeight(28)
            edit_btn.clicked.connect(lambda _, l=lead: self._edit_lead(l))
            a_layout.addWidget(edit_btn)

            del_btn = QPushButton("Delete")
            del_btn.setProperty("class", "btn-destructive")
            del_btn.setFixedHeight(28)
            del_btn.clicked.connect(lambda _, l=lead: self._delete_lead(l))
            a_layout.addWidget(del_btn)

            self.table.setCellWidget(row, 4, actions_widget)
            self.table.setRowHeight(row, 48)

    def _handle_search(self, text: str):
        self.refresh_leads(search_term=text)

    def _open_add_lead(self):
        dlg = AddLeadDialog(self)
        if dlg.exec() == AddLeadDialog.Accepted:
            self.refresh_leads()

    def _edit_lead(self, lead: Lead):
        dlg = AddLeadDialog(self, lead=lead)
        if dlg.exec() == AddLeadDialog.Accepted:
            self.refresh_leads()

    def _delete_lead(self, lead: Lead):
        reply = QMessageBox.question(
            self,
            "Delete Lead",
            f"Are you sure you want to remove {lead.email}?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            LeadService.delete_lead(lead.id)
            self.refresh_leads()

    def _open_paste_leads(self):
        dlg = PasteLeadsDialog(self)
        if dlg.exec() == PasteLeadsDialog.Accepted:
            self.refresh_leads()

    def _open_csv_import(self):
        dlg = CsvImportDialog(self)
        if dlg.exec() == CsvImportDialog.Accepted:
            self.refresh_leads()
