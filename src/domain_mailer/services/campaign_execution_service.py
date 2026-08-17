"""Campaign Execution Service for running preflight validation, start/pause/stop lifecycle,
message queue creation, atomic sending dispatch, follow-up scheduling, and stop conditions."""

from __future__ import annotations
import logging
from datetime import datetime, timedelta
from typing import Optional, Tuple, List, Dict, Any
from sqlalchemy import select, func, and_, or_, delete

from domain_mailer.database.models import (
    Campaign,
    CampaignStatus,
    Lead,
    CampaignLead,
    CampaignEmailStep,
    CampaignVariant,
    CampaignVariantAssignment,
    CampaignSendingSettings,
    CampaignSendingAccount,
    EmailAccount,
    EmailAccountUsage,
    EmailMessage,
    SuppressionEntry,
)
from domain_mailer.database.session import get_db
from domain_mailer.services.message_renderer import MessageRenderer
from domain_mailer.services.email_account_service import EmailAccountService
from domain_mailer.services.email_rotation_service import EmailRotationService
from domain_mailer.services.smtp_service import SMTPService
from domain_mailer.services.suppression_service import SuppressionService
from domain_mailer.services.spin_service import SpinService

logger = logging.getLogger("domain_mailer.engine")

# Retry backoffs in minutes: attempt 1 -> 5m, attempt 2 -> 15m, attempt 3 -> 60m
RETRY_BACKOFF_MINUTES = [5, 15, 60]
MAX_RETRY_ATTEMPTS = 3

class CampaignExecutionService:
    # -------------------------------------------------------------------------
    # Preflight Validation
    # -------------------------------------------------------------------------
    @classmethod
    def validate_campaign_for_start(
        cls, campaign_id: int, db_path: str | None = None
    ) -> Tuple[bool, List[str]]:
        """
        Validate all preconditions before allowing a campaign to start or resume.
        Returns (is_valid: bool, issues: list[str]).
        """
        issues: List[str] = []
        with get_db(db_path) as db:
            campaign = db.get(Campaign, campaign_id)
            if not campaign:
                return False, ["Campaign not found."]

            # 1. Domain & Price
            if not campaign.domain_name or not campaign.domain_name.strip():
                issues.append("Domain name is required.")
            if campaign.asking_price is None or campaign.asking_price <= 0:
                issues.append("Asking price must be greater than $0.")

            # 2. Leads
            lead_count = db.scalar(
                select(func.count(CampaignLead.id)).where(CampaignLead.campaign_id == campaign_id)
            ) or 0
            if lead_count == 0:
                issues.append("Add at least one lead to this campaign.")

            # 3. Email Steps & Sequence
            steps = list(
                db.scalars(
                    select(CampaignEmailStep)
                    .where(CampaignEmailStep.campaign_id == campaign_id)
                    .order_by(CampaignEmailStep.step_number.asc())
                ).all()
            )
            if not steps:
                issues.append("Campaign email sequence is missing.")
            else:
                initial_step = next((s for s in steps if s.step_number == 1), None)
                if not initial_step or not (initial_step.subject or "").strip():
                    issues.append("Initial email subject cannot be empty.")
                if not initial_step or not (initial_step.body or "").strip():
                    issues.append("Initial email body cannot be empty.")

                for s in steps:
                    # Validate Spin text syntax
                    if s.subject:
                        ok_spin, err_spin = SpinService.validate_syntax(s.subject)
                        if not ok_spin:
                            issues.append(f"Step {s.step_number} subject has invalid Spin Text syntax: {err_spin}")
                    if s.body:
                        ok_spin, err_spin = SpinService.validate_syntax(s.body)
                        if not ok_spin:
                            issues.append(f"Step {s.step_number} body has invalid Spin Text syntax: {err_spin}")

                    # Validate A/B testing
                    if s.ab_testing_enabled:
                        variants = list(
                            db.scalars(
                                select(CampaignVariant).where(
                                    CampaignVariant.campaign_email_step_id == s.id
                                )
                            ).all()
                        )
                        if len(variants) < 2:
                            issues.append(f"Step {s.step_number} A/B testing requires at least two variants.")
                        else:
                            total_alloc = sum(v.allocation_percent for v in variants)
                            if total_alloc != 100:
                                issues.append(f"Step {s.step_number} variant allocations must sum to 100% (currently {total_alloc}%).")

            # 4. Sending Settings & Accounts
            settings = db.scalar(
                select(CampaignSendingSettings).where(
                    CampaignSendingSettings.campaign_id == campaign_id
                )
            )
            if not settings:
                issues.append("Sending settings are not configured for this campaign.")
            else:
                if settings.daily_limit <= 0:
                    issues.append("Campaign daily limit must be greater than 0.")
                if settings.delay_value < 0:
                    issues.append("Campaign delay cannot be negative.")

                if settings.start_mode == "Schedule" and not settings.scheduled_datetime:
                    issues.append("Scheduled start date and time is required.")

                if not settings.rotation_enabled:
                    # Single primary account
                    if not settings.primary_email_account_id:
                        issues.append("Select a primary sending email account.")
                    else:
                        acc = db.get(EmailAccount, settings.primary_email_account_id)
                        if not acc:
                            issues.append("Selected sending email account does not exist.")
                        elif not acc.is_enabled:
                            issues.append(f"Sending account '{acc.email_address}' is disabled in Settings.")
                        elif not acc.smtp_host:
                            issues.append(f"SMTP host not configured for '{acc.email_address}'.")
                else:
                    # Email Rotation
                    rot_accounts = list(
                        db.scalars(
                            select(CampaignSendingAccount).where(
                                CampaignSendingAccount.campaign_sending_settings_id == settings.id
                            )
                        ).all()
                    )
                    if len(rot_accounts) < 2:
                        issues.append("Email Rotation requires at least two sending accounts.")
                    else:
                        for ra in rot_accounts:
                            acc = db.get(EmailAccount, ra.email_account_id)
                            if not acc or not acc.is_enabled:
                                issues.append(f"Rotation account {ra.email_account_id} is disabled or missing.")
                            if ra.weight <= 0:
                                issues.append(f"Rotation account weights must be greater than 0.")

        return len(issues) == 0, issues

    # -------------------------------------------------------------------------
    # Start / Pause / Resume / Stop Lifecycle
    # -------------------------------------------------------------------------
    @classmethod
    def start_campaign(
        cls, campaign_id: int, db_path: str | None = None
    ) -> Tuple[bool, str]:
        """
        Validate preflight and start campaign.
        Generates Initial EmailMessage records for all eligible campaign leads.
        """
        is_valid, issues = cls.validate_campaign_for_start(campaign_id, db_path=db_path)
        if not is_valid:
            return False, "Validation failed: " + "; ".join(issues)

        with get_db(db_path) as db:
            campaign = db.get(Campaign, campaign_id)
            settings = db.scalar(
                select(CampaignSendingSettings).where(
                    CampaignSendingSettings.campaign_id == campaign_id
                )
            )
            initial_step = db.scalar(
                select(CampaignEmailStep).where(
                    CampaignEmailStep.campaign_id == campaign_id,
                    CampaignEmailStep.step_number == 1,
                )
            )
            if not campaign or not settings or not initial_step:
                return False, "Missing campaign configuration."

            now = datetime.utcnow()
            # Determine starting status
            if settings.start_mode == "Schedule" and settings.scheduled_datetime and settings.scheduled_datetime > now:
                campaign.status = CampaignStatus.SCHEDULED
                scheduled_time = settings.scheduled_datetime
            else:
                campaign.status = CampaignStatus.RUNNING
                scheduled_time = now

            # Fetch campaign leads
            campaign_leads = list(
                db.scalars(
                    select(CampaignLead).where(CampaignLead.campaign_id == campaign_id)
                ).all()
            )

            for cl in campaign_leads:
                lead = db.get(Lead, cl.lead_id)
                if not lead:
                    continue

                # Check global suppression
                if SuppressionService.is_suppressed(lead.email, db_path=db_path):
                    cl.status = "Unsubscribed"
                    cl.stopped_reason = "Globally Suppressed"
                    continue

                # Set lead status to Pending
                cl.status = "Pending"
                cl.current_step_number = 1

                # Check if Initial EmailMessage already exists for this lead
                existing_msg = db.scalar(
                    select(EmailMessage).where(
                        EmailMessage.campaign_id == campaign_id,
                        EmailMessage.campaign_lead_id == cl.id,
                        EmailMessage.email_step_id == initial_step.id,
                    )
                )

                if not existing_msg:
                    # Render message once deterministically
                    rendered_subj, rendered_body, variant_id, subj_tpl, body_tpl = MessageRenderer.render_email(
                        campaign=campaign,
                        lead=lead,
                        campaign_lead=cl,
                        step=initial_step,
                        db_path=db_path,
                    )

                    msg = EmailMessage(
                        campaign_id=campaign_id,
                        campaign_lead_id=cl.id,
                        email_step_id=initial_step.id,
                        variant_id=variant_id,
                        sequence_number=1,
                        message_type="Initial",
                        subject_template=subj_tpl,
                        body_template=body_tpl,
                        rendered_subject=rendered_subj,
                        rendered_body=rendered_body,
                        status="Pending",
                        scheduled_at=scheduled_time,
                    )
                    db.add(msg)

            db.flush()
            logger.info("Campaign %d started with status %s", campaign_id, campaign.status.value)
            return True, f"Campaign started successfully as {campaign.status.value}."

    @classmethod
    def pause_campaign(cls, campaign_id: int, db_path: str | None = None) -> Tuple[bool, str]:
        """Pause a running campaign."""
        with get_db(db_path) as db:
            campaign = db.get(Campaign, campaign_id)
            if not campaign:
                return False, "Campaign not found."
            if campaign.status not in (CampaignStatus.RUNNING, CampaignStatus.SCHEDULED):
                return False, f"Cannot pause a campaign with status '{campaign.status.value}'."

            campaign.status = CampaignStatus.PAUSED
            db.flush()
            logger.info("Campaign %d paused", campaign_id)
            return True, "Campaign paused."

    @classmethod
    def resume_campaign(cls, campaign_id: int, db_path: str | None = None) -> Tuple[bool, str]:
        """Resume a paused campaign after re-running preflight checks."""
        is_valid, issues = cls.validate_campaign_for_start(campaign_id, db_path=db_path)
        if not is_valid:
            return False, "Validation failed before resume: " + "; ".join(issues)

        with get_db(db_path) as db:
            campaign = db.get(Campaign, campaign_id)
            if not campaign:
                return False, "Campaign not found."
            if campaign.status != CampaignStatus.PAUSED:
                return False, f"Campaign is not paused (current: {campaign.status.value})."

            campaign.status = CampaignStatus.RUNNING
            db.flush()
            logger.info("Campaign %d resumed to Running", campaign_id)
            return True, "Campaign resumed."

    @classmethod
    def stop_campaign(cls, campaign_id: int, db_path: str | None = None) -> Tuple[bool, str]:
        """
        Permanently terminate a campaign.
        Cancels all pending/retry/sending messages and preserves sent history.
        """
        with get_db(db_path) as db:
            campaign = db.get(Campaign, campaign_id)
            if not campaign:
                return False, "Campaign not found."

            campaign.status = CampaignStatus.STOPPED

            # Cancel all unsent messages
            unsent_messages = list(
                db.scalars(
                    select(EmailMessage).where(
                        EmailMessage.campaign_id == campaign_id,
                        EmailMessage.status.in_(["Pending", "Retry", "Sending"]),
                    )
                ).all()
            )
            for m in unsent_messages:
                m.status = "Cancelled"
                m.safe_error_message = "Cancelled due to campaign termination."

            # Update active/pending leads
            leads = list(
                db.scalars(
                    select(CampaignLead).where(
                        CampaignLead.campaign_id == campaign_id,
                        CampaignLead.status.in_(["Pending", "Active"]),
                    )
                ).all()
            )
            for l in leads:
                l.status = "Stopped"
                l.stopped_reason = "Campaign Stopped"

            db.flush()
            logger.info("Campaign %d stopped and unsent queue cancelled", campaign_id)
            return True, "Campaign stopped."

    # -------------------------------------------------------------------------
    # Recipient Stop Conditions & Status Updates
    # -------------------------------------------------------------------------
    @classmethod
    def _cancel_lead_future_messages(
        cls, db: Any, campaign_id: int, campaign_lead_id: int, reason: str
    ) -> int:
        """Cancel all pending/retry/sending messages for a specific campaign lead."""
        unsent = list(
            db.scalars(
                select(EmailMessage).where(
                    EmailMessage.campaign_id == campaign_id,
                    EmailMessage.campaign_lead_id == campaign_lead_id,
                    EmailMessage.status.in_(["Pending", "Retry", "Sending"]),
                )
            ).all()
        )
        for m in unsent:
            m.status = "Cancelled"
            m.safe_error_message = reason
        return len(unsent)

    @classmethod
    def mark_lead_replied(
        cls, campaign_id: int, campaign_lead_id: int, db_path: str | None = None
    ) -> bool:
        """Mark recipient as Replied, stopping all future follow-up automated sends."""
        with get_db(db_path) as db:
            cl = db.get(CampaignLead, campaign_lead_id)
            if not cl or cl.campaign_id != campaign_id:
                return False

            cl.status = "Replied"
            cl.replied_at = datetime.utcnow()
            cls._cancel_lead_future_messages(db, campaign_id, campaign_lead_id, "Recipient replied.")

            # Update global Lead status
            lead = db.get(Lead, cl.lead_id)
            if lead:
                lead.status = "Replied"

            db.flush()
            return True

    @classmethod
    def mark_lead_interested(
        cls, campaign_id: int, campaign_lead_id: int, db_path: str | None = None
    ) -> bool:
        """Mark recipient as Interested, stopping automated follow-ups."""
        with get_db(db_path) as db:
            cl = db.get(CampaignLead, campaign_lead_id)
            if not cl or cl.campaign_id != campaign_id:
                return False

            cl.status = "Interested"
            cl.replied_at = datetime.utcnow()
            cls._cancel_lead_future_messages(db, campaign_id, campaign_lead_id, "Recipient marked interested.")

            lead = db.get(Lead, cl.lead_id)
            if lead:
                lead.status = "Interested"

            db.flush()
            return True

    @classmethod
    def mark_lead_not_interested(
        cls, campaign_id: int, campaign_lead_id: int, db_path: str | None = None
    ) -> bool:
        """Mark recipient as Not Interested, stopping automated follow-ups for this campaign."""
        with get_db(db_path) as db:
            cl = db.get(CampaignLead, campaign_lead_id)
            if not cl or cl.campaign_id != campaign_id:
                return False

            cl.status = "Not Interested"
            cls._cancel_lead_future_messages(db, campaign_id, campaign_lead_id, "Recipient not interested.")

            lead = db.get(Lead, cl.lead_id)
            if lead:
                lead.status = "Not Interested"

            db.flush()
            return True

    @classmethod
    def mark_lead_unsubscribed(
        cls, campaign_id: int, campaign_lead_id: int, db_path: str | None = None
    ) -> bool:
        """Mark recipient as Unsubscribed, cancel future emails, and add to global suppression."""
        with get_db(db_path) as db:
            cl = db.get(CampaignLead, campaign_lead_id)
            if not cl or cl.campaign_id != campaign_id:
                return False

            cl.status = "Unsubscribed"
            cl.stopped_at = datetime.utcnow()
            cl.stopped_reason = "Unsubscribed"
            cls._cancel_lead_future_messages(db, campaign_id, campaign_lead_id, "Recipient unsubscribed.")

            lead = db.get(Lead, cl.lead_id)
            if lead:
                lead.status = "Unsubscribed"
                SuppressionService.add_suppression(lead.email, reason="Unsubscribed", db_path=db_path)

            db.flush()
            return True

    @classmethod
    def mark_lead_bounced(
        cls,
        campaign_id: int,
        campaign_lead_id: int,
        is_hard_bounce: bool = True,
        db_path: str | None = None,
    ) -> bool:
        """Mark recipient as Bounced, cancel follow-ups, and optionally add to suppression."""
        with get_db(db_path) as db:
            cl = db.get(CampaignLead, campaign_lead_id)
            if not cl or cl.campaign_id != campaign_id:
                return False

            cl.status = "Bounced"
            cl.bounced_at = datetime.utcnow()
            cl.stopped_reason = "Hard Bounce" if is_hard_bounce else "Bounce"
            cls._cancel_lead_future_messages(db, campaign_id, campaign_lead_id, "Mailbox delivery bounced.")

            lead = db.get(Lead, cl.lead_id)
            if lead:
                lead.status = "Bounced"
                if is_hard_bounce:
                    SuppressionService.add_suppression(lead.email, reason="Hard Bounce", db_path=db_path)

            db.flush()
            return True

    # -------------------------------------------------------------------------
    # Send Engine Tick / Worker Dispatch
    # -------------------------------------------------------------------------
    @staticmethod
    def _convert_delay_to_seconds(delay_value: int, delay_unit: str) -> int:
        """Convert delay value and unit to integer seconds."""
        unit = (delay_unit or "Seconds").strip().lower()
        val = max(1, int(delay_value or 1))
        if "minute" in unit:
            return val * 60
        elif "hour" in unit:
            return val * 3600
        elif "day" in unit:
            return val * 86400
        elif "week" in unit:
            return val * 604800
        return val

    @classmethod
    def process_due_messages(
        cls, limit_batch: int = 10, db_path: str | None = None
    ) -> int:
        """
        Main execution tick for the sending engine.
        Processes up to limit_batch due messages across running campaigns:
        1. Recovers stale 'Sending' records.
        2. Transitions due 'Scheduled' campaigns to 'Running'.
        3. Enforces campaign daily limits & account eligibility.
        4. Sends emails via SMTP and handles successes, retries, and failures.
        5. Automatically schedules next follow-up steps.
        6. Updates campaign completion state.
        Returns total number of messages processed in this tick.
        """
        now = datetime.utcnow()
        processed_count = 0

        with get_db(db_path) as db:
            # 1. Recover stale Sending records (e.g. older than 10 minutes)
            stale_cutoff = now - timedelta(minutes=10)
            stale_msgs = list(
                db.scalars(
                    select(EmailMessage).where(
                        EmailMessage.status == "Sending",
                        EmailMessage.claimed_at < stale_cutoff,
                    )
                ).all()
            )
            for sm in stale_msgs:
                sm.status = "Uncertain"
                sm.error_category = "Uncertain"
                sm.safe_error_message = "Stale sending state recovered after application restart. Needs review."
                logger.warning("Recovered stale Sending message %d to Uncertain", sm.id)

            # 2. Advance due Scheduled campaigns to Running
            due_scheduled = list(
                db.scalars(
                    select(Campaign)
                    .join(CampaignSendingSettings)
                    .where(
                        Campaign.status == CampaignStatus.SCHEDULED,
                        CampaignSendingSettings.scheduled_datetime <= now,
                    )
                ).all()
            )
            for sc in due_scheduled:
                sc.status = CampaignStatus.RUNNING
                logger.info("Scheduled campaign %d is now due, set status to Running", sc.id)

            # 3. Find Running campaigns
            running_campaigns = list(
                db.scalars(
                    select(Campaign).where(Campaign.status == CampaignStatus.RUNNING)
                ).all()
            )

            if not running_campaigns:
                return 0

            today_start = datetime(now.year, now.month, now.day)

            for campaign in running_campaigns:
                if processed_count >= limit_batch:
                    break

                settings = db.scalar(
                    select(CampaignSendingSettings).where(
                        CampaignSendingSettings.campaign_id == campaign.id
                    )
                )
                if not settings:
                    continue

                # Check Campaign Daily Limit
                sent_today_campaign = db.scalar(
                    select(func.count(EmailMessage.id)).where(
                        EmailMessage.campaign_id == campaign.id,
                        EmailMessage.status == "Sent",
                        EmailMessage.sent_at >= today_start,
                    )
                ) or 0

                if sent_today_campaign >= settings.daily_limit:
                    logger.debug("Campaign %d reached its daily limit (%d/%d)", campaign.id, sent_today_campaign, settings.daily_limit)
                    continue

                # Query due messages for this campaign
                due_messages = list(
                    db.scalars(
                        select(EmailMessage)
                        .where(
                            EmailMessage.campaign_id == campaign.id,
                            or_(
                                and_(EmailMessage.status == "Pending", EmailMessage.scheduled_at <= now),
                                and_(EmailMessage.status == "Retry", EmailMessage.next_retry_at <= now),
                            ),
                        )
                        .order_by(EmailMessage.scheduled_at.asc(), EmailMessage.id.asc())
                        .limit(limit_batch - processed_count)
                    ).all()
                )

                for msg in due_messages:
                    cl = db.get(CampaignLead, msg.campaign_lead_id)
                    lead = db.get(Lead, cl.lead_id) if cl else None
                    if not cl or not lead:
                        msg.status = "Cancelled"
                        msg.safe_error_message = "Associated campaign lead record missing."
                        continue

                    # Stop condition check 1: Global suppression
                    if SuppressionService.is_suppressed(lead.email, db_path=db_path):
                        msg.status = "Skipped"
                        msg.safe_error_message = "Recipient is on global suppression list."
                        cl.status = "Unsubscribed"
                        cl.stopped_reason = "Globally Suppressed"
                        continue

                    # Stop condition check 2: Lead terminal status
                    if cl.status in ("Replied", "Interested", "Not Interested", "Bounced", "Unsubscribed", "Stopped"):
                        msg.status = "Cancelled"
                        msg.safe_error_message = f"Stopped because lead status is '{cl.status}'."
                        continue

                    # Account Selection & Rate Limit check
                    effective_delay = cls._convert_delay_to_seconds(settings.delay_value, settings.delay_unit)
                    chosen_account, ineligible_reason = EmailRotationService.select_next_account_for_campaign(
                        campaign_id=campaign.id,
                        at_time=now,
                        required_delay_seconds=effective_delay,
                        db_path=db_path,
                    )

                    if not chosen_account:
                        logger.debug("No eligible account for campaign %d: %s", campaign.id, ineligible_reason)
                        # Leave message as Pending for next tick
                        continue

                    # ATOMIC CLAIM
                    msg.status = "Sending"
                    msg.claimed_at = now
                    msg.sending_started_at = now
                    msg.email_account_id = chosen_account.id
                    db.flush()

                    # Retrieve password securely
                    account_password = EmailAccountService.get_password(chosen_account.id)

                    # SMTP SEND
                    success, user_msg, smtp_msg_id, error_cat = SMTPService.send_email(
                        host=chosen_account.smtp_host,
                        port=chosen_account.smtp_port,
                        security=chosen_account.smtp_security,
                        username=chosen_account.smtp_username,
                        password=account_password,
                        sender_name=chosen_account.sender_name,
                        from_email=chosen_account.email_address,
                        to_email=lead.email,
                        subject=msg.rendered_subject,
                        body=msg.rendered_body,
                        custom_msg_id=msg.smtp_message_id,
                    )

                    processed_count += 1

                    if success:
                        msg.status = "Sent"
                        msg.sent_at = datetime.utcnow()
                        msg.smtp_message_id = smtp_msg_id
                        msg.error_category = None
                        msg.safe_error_message = None

                        # Record account usage
                        EmailAccountService.record_send(
                            account_id=chosen_account.id,
                            campaign_id=campaign.id,
                            status="success",
                            is_test=False,
                            sent_at=msg.sent_at,
                            db_path=db_path,
                        )

                        cl.status = "Active"
                        cl.current_step_number = msg.sequence_number

                        # SCHEDULE NEXT STEP
                        next_step_num = msg.sequence_number + 1
                        next_step = db.scalar(
                            select(CampaignEmailStep).where(
                                CampaignEmailStep.campaign_id == campaign.id,
                                CampaignEmailStep.step_number == next_step_num,
                            )
                        )

                        if next_step and (next_step.subject or next_step.body):
                            # Calculate scheduled_at for next step
                            if next_step.timing_mode == "SpecificDate" and next_step.scheduled_datetime:
                                next_scheduled = max(now, next_step.scheduled_datetime)
                            else:
                                step_delay_sec = cls._convert_delay_to_seconds(
                                    next_step.delay_value or 3, next_step.delay_unit or "Days"
                                )
                                next_scheduled = now + timedelta(seconds=step_delay_sec)

                            # Check if next step message already exists
                            existing_next = db.scalar(
                                select(EmailMessage).where(
                                    EmailMessage.campaign_id == campaign.id,
                                    EmailMessage.campaign_lead_id == cl.id,
                                    EmailMessage.email_step_id == next_step.id,
                                )
                            )
                            if not existing_next:
                                r_subj, r_body, var_id, s_tpl, b_tpl = MessageRenderer.render_email(
                                    campaign=campaign,
                                    lead=lead,
                                    campaign_lead=cl,
                                    step=next_step,
                                    db_path=db_path,
                                )
                                next_msg = EmailMessage(
                                    campaign_id=campaign.id,
                                    campaign_lead_id=cl.id,
                                    email_step_id=next_step.id,
                                    variant_id=var_id,
                                    sequence_number=next_step_num,
                                    message_type="FollowUp",
                                    subject_template=s_tpl,
                                    body_template=b_tpl,
                                    rendered_subject=r_subj,
                                    rendered_body=r_body,
                                    status="Pending",
                                    scheduled_at=next_scheduled,
                                )
                                db.add(next_msg)
                        else:
                            # Sequence finished for this lead
                            cl.status = "Completed"

                    else:
                        # ERROR HANDLING
                        msg.smtp_message_id = smtp_msg_id
                        msg.error_category = error_cat
                        msg.safe_error_message = user_msg

                        if error_cat == "Uncertain":
                            # DO NOT auto-retry uncertain transmissions
                            msg.status = "Uncertain"
                            logger.warning("Uncertain delivery for message %d: %s", msg.id, user_msg)

                        elif error_cat == "Permanent":
                            msg.status = "Failed"
                            msg.failed_at = datetime.utcnow()
                            cl.status = "Bounced"
                            cl.bounced_at = msg.failed_at
                            cl.stopped_reason = "Hard Bounce"
                            cls._cancel_lead_future_messages(db, campaign.id, cl.id, "Recipient email hard bounced.")
                            SuppressionService.add_suppression(lead.email, reason="Hard Bounce", db_path=db_path)
                            logger.warning("Permanent failure for message %d: %s", msg.id, user_msg)

                        elif error_cat in ("Temporary", "Connection", "Authentication"):
                            msg.attempt_count += 1
                            if msg.attempt_count >= MAX_RETRY_ATTEMPTS:
                                msg.status = "Failed"
                                msg.failed_at = datetime.utcnow()
                                logger.warning("Message %d reached max retry attempts (%d)", msg.id, MAX_RETRY_ATTEMPTS)
                            else:
                                backoff_idx = min(msg.attempt_count - 1, len(RETRY_BACKOFF_MINUTES) - 1)
                                backoff_mins = RETRY_BACKOFF_MINUTES[backoff_idx]
                                msg.status = "Retry"
                                msg.next_retry_at = datetime.utcnow() + timedelta(minutes=backoff_mins)
                                logger.info("Message %d scheduled for retry #%d in %d mins", msg.id, msg.attempt_count, backoff_mins)

                # Check if all leads in campaign are finished and no pending/retry messages remain
                pending_remaining = db.scalar(
                    select(func.count(EmailMessage.id)).where(
                        EmailMessage.campaign_id == campaign.id,
                        EmailMessage.status.in_(["Pending", "Retry", "Sending"]),
                    )
                ) or 0

                active_leads = db.scalar(
                    select(func.count(CampaignLead.id)).where(
                        CampaignLead.campaign_id == campaign.id,
                        CampaignLead.status.in_(["Pending", "Active"]),
                    )
                ) or 0

                if pending_remaining == 0 and active_leads == 0:
                    campaign.status = CampaignStatus.COMPLETED
                    logger.info("Campaign %d completed all recipient sequences.", campaign.id)

            db.flush()

        return processed_count

    # -------------------------------------------------------------------------
    # Per-Campaign Metrics Engine & Optimized Fast Card Metrics
    # -------------------------------------------------------------------------
    @classmethod
    def get_card_metrics(cls, campaign_id: int, db_path: str | None = None) -> Dict[str, int]:
        """
        Fast lightweight query strictly for campaign card summaries.
        Returns total_leads, initial_sent, and replies without loading full step breakdowns.
        """
        with get_db(db_path) as db:
            total_leads = db.scalar(
                select(func.count(CampaignLead.id)).where(CampaignLead.campaign_id == campaign_id)
            ) or 0

            initial_sent = db.scalar(
                select(func.count(EmailMessage.id)).where(
                    EmailMessage.campaign_id == campaign_id,
                    EmailMessage.sequence_number == 1,
                    EmailMessage.status == "Sent",
                )
            ) or 0

            replies = db.scalar(
                select(func.count(CampaignLead.id)).where(
                    CampaignLead.campaign_id == campaign_id,
                    CampaignLead.status.in_(["Replied", "Interested"]),
                )
            ) or 0

            return {
                "total_leads": total_leads,
                "initial_sent": initial_sent,
                "replies": replies,
            }

    @classmethod
    def get_all_card_metrics_batch(
        cls, campaign_ids: list[int], db_path: str | None = None
    ) -> Dict[int, Dict[str, int]]:
        """
        High-performance batch aggregation for campaign cards on dashboard and campaign list.
        Executes 3 grouped aggregate queries across all requested campaigns instead of N queries.
        """
        if not campaign_ids:
            return {}

        results = {cid: {"total_leads": 0, "initial_sent": 0, "replies": 0} for cid in campaign_ids}

        with get_db(db_path) as db:
            # 1. Total leads per campaign
            lead_counts = db.execute(
                select(CampaignLead.campaign_id, func.count(CampaignLead.id))
                .where(CampaignLead.campaign_id.in_(campaign_ids))
                .group_by(CampaignLead.campaign_id)
            ).all()
            for cid, count in lead_counts:
                if cid in results:
                    results[cid]["total_leads"] = count or 0

            # 2. Initial Sent count per campaign
            sent_counts = db.execute(
                select(EmailMessage.campaign_id, func.count(EmailMessage.id))
                .where(
                    EmailMessage.campaign_id.in_(campaign_ids),
                    EmailMessage.sequence_number == 1,
                    EmailMessage.status == "Sent",
                )
                .group_by(EmailMessage.campaign_id)
            ).all()
            for cid, count in sent_counts:
                if cid in results:
                    results[cid]["initial_sent"] = count or 0

            # 3. Replies per campaign
            reply_counts = db.execute(
                select(CampaignLead.campaign_id, func.count(CampaignLead.id))
                .where(
                    CampaignLead.campaign_id.in_(campaign_ids),
                    CampaignLead.status.in_(["Replied", "Interested"]),
                )
                .group_by(CampaignLead.campaign_id)
            ).all()
            for cid, count in reply_counts:
                if cid in results:
                    results[cid]["replies"] = count or 0

        return results

    @classmethod
    def get_campaign_metrics(
        cls, campaign_id: int, db_path: str | None = None
    ) -> Dict[str, Any]:
        """
        Calculate isolated per-campaign statistics (Initial sent/total, replies, pending followups,
        bounces, unsubscribed, sequence step performance, account performance, A/B performance).
        """
        with get_db(db_path) as db:
            campaign = db.get(Campaign, campaign_id)
            if not campaign:
                return {}

            # Total leads
            total_leads = db.scalar(
                select(func.count(CampaignLead.id)).where(CampaignLead.campaign_id == campaign_id)
            ) or 0

            # Initial Sent count (Lead whose sequence step 1 is Sent)
            initial_sent = db.scalar(
                select(func.count(EmailMessage.id)).where(
                    EmailMessage.campaign_id == campaign_id,
                    EmailMessage.sequence_number == 1,
                    EmailMessage.status == "Sent",
                )
            ) or 0

            # Replies (Replied + Interested)
            replies = db.scalar(
                select(func.count(CampaignLead.id)).where(
                    CampaignLead.campaign_id == campaign_id,
                    CampaignLead.status.in_(["Replied", "Interested"]),
                )
            ) or 0

            interested = db.scalar(
                select(func.count(CampaignLead.id)).where(
                    CampaignLead.campaign_id == campaign_id,
                    CampaignLead.status == "Interested",
                )
            ) or 0

            not_interested = db.scalar(
                select(func.count(CampaignLead.id)).where(
                    CampaignLead.campaign_id == campaign_id,
                    CampaignLead.status == "Not Interested",
                )
            ) or 0

            pending_followups = db.scalar(
                select(func.count(EmailMessage.id)).where(
                    EmailMessage.campaign_id == campaign_id,
                    EmailMessage.sequence_number > 1,
                    EmailMessage.status.in_(["Pending", "Retry"]),
                )
            ) or 0

            failed = db.scalar(
                select(func.count(EmailMessage.id)).where(
                    EmailMessage.campaign_id == campaign_id,
                    EmailMessage.status == "Failed",
                )
            ) or 0

            bounced = db.scalar(
                select(func.count(CampaignLead.id)).where(
                    CampaignLead.campaign_id == campaign_id,
                    CampaignLead.status == "Bounced",
                )
            ) or 0

            unsubscribed = db.scalar(
                select(func.count(CampaignLead.id)).where(
                    CampaignLead.campaign_id == campaign_id,
                    CampaignLead.status == "Unsubscribed",
                )
            ) or 0

            # Sequence Step Performance
            step_names = ["Initial Email", "Follow-up 1", "Follow-up 2", "Follow-up 3", "Final Follow-up"]
            steps = list(
                db.scalars(
                    select(CampaignEmailStep)
                    .where(CampaignEmailStep.campaign_id == campaign_id)
                    .order_by(CampaignEmailStep.step_number.asc())
                ).all()
            )

            sequence_performance = []
            for s in steps:
                s_sent = db.scalar(
                    select(func.count(EmailMessage.id)).where(
                        EmailMessage.campaign_id == campaign_id,
                        EmailMessage.email_step_id == s.id,
                        EmailMessage.status == "Sent",
                    )
                ) or 0
                s_failed = db.scalar(
                    select(func.count(EmailMessage.id)).where(
                        EmailMessage.campaign_id == campaign_id,
                        EmailMessage.email_step_id == s.id,
                        EmailMessage.status == "Failed",
                    )
                ) or 0

                name = step_names[s.step_number - 1] if s.step_number <= len(step_names) else f"Step {s.step_number}"
                sequence_performance.append({
                    "step_number": s.step_number,
                    "name": name,
                    "sent": s_sent,
                    "failed": s_failed,
                    "replies": replies if s.step_number == 1 else 0,  # general attribution without IMAP
                })

            # Account Performance in this campaign
            account_performance = []
            settings = db.scalar(
                select(CampaignSendingSettings).where(
                    CampaignSendingSettings.campaign_id == campaign_id
                )
            )
            if settings:
                acc_ids = set()
                if settings.primary_email_account_id:
                    acc_ids.add(settings.primary_email_account_id)
                for ra in settings.rotation_accounts:
                    acc_ids.add(ra.email_account_id)

                for aid in acc_ids:
                    acc = db.get(EmailAccount, aid)
                    if acc:
                        acc_sent = db.scalar(
                            select(func.count(EmailMessage.id)).where(
                                EmailMessage.campaign_id == campaign_id,
                                EmailMessage.email_account_id == aid,
                                EmailMessage.status == "Sent",
                            )
                        ) or 0
                        acc_failed = db.scalar(
                            select(func.count(EmailMessage.id)).where(
                                EmailMessage.campaign_id == campaign_id,
                                EmailMessage.email_account_id == aid,
                                EmailMessage.status == "Failed",
                            )
                        ) or 0
                        account_performance.append({
                            "account_id": aid,
                            "account_name": acc.account_name,
                            "email_address": acc.email_address,
                            "sent": acc_sent,
                            "failed": acc_failed,
                        })

            # Next send timestamp
            next_msg = db.scalar(
                select(EmailMessage)
                .where(
                    EmailMessage.campaign_id == campaign_id,
                    EmailMessage.status.in_(["Pending", "Retry"]),
                )
                .order_by(EmailMessage.scheduled_at.asc())
                .limit(1)
            )

            return {
                "campaign_id": campaign_id,
                "domain_name": campaign.domain_name,
                "asking_price": campaign.asking_price,
                "status": campaign.status.value,
                "total_leads": total_leads,
                "initial_sent": initial_sent,
                "replies": replies,
                "interested": interested,
                "not_interested": not_interested,
                "pending_followups": pending_followups,
                "failed": failed,
                "bounced": bounced,
                "unsubscribed": unsubscribed,
                "next_send_at": next_msg.scheduled_at.isoformat() if next_msg else None,
                "sequence_performance": sequence_performance,
                "account_performance": account_performance,
            }
