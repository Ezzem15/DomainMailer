"""Tests for Lead model and LeadService."""

import unittest
import tempfile
from pathlib import Path

try:
    import sqlalchemy
    from domain_mailer.database.session import init_db
    from domain_mailer.database.models import LeadStatus
    from domain_mailer.services.lead_service import (
        LeadService,
        DuplicateLeadError,
        InvalidEmailError,
    )
    from domain_mailer.services.parser import ParsedLead
    HAS_SQLALCHEMY = True
except ImportError:
    HAS_SQLALCHEMY = False

@unittest.skipUnless(HAS_SQLALCHEMY, "SQLAlchemy required for ORM tests")
class TestLeadService(unittest.TestCase):
    def setUp(self):
        self.temp_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.db_path = self.temp_file.name
        self.temp_file.close()
        init_db(self.db_path)

    def tearDown(self):
        Path(self.db_path).unlink(missing_ok=True)

    def test_create_lead_success(self):
        lead = LeadService.create_lead(
            email="CEO@ACME.COM",
            first_name="Jane",
            last_name="Doe",
            company="Acme Corp",
            db_path=self.db_path,
        )
        self.assertEqual(lead.email, "ceo@acme.com")
        self.assertEqual(lead.first_name, "Jane")
        self.assertEqual(lead.last_name, "Doe")
        self.assertEqual(lead.company, "Acme Corp")
        self.assertEqual(lead.full_name, "Jane Doe")
        self.assertEqual(lead.status, LeadStatus.NEW)

    def test_duplicate_lead_prevention(self):
        LeadService.create_lead(email="test@example.com", db_path=self.db_path)
        with self.assertRaises(DuplicateLeadError):
            LeadService.create_lead(email="TEST@example.com", db_path=self.db_path)

    def test_invalid_email(self):
        with self.assertRaises(InvalidEmailError):
            LeadService.create_lead(email="notanemail", db_path=self.db_path)

    def test_search_leads(self):
        LeadService.create_lead(email="alice@techcorp.io", first_name="Alice", company="TechCorp", db_path=self.db_path)
        LeadService.create_lead(email="bob@sales.com", first_name="Bob", company="SalesInc", db_path=self.db_path)

        results = LeadService.get_all_leads(search="techcorp", db_path=self.db_path)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].email, "alice@techcorp.io")

        results_name = LeadService.get_all_leads(search="bob", db_path=self.db_path)
        self.assertEqual(len(results_name), 1)
        self.assertEqual(results_name[0].first_name, "Bob")

    def test_batch_insert(self):
        parsed = [
            ParsedLead(email="one@alpha.com", first_name="One"),
            ParsedLead(email="ONE@ALPHA.COM", first_name="One Dup"),
            ParsedLead(email="two@beta.com", first_name="Two"),
        ]
        res = LeadService.batch_insert_leads(parsed, skip_duplicates=True, db_path=self.db_path)
        self.assertEqual(res["added"], 2)
        self.assertEqual(res["skipped_duplicates"], 1)

    def test_update_and_delete_lead(self):
        lead = LeadService.create_lead(email="toupdate@domain.com", db_path=self.db_path)
        updated = LeadService.update_lead(
            lead.id,
            first_name="UpdatedName",
            status=LeadStatus.INTERESTED,
            db_path=self.db_path,
        )
        self.assertEqual(updated.first_name, "UpdatedName")
        self.assertEqual(updated.status, LeadStatus.INTERESTED)

        deleted = LeadService.delete_lead(lead.id, db_path=self.db_path)
        self.assertTrue(deleted)
        self.assertIsNone(LeadService.get_lead_by_id(lead.id, db_path=self.db_path))

if __name__ == "__main__":
    unittest.main()
