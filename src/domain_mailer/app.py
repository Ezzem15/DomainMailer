"""Application entry point, Qt initialization, safe rotating logging, and global exception handling."""

from __future__ import annotations
import sys
import os
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from domain_mailer.config import APP_NAME, APP_VERSION, LOG_PATH, get_app_data_dir
from domain_mailer.database.session import init_db
from domain_mailer.ui.main_window import MainWindow
from domain_mailer.ui.theme import APP_STYLESHEET

logger = logging.getLogger("domain_mailer")


def setup_logging() -> None:
    """Configure rotating file logging with maximum 5 MB per file and 3 rolling backups."""
    log_dir = LOG_PATH.parent
    log_dir.mkdir(parents=True, exist_ok=True)

    root_logger = logging.getLogger("domain_mailer")
    root_logger.setLevel(logging.INFO)

    # File handler with rotation
    file_handler = RotatingFileHandler(
        str(LOG_PATH),
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding="utf-8",
    )
    file_fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler.setFormatter(file_fmt)
    file_handler.setLevel(logging.INFO)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(file_fmt)
    console_handler.setLevel(logging.INFO)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    logger.info("==========================================")
    logger.info("Starting %s v%s on Python %s", APP_NAME, APP_VERSION, sys.version)
    logger.info("App Data Directory: %s", get_app_data_dir())
    logger.info("==========================================")


def setup_exception_hook() -> None:
    """Catch unhandled exceptions, log them, and prevent hard application crashes."""
    original_excepthook = sys.excepthook

    def custom_excepthook(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            original_excepthook(exc_type, exc_value, exc_traceback)
            return

        logger.error(
            "Unhandled top-level exception:",
            exc_info=(exc_type, exc_value, exc_traceback),
        )

        try:
            app = QApplication.instance()
            if app:
                err_msg = f"An unexpected error occurred:\n\n{exc_value}\n\nDetails have been written to the application log."
                QMessageBox.critical(None, "Application Error", err_msg)
        except Exception:
            pass

    sys.excepthook = custom_excepthook


def create_app() -> tuple[QApplication, MainWindow]:
    setup_logging()
    setup_exception_hook()

    # High DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    # Initialize SQLite database schema & migrations
    init_db()

    app = QApplication(sys.argv)
    app.setApplicationName("DomainMailer")
    app.setApplicationVersion(APP_VERSION)
    app.setStyleSheet(APP_STYLESHEET)

    window = MainWindow()
    return app, window


def main():
    app, window = create_app()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
