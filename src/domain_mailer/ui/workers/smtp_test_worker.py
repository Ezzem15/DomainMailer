"""Background QThread workers for non-blocking SMTP testing and test email sending."""

from __future__ import annotations
import logging
from typing import Optional
from PySide6.QtCore import QThread, Signal
from domain_mailer.services.smtp_service import SMTPService
from domain_mailer.services.email_account_service import EmailAccountService

logger = logging.getLogger("domain_mailer.workers.smtp")


class SMTPTestWorker(QThread):
    """
    Background worker for verifying SMTP connection & authentication.
    Completely offloads DNS resolution, socket connection, TLS handshake,
    and EHLO/AUTH from the Qt GUI thread.
    """
    started_testing = Signal()
    result_ready = Signal(bool, str)
    finished_testing = Signal()

    def __init__(
        self,
        host: str = "",
        port: int = 587,
        security: str = "STARTTLS",
        username: str = "",
        password: str = "",
        account_id: Optional[int] = None,
        timeout: int = 10,
        parent=None,
    ):
        super().__init__(parent)
        self.host = host
        self.port = port
        self.security = security
        self.username = username
        self.password = password
        self.account_id = account_id
        self.timeout = timeout

    def run(self):
        self.started_testing.emit()
        try:
            if self.account_id is not None:
                # Load account data outside GUI thread
                success, msg = EmailAccountService.test_account(
                    account_id=self.account_id,
                    override_password=self.password if self.password else None,
                )
            else:
                success, msg = SMTPService.test_connection(
                    host=self.host,
                    port=self.port,
                    security=self.security,
                    username=self.username,
                    password=self.password,
                    timeout=self.timeout,
                )
            self.result_ready.emit(success, msg)
        except Exception as e:
            logger.error("Unexpected error in SMTPTestWorker: %s", e)
            self.result_ready.emit(False, f"Test failed unexpectedly: {e}")
        finally:
            self.finished_testing.emit()


class TestEmailSendWorker(QThread):
    """
    Background worker for sending a single explicit test email.
    Completely offloads MIME composition, network connect, TLS, AUTH,
    and DATA transfer from the Qt GUI thread.
    """
    started_sending = Signal()
    result_ready = Signal(bool, str)
    finished_sending = Signal()

    def __init__(
        self,
        account_id: int,
        to_email: str,
        subject: str = "DomainMailer test email",
        body: str = "This is a test email from DomainMailer.",
        override_password: Optional[str] = None,
        timeout: int = 12,
        parent=None,
    ):
        super().__init__(parent)
        self.account_id = account_id
        self.to_email = to_email
        self.subject = subject
        self.body = body
        self.override_password = override_password
        self.timeout = timeout

    def run(self):
        self.started_sending.emit()
        try:
            success, msg = EmailAccountService.send_test_email(
                account_id=self.account_id,
                to_email=self.to_email,
                subject=self.subject,
                body=self.body,
                override_password=self.override_password,
            )
            self.result_ready.emit(success, msg)
        except Exception as e:
            logger.error("Unexpected error in TestEmailSendWorker: %s", e)
            self.result_ready.emit(False, f"Send test failed: {e}")
        finally:
            self.finished_sending.emit()
