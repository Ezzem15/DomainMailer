"""Application entry point and Qt initialization."""

from __future__ import annotations
import sys
from PySide6.QtWidgets import QApplication
from domain_mailer.config import init_db if hasattr(sys.modules.get('domain_mailer.config', None), 'init_db') else None
from domain_mailer.database.session import init_db
from domain_mailer.ui.main_window import MainWindow
from domain_mailer.ui.theme import APP_STYLESHEET

def create_app() -> tuple[QApplication, MainWindow]:
    # Initialize database
    init_db()

    app = QApplication(sys.argv)
    app.setApplicationName("DomainMailer")
    app.setStyleSheet(APP_STYLESHEET)

    window = MainWindow()
    return app, window

def main():
    app, window = create_app()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
