"""Email Account Service for managing SMTP configurations, secure credentials, presets, and safety limits."""

from __future__ import annotations
import logging
from datetime import datetime, timedelta
from typing import Any, Optional, Tuple, List
from sqlalchemy import select, func, delete
from domain_mailer.database.models import (
    EmailAccount,
    EmailAccountUsage,
    CampaignSendingSettings,
    CampaignSendingAccount,
)
from domain_mailer.database.session import get_db
from domain_mailer.services.smtp_service import SMTPService

logger = logging.getLogger("domain_mailer.accounts")

KEYRING_SERVICE_NAME = "DomainMailer.smtp"

# In-memory fallback dictionary for test or headless environments where system keyring is unavailable
_IN_MEMORY_KEYRING: dict[str, str] = {}

SMTP_PRESETS = [
    {
        "id": "custom",
        "name": "Custom SMTP",
        "host": "",
        "port": 587,
        "security": "STARTTLS",
    },
    {
        "id": "gmail",
        "name": "Gmail",
        "host": "smtp.gmail.com",
        "port": 587,
        "security": "STARTTLS",
    },
    {
        "id": "outlook",
        "name": "Outlook / Office 365",
        "host": "smtp.office365.com",
        "port": 587,
        "security": "STARTTLS",
    },
    {
        "id": "sendgrid",
        "name": "SendGrid",
        "host": "smtp.sendgrid.net",
        "port": 587,
        "security": "STARTTLS",
    },
    {
        "id": "mailgun",
        "name": "Mailgun",
        "host": "smtp.mailgun.org",
        "port": 587,
        "security": "STARTTLS",
    },
    {
        "id": "ses",
        "name": "Amazon SES",
        "host": "email-smtp.us-east-1.amazonaws.com",
        "port": 587,
        "security": "STARTTLS",
    },
    {
        "id": "zoho",
        "name": "Zoho Mail",
        "host": "smtp.zoho.com",
        "port": 465,
        "security": "SSL/TLS",
    },
    {
        "id": "yahoo",
        "name": "Yahoo Mail",
        "host": "smtp.mail.yahoo.com",
        "port": 465,
        "security": "SSL/TLS",
    },
]


class EmailAccountService:
    # -------------------------------------------------------------------------
    # Keyring Credential Management
    # -------------------------------------------------------------------------
    @staticmethod
    def get_password(account_id: int) -> str:
        """Retrieve account SMTP password from system keyring."""
        key = str(account_id)
        try:
            import keyring
            pw = keyring.get_password(KEYRING_SERVICE_NAME, key)
            if pw is not None:
                return pw
        except Exception as e:
            logger.debug("Keyring access error for account %d: %s", account_id, str(e))
        return _IN_MEMORY_KEYRING.get(key, "")

    @staticmethod
    def set_password(account_id: int, password: str) -> None:
        """Store account SMTP password securely in system keyring."""
        key = str(account_id)
        try:
            import keyring
            keyring.set_password(KEYRING_SERVICE_NAME, key, password)
        except Exception as e:
            logger.debug("Keyring store error for account %d: %s", account_id, str(e))
        _IN_MEMORY_KEYRING[key] = password

    @staticmethod
    def delete_password(account_id: int) -> None:
        """Delete account SMTP password from keyring."""
        key = str(account_id)
        try:
            import keyring
            keyring.delete_password(KEYRING_SERVICE_NAME, key)
        except Exception:
            pass
        _IN_MEMORY_KEYRING.pop(key, None)

    # -------------------------------------------------------------------------
    # Account CRUD
    # -------------------------------------------------------------------------
    @staticmethod
    def create_account(
        account_name: str,
        sender_name: str,
        email_address: str,
        smtp_host: str,
        smtp_port: int = 587,
        smtp_security: str = "STARTTLS",
        smtp_username: str = "",
        password: str = "",
        daily_limit: int = 30,
        hourly_limit: int = 10,
        minimum_delay_seconds: int = 60,
        delay_seconds: Optional[int] = None,
        is_enabled: bool = True,
        rotation_weight: int = 10,
        db_path: str | None = None,
    ) -> EmailAccount:
        """Create and persist a new Email Account with secure keyring password."""
        effective_delay = delay_seconds if delay_seconds is not None else minimum_delay_seconds
        account_name = (account_name or "").strip()
        sender_name = (sender_name or "").strip()
        email_address = (email_address or "").strip().lower()
        smtp_host = (smtp_host or "").strip()
        smtp_username = (smtp_username or email_address).strip()
        smtp_security = (smtp_security or "STARTTLS").strip()

        if not account_name:
            raise ValueError("Account Name is required.")
        if not email_address or not SMTPService.validate_email_address(email_address):
            raise ValueError(f"Invalid email address: '{email_address}'.")
        if not smtp_host:
            raise ValueError("SMTP Host is required.")
        if smtp_port <= 0 or smtp_port > 65535:
            raise ValueError("SMTP Port must be between 1 and 65535.")
        if daily_limit <= 0:
            raise ValueError("Daily limit must be at least 1.")
        if hourly_limit <= 0:
            raise ValueError("Hourly limit must be at least 1.")
        if minimum_delay_seconds < 0:
            raise ValueError("Minimum delay cannot be negative.")
        if rotation_weight <= 0:
            rotation_weight = 10

        with get_db(db_path) as db:
            # Check for duplicate email
            existing = db.scalar(
                select(EmailAccount).where(EmailAccount.email_address == email_address)
            )
            if existing:
                raise ValueError(f"An email account with '{email_address}' already exists.")

            account = EmailAccount(
                account_name=account_name,
                sender_name=sender_name or account_name,
                email_address=email_address,
                smtp_host=smtp_host,
                smtp_port=smtp_port,
                smtp_security=smtp_security,
                smtp_username=smtp_username,
                daily_limit=daily_limit,
                hourly_limit=hourly_limit,
                minimum_delay_seconds=minimum_delay_seconds,
                is_enabled=is_enabled,
                rotation_weight=rotation_weight,
            )
            db.add(account)
            db.flush()
            db.refresh(account)
            acc_id = account.id

        # Save password securely
        if password:
            EmailAccountService.set_password(acc_id, password)

        with get_db(db_path) as db:
            return db.get(EmailAccount, acc_id)

    @staticmethod
    def update_account(
        account_id: int,
        account_name: Optional[str] = None,
        sender_name: Optional[str] = None,
        email_address: Optional[str] = None,
        smtp_host: Optional[str] = None,
        smtp_port: Optional[int] = None,
        smtp_security: Optional[str] = None,
        smtp_username: Optional[str] = None,
        password: Optional[str] = None,
        daily_limit: Optional[int] = None,
        hourly_limit: Optional[int] = None,
        minimum_delay_seconds: Optional[int] = None,
        delay_seconds: Optional[int] = None,
        is_enabled: Optional[bool] = None,
        rotation_weight: Optional[int] = None,
        db_path: str | None = None,
    ) -> Optional[EmailAccount]:
        """Update existing email account properties and optionally update password in keyring."""
        effective_delay = delay_seconds if delay_seconds is not None else minimum_delay_seconds
        with get_db(db_path) as db:
            account = db.get(EmailAccount, account_id)
            if not account:
                return None

            if account_name is not None:
                name_str = account_name.strip()
                if not name_str:
                    raise ValueError("Account Name cannot be empty.")
                account.account_name = name_str

            if sender_name is not None:
                account.sender_name = sender_name.strip()

            if email_address is not None:
                addr_str = email_address.strip().lower()
                if not SMTPService.validate_email_address(addr_str):
                    raise ValueError(f"Invalid email address: '{addr_str}'.")
                # Check duplicate email on other accounts
                dup = db.scalar(
                    select(EmailAccount).where(
                        EmailAccount.email_address == addr_str,
                        EmailAccount.id != account_id,
                    )
                )
                if dup:
                    raise ValueError(f"An email account with '{addr_str}' already exists.")
                account.email_address = addr_str

            if smtp_host is not None:
                host_str = smtp_host.strip()
                if not host_str:
                    raise ValueError("SMTP Host cannot be empty.")
                account.smtp_host = host_str

            if smtp_port is not None:
                if smtp_port <= 0 or smtp_port > 65535:
                    raise ValueError("SMTP Port must be between 1 and 65535.")
                account.smtp_port = smtp_port

            if smtp_security is not None:
                account.smtp_security = smtp_security.strip()

            if smtp_username is not None:
                account.smtp_username = smtp_username.strip()

            if daily_limit is not None:
                if daily_limit <= 0:
                    raise ValueError("Daily limit must be at least 1.")
                account.daily_limit = daily_limit

            if hourly_limit is not None:
                if hourly_limit <= 0:
                    raise ValueError("Hourly limit must be at least 1.")
                account.hourly_limit = hourly_limit

            if minimum_delay_seconds is not None:
                if minimum_delay_seconds < 0:
                    raise ValueError("Minimum delay cannot be negative.")
                account.minimum_delay_seconds = minimum_delay_seconds

            if is_enabled is not None:
                account.is_enabled = bool(is_enabled)

            if rotation_weight is not None:
                if rotation_weight > 0:
                    account.rotation_weight = rotation_weight

            db.flush()
            db.refresh(account)

        if password is not None and password.strip():
            EmailAccountService.set_password(account_id, password.strip())

        with get_db(db_path) as db:
            return db.get(EmailAccount, account_id)

    @staticmethod
    def delete_account(account_id: int, db_path: str | None = None) -> bool:
        """
        Delete an Email Account, clean up its keyring password, and safely nullify/clean
        any campaign references without corrupting drafts.
        """
        with get_db(db_path) as db:
            account = db.get(EmailAccount, account_id)
            if not account:
                return False

            # 1. Nullify primary account references in CampaignSendingSettings
            settings_to_update = list(
                db.scalars(
                    select(CampaignSendingSettings).where(
                        CampaignSendingSettings.primary_email_account_id == account_id
                    )
                ).all()
            )
            for s in settings_to_update:
                s.primary_email_account_id = None

            # 2. Delete rotation account associations
            db.execute(
                delete(CampaignSendingAccount).where(
                    CampaignSendingAccount.email_account_id == account_id
                )
            )

            # 3. Delete account record
            db.delete(account)

        # 4. Remove credential from keyring
        EmailAccountService.delete_password(account_id)
        return True

    @staticmethod
    def get_account(account_id: int, db_path: str | None = None) -> Optional[EmailAccount]:
        """Fetch email account by ID."""
        with get_db(db_path) as db:
            return db.get(EmailAccount, account_id)

    get_account_by_id = get_account
    test_smtp_connection = staticmethod(SMTPService.test_connection)

    @staticmethod
    def list_accounts(
        only_enabled: bool = False, db_path: str | None = None
    ) -> list[EmailAccount]:
        """List all accounts ordered by ID."""
        with get_db(db_path) as db:
            stmt = select(EmailAccount).order_by(EmailAccount.id.asc())
            if only_enabled:
                stmt = stmt.where(EmailAccount.is_enabled == True)
            return list(db.scalars(stmt).all())

    @staticmethod
    def toggle_account_enabled(
        account_id: int, is_enabled: bool, db_path: str | None = None
    ) -> Optional[EmailAccount]:
        """Enable or disable an account without deleting it."""
        with get_db(db_path) as db:
            account = db.get(EmailAccount, account_id)
            if account:
                account.is_enabled = is_enabled
                db.flush()
                db.refresh(account)
                return account
            return None

    # -------------------------------------------------------------------------
    # Usage Tracking & Rate Limit Eligibility
    # -------------------------------------------------------------------------
    @staticmethod
    def record_send(
        account_id: int,
        campaign_id: Optional[int] = None,
        status: str = "success",
        is_test: bool = False,
        sent_at: Optional[datetime] = None,
        db_path: str | None = None,
    ) -> EmailAccountUsage:
        """Record an email dispatch event for rate limiting and auditing."""
        with get_db(db_path) as db:
            usage = EmailAccountUsage(
                email_account_id=account_id,
                campaign_id=campaign_id,
                status=status,
                is_test=is_test,
                sent_at=sent_at or datetime.utcnow(),
            )
            db.add(usage)
            db.flush()
            db.refresh(usage)
            return usage

    @staticmethod
    def get_account_usage_stats(
        account_id: int, db_path: str | None = None
    ) -> dict[str, Any]:
        """Return counts of emails sent today, in the rolling past hour, and last send timestamp."""
        now = datetime.utcnow()
        today_start = datetime(now.year, now.month, now.day)
        one_hour_ago = now - timedelta(hours=1)

        with get_db(db_path) as db:
            # Sent today count
            today_count = db.scalar(
                select(func.count(EmailAccountUsage.id)).where(
                    EmailAccountUsage.email_account_id == account_id,
                    EmailAccountUsage.sent_at >= today_start,
                    EmailAccountUsage.status == "success",
                )
            ) or 0

            # Sent in last 1 hour count
            hour_count = db.scalar(
                select(func.count(EmailAccountUsage.id)).where(
                    EmailAccountUsage.email_account_id == account_id,
                    EmailAccountUsage.sent_at >= one_hour_ago,
                    EmailAccountUsage.status == "success",
                )
            ) or 0

            # Last successful send
            last_usage = db.scalar(
                select(EmailAccountUsage)
                .where(
                    EmailAccountUsage.email_account_id == account_id,
                    EmailAccountUsage.status == "success",
                )
                .order_by(EmailAccountUsage.sent_at.desc())
                .limit(1)
            )

            return {
                "today_count": today_count,
                "hour_count": hour_count,
                "last_sent_at": last_usage.sent_at if last_usage else None,
            }

    @staticmethod
    def is_account_eligible(
        account_or_id: EmailAccount | int,
        at_time: Optional[datetime] = None,
        required_delay_seconds: Optional[int] = None,
        db_path: str | None = None,
    ) -> Tuple[bool, str]:
        """
        Check if an account is eligible to send a message right now.
        Evaluates:
        1. Account enabled status
        2. Credential existence in keyring
        3. Daily limit compliance (messages sent today < daily_limit)
        4. Hourly limit compliance (messages sent in the last 60 minutes < hourly_limit)
        5. Minimum delay compliance (now - last_sent_at >= max(min_delay, required_delay))
        """
        now = at_time or datetime.utcnow()

        account: Optional[EmailAccount] = None
        if isinstance(account_or_id, int):
            account = EmailAccountService.get_account(account_or_id, db_path=db_path)
        else:
            account = account_or_id

        if not account:
            return False, "Account does not exist."

        if not account.is_enabled:
            return False, f"Account '{account.email_address}' is disabled."

        # Check credential in keyring
        password = EmailAccountService.get_password(account.id)
        if not password and account.smtp_username:
            # Check if password is required
            return False, f"No password configured for '{account.email_address}'."

        # Query usage
        today_start = datetime(now.year, now.month, now.day)
        one_hour_ago = now - timedelta(hours=1)

        with get_db(db_path) as db:
            today_count = db.scalar(
                select(func.count(EmailAccountUsage.id)).where(
                    EmailAccountUsage.email_account_id == account.id,
                    EmailAccountUsage.sent_at >= today_start,
                    EmailAccountUsage.status == "success",
                )
            ) or 0

            if today_count >= account.daily_limit:
                return False, f"Daily limit reached ({today_count}/{account.daily_limit}) for '{account.email_address}'."

            hour_count = db.scalar(
                select(func.count(EmailAccountUsage.id)).where(
                    EmailAccountUsage.email_account_id == account.id,
                    EmailAccountUsage.sent_at >= one_hour_ago,
                    EmailAccountUsage.status == "success",
                )
            ) or 0

            if hour_count >= account.hourly_limit:
                return False, f"Hourly limit reached ({hour_count}/{account.hourly_limit}) for '{account.email_address}'."

            last_send = db.scalar(
                select(EmailAccountUsage.sent_at)
                .where(
                    EmailAccountUsage.email_account_id == account.id,
                    EmailAccountUsage.status == "success",
                )
                .order_by(EmailAccountUsage.sent_at.desc())
                .limit(1)
            )

            if last_send:
                effective_min_delay = max(
                    account.minimum_delay_seconds, required_delay_seconds or 0
                )
                seconds_elapsed = (now - last_send).total_seconds()
                if seconds_elapsed < effective_min_delay:
                    wait_sec = int(effective_min_delay - seconds_elapsed)
                    return False, f"Minimum delay not elapsed for '{account.email_address}'. Need {wait_sec}s more."

        return True, "Eligible"

    # -------------------------------------------------------------------------
    # High-level SMTP Operations
    # -------------------------------------------------------------------------
    @classmethod
    def test_account(
        cls,
        account_id: int,
        override_password: Optional[str] = None,
        db_path: str | None = None,
    ) -> Tuple[bool, str]:
        """Test connection for a saved account."""
        account = cls.get_account(account_id, db_path=db_path)
        if not account:
            return False, "Account not found."

        password = override_password or cls.get_password(account_id)
        return SMTPService.test_connection(
            host=account.smtp_host,
            port=account.smtp_port,
            security=account.smtp_security,
            username=account.smtp_username,
            password=password,
        )

    @classmethod
    def send_test_email(
        cls,
        account_id: int,
        to_email: str,
        subject: str = "DomainMailer test email",
        body: str = "This is a test email from DomainMailer.",
        override_password: Optional[str] = None,
        db_path: str | None = None,
    ) -> Tuple[bool, str]:
        """Send a real explicit test email using the specified account's credentials."""
        account = cls.get_account(account_id, db_path=db_path)
        if not account:
            return False, "Email account not found."

        password = override_password or cls.get_password(account_id)
        if not password:
            return False, f"No password configured for {account.email_address}."

        success, msg = SMTPService.send_test_email(
            host=account.smtp_host,
            port=account.smtp_port,
            security=account.smtp_security,
            username=account.smtp_username,
            password=password,
            sender_name=account.sender_name,
            from_email=account.email_address,
            to_email=to_email,
            subject=subject,
            body=body,
        )

        if success:
            cls.record_send(
                account_id=account.id,
                status="success",
                is_test=True,
                db_path=db_path,
            )

        return success, msg
