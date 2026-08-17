"""Unit and integration tests for Phase 6 Campaign Execution Engine and Stop Conditions."""

import os
import unittest
import tempfile
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

try:
    import sqlalchemy
    from domain_mailer.database.models import (
        Base,
        Campaign,
        CampaignStatus,
        Lead,
        CampaignLead,
        CampaignEmailStep,
        CampaignVariant,
        EmailAccount,
        CampaignSendingSettings,
        CampaignSendingAccount,
        EmailMessage,
        SuppressionEntry,
    )
    from domain_mailer.database.session import init_db, get_db
    from domain_mailer.services.campaign_service import CampaignService
    from domain_mailer.services.campaign_execution_service import CampaignExecutionService
    from domain_mailer.services.suppression_service import SuppressionService
    from domain_mailer.services.message_renderer import MessageRenderer
    from domain_mailer.services.email_account_service import EmailAccountService
    HAS_SQLALCHEMY = True
except ImportError:
    HAS_SQLALCHEMY = False

@unittest.skipUnless(HAS_SQLALCHEMY, "SQLAlchemy required for execution engine tests")
class TestCampaignExecutionEngine(unittest.TestCase):
    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        init_db(self.temp_db_path)

        # Create a test email account
        self.account = EmailAccountService.create_account(
            account_name="Primary Test",
            email_address="sales@domainportfolio.com",
            sender_name="Alex Turner",
            smtp_host="smtp.testserver.com",
            smtp_port=587,
            smtp_security="STARTTLS",
            smtp_username="sales@domainportfolio.com",
            password="secret_password_123",
            daily_limit=100,
            delay_seconds=0,
            db_path=self.temp_db_path,
        )

        # Create a standard campaign
        self.campaign = CampaignService.create_campaign(
            domain_name="saasmetrics.io",
            asking_price=1250,
            db_path=self.temp_db_path,
        )

        # Ensure default steps
        self.steps = CampaignService.ensure_default_steps(self.campaign.id, db_path=self.temp_db_path)
        # Populate initial and follow-up step content
        CampaignService.save_campaign_step(
            campaign_id=self.campaign.id,
            step_number=1,
            subject="{{domain}} acquisition inquiry",
            body="Hi {{first_name}}, would {{company}} be interested in acquiring {{domain}} for {{price}}?",
            timing_mode="After",
            delay_value=0,
            db_path=self.temp_db_path,
        )
        CampaignService.save_campaign_step(
            campaign_id=self.campaign.id,
            step_number=2,
            subject="Following up on {{domain}}",
            body="Hi {{first_name}}, just following up regarding {{domain}}.",
            timing_mode="After",
            delay_value=3,
            delay_unit="Days",
            db_path=self.temp_db_path,
        )

        # Add 2 leads
        CampaignService.add_pasted_leads_to_campaign(
            self.campaign.id,
            "john@techcorp.com, John, Doe, TechCorp\njane@innovate.io, Jane, Smith, Innovate",
            db_path=self.temp_db_path,
        )

        # Configure sending settings
        CampaignService.save_sending_settings(
            campaign_id=self.campaign.id,
            primary_email_account_id=self.account.id,
            rotation_enabled=False,
            daily_limit=50,
            delay_value=0,
            delay_unit="Seconds",
            start_mode="Immediate",
            db_path=self.temp_db_path,
        )

    def tearDown(self):
        os.close(self.temp_db_fd)
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)

    def test_preflight_validation_success(self):
        """Test preflight validation succeeds with valid configuration."""
        is_valid, issues = CampaignExecutionService.validate_campaign_for_start(
            self.campaign.id, db_path=self.temp_db_path
        )
        self.assertTrue(is_valid)
        self.assertEqual(len(issues), 0)

    def test_preflight_validation_failures(self):
        """Test preflight validation detects missing requirements."""
        # Empty campaign without leads or settings
        empty_camp = CampaignService.create_campaign("empty.com", 500, db_path=self.temp_db_path)
        is_valid, issues = CampaignExecutionService.validate_campaign_for_start(
            empty_camp.id, db_path=self.temp_db_path
        )
        self.assertFalse(is_valid)
        self.assertTrue(any("lead" in i.lower() for i in issues))
        self.assertTrue(any("sending settings" in i.lower() for i in issues))

    def test_start_campaign_and_message_generation(self):
        """Test starting campaign generates initial pending messages with rendered content."""
        success, msg = CampaignExecutionService.start_campaign(
            self.campaign.id, db_path=self.temp_db_path
        )
        self.assertTrue(success)

        with get_db(self.temp_db_path) as db:
            camp = db.get(Campaign, self.campaign.id)
            self.assertEqual(camp.status, CampaignStatus.RUNNING)

            messages = list(db.scalars(select(EmailMessage).where(EmailMessage.campaign_id == self.campaign.id)).all())
            self.assertEqual(len(messages), 2)
            for m in messages:
                self.assertEqual(m.status, "Pending")
                self.assertEqual(m.sequence_number, 1)
                self.assertEqual(m.rendered_subject, "saasmetrics.io acquisition inquiry")
                self.assertIn("saasmetrics.io", m.rendered_body)
                self.assertIn("$1,250", m.rendered_body)

    def test_variable_interpolation_and_spin_text(self):
        """Test template variables and spintax render cleanly without leaking syntax."""
        # Add spin text to step 1
        CampaignService.save_campaign_step(
            campaign_id=self.campaign.id,
            step_number=1,
            subject="{{Quick question|Inquiry}} regarding {{domain}}",
            body="{{Hello|Hi}} {{first_name}}, {{domain}} is available for {{price}}.",
            timing_mode="After",
            delay_value=0,
            db_path=self.temp_db_path,
        )

        with get_db(self.temp_db_path) as db:
            cl = db.scalar(select(CampaignLead).where(CampaignLead.campaign_id == self.campaign.id))
            lead = db.get(Lead, cl.lead_id)
            camp = db.get(Campaign, self.campaign.id)
            step = db.scalar(select(CampaignEmailStep).where(CampaignEmailStep.campaign_id == self.campaign.id, CampaignEmailStep.step_number == 1))

            r_subj, r_body, _, _, _ = MessageRenderer.render_email(camp, lead, cl, step, db_path=self.temp_db_path)
            self.assertTrue(r_subj.startswith("Quick question") or r_subj.startswith("Inquiry"))
            self.assertIn("saasmetrics.io", r_subj)
            self.assertTrue(r_body.startswith("Hello") or r_body.startswith("Hi"))
            self.assertIn("$1,250", r_body)
            self.assertNotIn("{{", r_subj)
            self.assertNotIn("{{", r_body)

    def test_pause_and_resume_campaign(self):
        """Test pause and resume lifecycle."""
        CampaignExecutionService.start_campaign(self.campaign.id, db_path=self.temp_db_path)

        # Pause
        ok, _ = CampaignExecutionService.pause_campaign(self.campaign.id, db_path=self.temp_db_path)
        self.assertTrue(ok)
        camp = CampaignService.get_campaign(self.campaign.id, db_path=self.temp_db_path)
        self.assertEqual(camp.status, CampaignStatus.PAUSED)

        # Resume
        ok, _ = CampaignExecutionService.resume_campaign(self.campaign.id, db_path=self.temp_db_path)
        self.assertTrue(ok)
        camp = CampaignService.get_campaign(self.campaign.id, db_path=self.temp_db_path)
        self.assertEqual(camp.status, CampaignStatus.RUNNING)

    def test_stop_campaign_cancels_queue(self):
        """Test stopping campaign cancels pending messages."""
        CampaignExecutionService.start_campaign(self.campaign.id, db_path=self.temp_db_path)
        ok, _ = CampaignExecutionService.stop_campaign(self.campaign.id, db_path=self.temp_db_path)
        self.assertTrue(ok)

        with get_db(self.temp_db_path) as db:
            camp = db.get(Campaign, self.campaign.id)
            self.assertEqual(camp.status, CampaignStatus.STOPPED)

            messages = list(db.scalars(select(EmailMessage).where(EmailMessage.campaign_id == self.campaign.id)).all())
            for m in messages:
                self.assertEqual(m.status, "Cancelled")

    def test_recipient_stop_conditions(self):
        """Test marking lead Replied, Interested, Unsubscribed cancels future emails."""
        CampaignExecutionService.start_campaign(self.campaign.id, db_path=self.temp_db_path)

        with get_db(self.temp_db_path) as db:
            cl = db.scalar(select(CampaignLead).where(CampaignLead.campaign_id == self.campaign.id))
            cl_id = cl.id
            lead_email = cl.lead.email

        # Mark Replied
        CampaignExecutionService.mark_lead_replied(self.campaign.id, cl_id, db_path=self.temp_db_path)

        with get_db(self.temp_db_path) as db:
            cl_after = db.get(CampaignLead, cl_id)
            self.assertEqual(cl_after.status, "Replied")
            self.assertIsNotNone(cl_after.replied_at)

            msgs = list(db.scalars(select(EmailMessage).where(EmailMessage.campaign_lead_id == cl_id)).all())
            for m in msgs:
                self.assertEqual(m.status, "Cancelled")

        # Mark Unsubscribed should add to global suppression
        CampaignExecutionService.mark_lead_unsubscribed(self.campaign.id, cl_id, db_path=self.temp_db_path)
        self.assertTrue(SuppressionService.is_suppressed(lead_email, db_path=self.temp_db_path))

    @patch("domain_mailer.services.smtp_service.SMTPService.send_email")
    def test_send_engine_tick_success_and_followup_scheduling(self, mock_send):
        """Test sending engine processes due messages and automatically schedules step 2."""
        mock_send.return_value = (True, "Email sent successfully", "<mock-msg-id-123@domain.com>", "None")

        CampaignExecutionService.start_campaign(self.campaign.id, db_path=self.temp_db_path)

        # Run process tick
        processed = CampaignExecutionService.process_due_messages(limit_batch=10, db_path=self.temp_db_path)
        self.assertEqual(processed, 2)

        with get_db(self.temp_db_path) as db:
            # Step 1 messages are now Sent
            step1_msgs = list(db.scalars(select(EmailMessage).where(EmailMessage.sequence_number == 1)).all())
            for m in step1_msgs:
                self.assertEqual(m.status, "Sent")
                self.assertEqual(m.smtp_message_id, "<mock-msg-id-123@domain.com>")

            # Step 2 messages were automatically scheduled
            step2_msgs = list(db.scalars(select(EmailMessage).where(EmailMessage.sequence_number == 2)).all())
            self.assertEqual(len(step2_msgs), 2)
            for m in step2_msgs:
                self.assertEqual(m.status, "Pending")
                self.assertEqual(m.rendered_subject, "Following up on saasmetrics.io")

    @patch("domain_mailer.services.smtp_service.SMTPService.send_email")
    def test_send_engine_retry_backoff(self, mock_send):
        """Test temporary failure triggers retry backoff up to 3 attempts."""
        mock_send.return_value = (False, "Temporary connection drop", "<msg-retry@domain.com>", "Temporary")

        CampaignExecutionService.start_campaign(self.campaign.id, db_path=self.temp_db_path)
        processed = CampaignExecutionService.process_due_messages(limit_batch=10, db_path=self.temp_db_path)
        self.assertEqual(processed, 2)

        with get_db(self.temp_db_path) as db:
            msgs = list(db.scalars(select(EmailMessage).where(EmailMessage.campaign_id == self.campaign.id)).all())
            for m in msgs:
                self.assertEqual(m.status, "Retry")
                self.assertEqual(m.attempt_count, 1)
                self.assertIsNotNone(m.next_retry_at)

    def test_campaign_metrics_calculation(self):
        """Test isolated campaign metrics calculation."""
        CampaignExecutionService.start_campaign(self.campaign.id, db_path=self.temp_db_path)

        metrics = CampaignExecutionService.get_campaign_metrics(self.campaign.id, db_path=self.temp_db_path)
        self.assertEqual(metrics["total_leads"], 2)
        self.assertEqual(metrics["initial_sent"], 0)
        self.assertEqual(metrics["domain_name"], "saasmetrics.io")
        self.assertEqual(metrics["asking_price"], 1250)
        self.assertEqual(len(metrics["sequence_performance"]), 5)

if __name__ == "__main__":
    unittest.main()
