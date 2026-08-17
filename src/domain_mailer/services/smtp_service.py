"""SMTP Service for secure connection testing, credential validation, and test email sending."""

from __future__ import annotations
import re
import ssl
import socket
import logging
import smtplib
from typing import Optional, Tuple
from email.mime.text import MIMEText
from email.header import Header
from email.utils import formataddr, formatdate, make_msgid

logger = logging.getLogger("domain_mailer.smtp")

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

class SMTPServiceError(Exception):
    """Base exception for SMTP service operations."""
    pass

class ConfigurationError(SMTPServiceError):
    pass

class AuthenticationError(SMTPServiceError):
    pass

class ConnectionError(SMTPServiceError):
    pass

class TemporarySMTPError(SMTPServiceError):
    pass

class PermanentSMTPError(SMTPServiceError):
    pass


class SMTPService:
    @staticmethod
    def validate_header_value(name: str, value: str) -> None:
        """Prevent CR/LF header injection attacks."""
        if "\r" in value or "\n" in value:
            raise ConfigurationError(f"Invalid character in email header '{name}'. CR/LF characters are not allowed.")

    @staticmethod
    def validate_email_address(email: str) -> bool:
        """Validate email address format."""
        if not email or not isinstance(email, str):
            return False
        return bool(EMAIL_REGEX.match(email.strip()))

    @classmethod
    def test_connection(
        cls,
        host: str,
        port: int,
        security: str,
        username: str,
        password: str,
        timeout: int = 10,
    ) -> Tuple[bool, str]:
        """
        Verify SMTP host reachability, security negotiation, and authentication.
        Does NOT send an email message.
        """
        host = (host or "").strip()
        username = (username or "").strip()
        security = (security or "STARTTLS").strip()

        if not host:
            return False, "SMTP Host is required."
        if not port or port <= 0 or port > 65535:
            return False, "Invalid SMTP Port number."

        logger.info("Testing SMTP connection: host=%s, port=%d, security=%s, user=%s", host, port, security, username)

        server = None
        try:
            if security == "SSL/TLS":
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(host, port, context=context, timeout=timeout)
            else:
                server = smtplib.SMTP(host, port, timeout=timeout)
                if security == "STARTTLS":
                    server.ehlo()
                    if not server.has_extn("STARTTLS"):
                        return False, "The SMTP server does not support STARTTLS."
                    context = ssl.create_default_context()
                    server.starttls(context=context)
                    server.ehlo()
                else:
                    server.ehlo()

            if username and password:
                server.login(username, password)

            try:
                server.quit()
            except Exception:
                pass

            logger.info("SMTP connection test succeeded for %s@%s", username, host)
            return True, f"Connection successful. SMTP authentication succeeded for {username or host}."

        except smtplib.SMTPAuthenticationError as e:
            logger.warning("SMTP Authentication failed for %s: %s", username, e.smtp_error)
            return False, "Authentication failed. Check your email address and app password."
        except smtplib.SMTPConnectError:
            logger.warning("SMTP Connect failed for %s:%d", host, port)
            return False, "Could not connect to the SMTP server. Check the host and port."
        except smtplib.SMTPHeloError:
            return False, "The SMTP server refused the HELO/EHLO greeting."
        except (socket.timeout, TimeoutError):
            logger.warning("SMTP Timeout for %s:%d", host, port)
            return False, "Connection timed out. The server did not respond in time."
        except (socket.gaierror, ConnectionRefusedError, OSError) as e:
            logger.warning("SMTP Connection error for %s:%d: %s", host, port, str(e))
            return False, "Could not connect to the SMTP server. Please verify your internet connection and SMTP host/port."
        except smtplib.SMTPResponseException as e:
            code = e.smtp_code
            if 400 <= code < 500:
                return False, f"Temporary SMTP server error ({code}): {e.smtp_error.decode('utf-8', errors='ignore') if isinstance(e.smtp_error, bytes) else e.smtp_error}"
            return False, f"SMTP server error ({code}): {e.smtp_error.decode('utf-8', errors='ignore') if isinstance(e.smtp_error, bytes) else e.smtp_error}"
        except Exception as e:
            logger.error("Unexpected SMTP error: %s", str(e))
            return False, f"Connection failed: {type(e).__name__}"
        finally:
            if server:
                try:
                    server.close()
                except Exception:
                    pass

    @classmethod
    def send_email(
        cls,
        host: str,
        port: int,
        security: str,
        username: str,
        password: str,
        sender_name: str,
        from_email: str,
        to_email: str,
        subject: str,
        body: str,
        custom_msg_id: Optional[str] = None,
        timeout: int = 15,
    ) -> Tuple[bool, str, Optional[str], str]:
        """
        Send a production or campaign transactional cold email message via SMTP.
        Returns:
            (success: bool, user_message: str, smtp_message_id: Optional[str], error_category: str)
            error_category is one of: 'None', 'Authentication', 'Permanent', 'Temporary', 'Connection', 'Configuration', 'Uncertain'
        """
        host = (host or "").strip()
        from_email = (from_email or "").strip()
        to_email = (to_email or "").strip()
        sender_name = (sender_name or "").strip()
        subject = (subject or "").strip()
        security = (security or "STARTTLS").strip()

        # Validation
        if not host:
            return False, "SMTP Host is required.", None, "Configuration"
        if not cls.validate_email_address(from_email):
            return False, f"Invalid sender email address: '{from_email}'", None, "Configuration"
        if not cls.validate_email_address(to_email):
            return False, f"Invalid recipient email address: '{to_email}'", None, "Permanent"

        try:
            cls.validate_header_value("From Name", sender_name)
            cls.validate_header_value("From Email", from_email)
            cls.validate_header_value("To Email", to_email)
            cls.validate_header_value("Subject", subject)
        except ConfigurationError as err:
            return False, str(err), None, "Configuration"

        # Build Message
        msg = MIMEText(body or "", "plain", "utf-8")
        if sender_name:
            msg["From"] = formataddr((sender_name, from_email))
        else:
            msg["From"] = from_email
        msg["To"] = to_email
        msg["Subject"] = Header(subject, "utf-8")
        msg["Date"] = formatdate(localtime=True)
        
        msg_id = custom_msg_id or make_msgid(domain=from_email.split("@")[-1] if "@" in from_email else None)
        msg["Message-ID"] = msg_id

        logger.info("Sending email to %s via %s:%d (msg_id=%s)", to_email, host, port, msg_id)

        server = None
        data_transmitted = False
        try:
            if security == "SSL/TLS":
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(host, port, context=context, timeout=timeout)
            else:
                server = smtplib.SMTP(host, port, timeout=timeout)
                if security == "STARTTLS":
                    server.ehlo()
                    if not server.has_extn("STARTTLS"):
                        return False, "The SMTP server does not support STARTTLS.", None, "Configuration"
                    context = ssl.create_default_context()
                    server.starttls(context=context)
                    server.ehlo()
                else:
                    server.ehlo()

            if username and password:
                server.login(username, password)

            # Mark data transmission start
            data_transmitted = True
            server.send_message(msg)
            try:
                server.quit()
            except Exception:
                pass

            logger.info("Email delivered successfully to %s", to_email)
            return True, f"Email sent successfully to {to_email}.", msg_id, "None"

        except smtplib.SMTPAuthenticationError as e:
            logger.warning("Authentication failed for %s: %s", from_email, str(e))
            return False, f"Authentication failed for {from_email}. Check credentials.", None, "Authentication"
        except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused) as e:
            logger.warning("SMTP Recipient/Sender Refused for %s: %s", to_email, str(e))
            return False, f"Recipient address rejected by server: {to_email}", msg_id, "Permanent"
        except smtplib.SMTPDataError as e:
            code = e.smtp_code
            err_msg = e.smtp_error.decode("utf-8", errors="ignore") if isinstance(e.smtp_error, bytes) else str(e.smtp_error)
            category = "Temporary" if 400 <= code < 500 else "Permanent"
            return False, f"SMTP Data Error ({code}): {err_msg}", msg_id, category
        except (socket.timeout, TimeoutError) as e:
            if data_transmitted:
                logger.warning("Timeout occurred AFTER data transmission for %s - marking Uncertain", to_email)
                return False, "Connection dropped after data transmission. Outcome is uncertain.", msg_id, "Uncertain"
            return False, "Connection timed out while sending email.", msg_id, "Connection"
        except (socket.gaierror, ConnectionRefusedError, OSError) as e:
            if data_transmitted:
                return False, "Connection lost after data transmission. Outcome is uncertain.", msg_id, "Uncertain"
            return False, "Could not connect to SMTP server. Verify network and host/port.", msg_id, "Connection"
        except smtplib.SMTPResponseException as e:
            code = e.smtp_code
            err_msg = e.smtp_error.decode("utf-8", errors="ignore") if isinstance(e.smtp_error, bytes) else str(e.smtp_error)
            category = "Temporary" if 400 <= code < 500 else "Permanent"
            return False, f"SMTP error ({code}): {err_msg}", msg_id, category
        except Exception as e:
            logger.error("Unexpected error sending email to %s: %s", to_email, str(e))
            if data_transmitted:
                return False, f"Transmission error after DATA ({type(e).__name__}). Outcome is uncertain.", msg_id, "Uncertain"
            return False, f"Send failed: {type(e).__name__}", msg_id, "Temporary"
        finally:
            if server:
                try:
                    server.close()
                except Exception:
                    pass

    @classmethod
    def send_test_email(
        cls,
        host: str,
        port: int,
        security: str,
        username: str,
        password: str,
        sender_name: str,
        from_email: str,
        to_email: str,
        subject: str,
        body: str,
        timeout: int = 15,
    ) -> Tuple[bool, str]:
        """
        Send a single explicit test email through the configured SMTP server.
        Uses UTF-8 plain-text MIME encoding and prevents header injection.
        """
        host = (host or "").strip()
        from_email = (from_email or "").strip()
        to_email = (to_email or "").strip()
        sender_name = (sender_name or "").strip()
        subject = (subject or "DomainMailer test email").strip()
        security = (security or "STARTTLS").strip()

        # Validation
        if not host:
            return False, "SMTP Host is required."
        if not cls.validate_email_address(from_email):
            return False, f"Invalid sender email address: '{from_email}'"
        if not cls.validate_email_address(to_email):
            return False, f"Invalid recipient email address: '{to_email}'"

        try:
            cls.validate_header_value("From Name", sender_name)
            cls.validate_header_value("From Email", from_email)
            cls.validate_header_value("To Email", to_email)
            cls.validate_header_value("Subject", subject)
        except ConfigurationError as err:
            return False, str(err)

        # Build Message
        msg = MIMEText(body or "", "plain", "utf-8")
        if sender_name:
            msg["From"] = formataddr((sender_name, from_email))
        else:
            msg["From"] = from_email
        msg["To"] = to_email
        msg["Subject"] = Header(subject, "utf-8")
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid(domain=from_email.split("@")[-1] if "@" in from_email else None)

        logger.info("Sending test email from %s to %s via %s:%d (%s)", from_email, to_email, host, port, security)

        server = None
        try:
            if security == "SSL/TLS":
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(host, port, context=context, timeout=timeout)
            else:
                server = smtplib.SMTP(host, port, timeout=timeout)
                if security == "STARTTLS":
                    server.ehlo()
                    if not server.has_extn("STARTTLS"):
                        return False, "The SMTP server does not support STARTTLS."
                    context = ssl.create_default_context()
                    server.starttls(context=context)
                    server.ehlo()
                else:
                    server.ehlo()

            if username and password:
                server.login(username, password)

            server.send_message(msg)
            try:
                server.quit()
            except Exception:
                pass

            logger.info("Test email delivered successfully to %s", to_email)
            return True, f"Test email sent successfully to {to_email}."

        except smtplib.SMTPAuthenticationError:
            logger.warning("Authentication failed when sending test email for %s", from_email)
            return False, f"Authentication failed for {from_email}. Check your email address and app password."
        except smtplib.SMTPRecipientsRefused:
            return False, f"Recipient address rejected by server: {to_email}"
        except smtplib.SMTPSenderRefused:
            return False, f"Sender address rejected by server: {from_email}"
        except (socket.timeout, TimeoutError):
            return False, "Connection timed out while sending test email."
        except (socket.gaierror, ConnectionRefusedError, OSError) as e:
            return False, "Could not connect to the SMTP server. Please verify your connection settings."
        except smtplib.SMTPResponseException as e:
            code = e.smtp_code
            err_msg = e.smtp_error.decode("utf-8", errors="ignore") if isinstance(e.smtp_error, bytes) else str(e.smtp_error)
            return False, f"SMTP server error ({code}): {err_msg}"
        except Exception as e:
            logger.error("Failed to send test email: %s", str(e))
            return False, f"Failed to send test email: {type(e).__name__}"
        finally:
            if server:
                try:
                    server.close()
                except Exception:
                    pass
