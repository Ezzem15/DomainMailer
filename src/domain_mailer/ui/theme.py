"""UI Theme and Style Sheet for DomainMailer (Windows Desktop styling)."""

APP_STYLESHEET = """
QMainWindow {
    background-color: #F8FAFC;
}

QWidget {
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif;
    font-size: 14px;
    color: #1E293B;
}

/* Sidebar */
#Sidebar {
    background-color: #0F172A;
    border-right: 1px solid #1E293B;
    min-width: 240px;
    max-width: 240px;
}

#SidebarTitle {
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 700;
    padding: 24px 20px 16px 20px;
}

#SidebarSubtitle {
    color: #94A3B8;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    padding: 0px 20px 16px 20px;
}

QPushButton.nav-button {
    text-align: left;
    padding: 12px 20px;
    border-radius: 8px;
    border: none;
    font-size: 14px;
    font-weight: 500;
    color: #94A3B8;
    background-color: transparent;
    margin: 3px 12px;
}

QPushButton.nav-button:hover {
    background-color: #1E293B;
    color: #F8FAFC;
}

QPushButton.nav-button:checked, QPushButton.nav-button.active {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}

/* Content Area */
#ContentArea {
    background-color: #F8FAFC;
    padding: 32px 40px;
}

/* Page Headers */
QLabel.page-title {
    font-size: 24px;
    font-weight: 700;
    color: #0F172A;
}

QLabel.page-subtitle {
    font-size: 14px;
    color: #64748B;
    margin-top: 4px;
    margin-bottom: 24px;
}

/* Cards */
QFrame.card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 24px;
}

/* Buttons */
QPushButton.btn-primary {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #2563EB;
    border-radius: 8px;
    padding: 10px 20px;
    font-weight: 600;
    font-size: 14px;
}

QPushButton.btn-primary:hover {
    background-color: #1D4ED8;
    border-color: #1D4ED8;
}

QPushButton.btn-primary:disabled {
    background-color: #94A3B8;
    border-color: #94A3B8;
}

QPushButton.btn-secondary {
    background-color: #FFFFFF;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 10px 18px;
    font-weight: 500;
    font-size: 14px;
}

QPushButton.btn-secondary:hover {
    background-color: #F1F5F9;
    border-color: #94A3B8;
}

QPushButton.btn-destructive {
    background-color: #FEE2E2;
    color: #DC2626;
    border: 1px solid #FECACA;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 500;
}

QPushButton.btn-destructive:hover {
    background-color: #FCA5A5;
}

/* Inputs */
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 10px 14px;
    color: #0F172A;
    selection-background-color: #2563EB;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    border: 1.5px solid #2563EB;
}

QComboBox::drop-down {
    border: none;
    padding-right: 12px;
}

/* Table */
QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    gridline-color: #F1F5F9;
    selection-background-color: #EFF6FF;
    selection-color: #1E293B;
}

QHeaderView::section {
    background-color: #F8FAFC;
    color: #475569;
    padding: 12px 16px;
    border: none;
    border-bottom: 1px solid #E2E8F0;
    font-weight: 600;
    font-size: 12px;
    text-transform: uppercase;
}

/* Status Badges */
QLabel.status-new {
    background-color: #DBEAFE;
    color: #1E40AF;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 600;
}

QLabel.status-contacted {
    background-color: #FEF3C7;
    color: #92400E;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 600;
}

QLabel.status-interested {
    background-color: #DCFCE7;
    color: #166534;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 600;
}

/* Dialogs */
QDialog {
    background-color: #FFFFFF;
}
"""
