"""Tests for performance optimizations, batch metrics, and background SMTP workers."""

import unittest
from unittest.mock import MagicMock, patch
import os
import sys

from domain_mailer.config import APP_VERSION

try:
    import sqlalchemy
    from domain_mailer.services.campaign_execution_service import CampaignExecutionService
    from domain_mailer.services.email_account_service import EmailAccountService
    HAS_SQLALCHEMY = True
except ImportError:
    HAS_SQLALCHEMY = False


class TestPerformanceVersion(unittest.TestCase):
    def test_version_updated(self):
        """Ensure version is properly bumped to 0.7.1."""
        self.assertEqual(APP_VERSION, "0.7.1")


@unittest.skipUnless(HAS_SQLALCHEMY, "SQLAlchemy required for batch metrics and worker tests")
class TestPerformanceHotfix(unittest.TestCase):
    def test_get_all_card_metrics_batch_empty(self):
        """Batch metrics with empty list returns empty dict without DB queries."""
        metrics = CampaignExecutionService.get_all_card_metrics_batch([])
        self.assertEqual(metrics, {})

    @patch("domain_mailer.services.campaign_execution_service.get_db")
    def test_get_all_card_metrics_batch_populated(self, mock_get_db):
        """Verify batch aggregation queries are constructed and mapped properly."""
        mock_session = MagicMock()
        mock_get_db.return_value.__enter__.return_value = mock_session

        # Mock results for:
        # 1. lead counts: (camp_id, count)
        # 2. sent counts: (camp_id, count)
        # 3. reply counts: (camp_id, count)
        mock_session.execute.side_effect = [
            [(1, 150), (2, 200)],  # total_leads
            [(1, 45), (2, 80)],    # initial_sent
            [(1, 3), (2, 12)],     # replies
        ]

        batch = CampaignExecutionService.get_all_card_metrics_batch([1, 2])

        self.assertIn(1, batch)
        self.assertIn(2, batch)
        self.assertEqual(batch[1]["total_leads"], 150)
        self.assertEqual(batch[1]["initial_sent"], 45)
        self.assertEqual(batch[1]["replies"], 3)

        self.assertEqual(batch[2]["total_leads"], 200)
        self.assertEqual(batch[2]["initial_sent"], 80)
        self.assertEqual(batch[2]["replies"], 12)

    @patch("domain_mailer.services.smtp_service.SMTPService.test_connection")
    def test_smtp_test_worker(self, mock_test_conn):
        """Test SMTPTestWorker background execution and signal emission."""
        try:
            from PySide6.QtWidgets import QApplication
            app = QApplication.instance() or QApplication(sys.argv)
            from domain_mailer.ui.workers.smtp_test_worker import SMTPTestWorker
        except ImportError:
            self.skipTest("PySide6 not installed in current environment")
            return

        mock_test_conn.return_value = (True, "Connection OK")

        worker = SMTPTestWorker(
            host="smtp.example.com",
            port=587,
            security="STARTTLS",
            username="test@example.com",
            password="secretpassword",
        )

        results = []
        worker.result_ready.connect(lambda s, m: results.append((s, m)))
        worker.run()  # Direct synchronous invocation of run logic

        self.assertEqual(len(results), 1)
        self.assertTrue(results[0][0])
        self.assertEqual(results[0][1], "Connection OK")

    def test_email_account_service_aliases(self):
        """Ensure get_account_by_id and test_smtp_connection aliases exist."""
        self.assertTrue(hasattr(EmailAccountService, "get_account_by_id"))
        self.assertTrue(hasattr(EmailAccountService, "test_smtp_connection"))


if __name__ == "__main__":
    unittest.main()
