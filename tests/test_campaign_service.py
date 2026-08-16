"""Tests for Campaign model, associations, and CampaignService."""

import unittest
import tempfile
from pathlib import Path

try:
    import sqlalchemy
    from domain_mailer.database.session import init_db
    from domain_mailer.database.models import CampaignStatus, Lead
    from domain_mailer.services.lead_service import LeadService
    from domain_mailer.services.campaign_service import CampaignService
    HAS_SQLALCHEMY = True
except ImportError:
    HAS_SQLALCHEMY = False

@unittest.skipUnless(HAS_SQLALCHEMY, "SQLAlchemy required for ORM tests")
class TestCampaignService(unittest.TestCase):
    def setUp(self):
        self.temp_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.db_path = self.temp_file.name
        self.temp_file.close()
        init_db(self.db_path)

    def tearDown(self):
        Path(self.db_path).unlink(missing_ok=True)

    def test_campaign_creation_and_normalization(self):
        camp = CampaignService.create_campaign(
            domain_name="https://WWW.BrandVenture.AI/",
            asking_price="$999",
            db_path=self.db_path,
        )
        self.assertEqual(camp.domain_name, "brandventure.ai")
        self.assertEqual(camp.asking_price, 999)
        self.assertEqual(camp.status, CampaignStatus.DRAFT)
        self.assertEqual(camp.current_step, 1)

    def test_campaign_price_validation(self):
        with self.assertRaises(ValueError):
            CampaignService.create_campaign(domain_name="test.com", asking_price=-50, db_path=self.db_path)

        with self.assertRaises(ValueError):
            CampaignService.create_campaign(domain_name="test.com", asking_price="invalid", db_path=self.db_path)

    def test_add_lead_and_prevent_duplicate_association(self):
        camp = CampaignService.create_campaign(domain_name="techflow.io", asking_price=499, db_path=self.db_path)
        lead1 = LeadService.create_lead(email="investor@venture.com", db_path=self.db_path)

        # First association -> True
        added = CampaignService.add_lead_to_campaign(camp.id, lead1.id, db_path=self.db_path)
        self.assertTrue(added)

        # Second association -> False (prevented duplicate)
        added_again = CampaignService.add_lead_to_campaign(camp.id, lead1.id, db_path=self.db_path)
        self.assertFalse(added_again)

        count = CampaignService.get_campaign_lead_count(camp.id, db_path=self.db_path)
        self.assertEqual(count, 1)

    def test_add_one_lead_to_campaign(self):
        camp = CampaignService.create_campaign(domain_name="cloudbase.com", asking_price=1200, db_path=self.db_path)
        lead, is_new = CampaignService.add_one_lead_to_campaign(
            camp.id,
            email="buyer@enterprise.org",
            first_name="Alex",
            last_name="Rivers",
            company="Enterprise Org",
            db_path=self.db_path,
        )
        self.assertTrue(is_new)
        self.assertEqual(lead.email, "buyer@enterprise.org")
        self.assertEqual(lead.full_name, "Alex Rivers")

        # Adding same email again -> associates without duplicating
        lead2, is_new2 = CampaignService.add_one_lead_to_campaign(
            camp.id,
            email="BUYER@enterprise.org",
            db_path=self.db_path,
        )
        self.assertFalse(is_new2)
        self.assertEqual(lead2.id, lead.id)

    def test_paste_leads_to_campaign(self):
        camp = CampaignService.create_campaign(domain_name="saashub.com", asking_price=500, db_path=self.db_path)
        paste_text = """
        CEO John, john@corp.com, Corp Inc
        CTO Jane, jane@tech.io, Tech IO
        JOHN@CORP.COM
        invalid line without email
        """
        stats = CampaignService.paste_leads_to_campaign(camp.id, paste_text, db_path=self.db_path)
        self.assertEqual(stats["added"], 2)
        self.assertEqual(stats["skipped_duplicates"], 1)
        self.assertEqual(stats["error_count"], 1)

        leads = CampaignService.get_campaign_leads(camp.id, db_path=self.db_path)
        self.assertEqual(len(leads), 2)

    def test_remove_lead_from_campaign_preserves_lead(self):
        camp = CampaignService.create_campaign(domain_name="crypto.net", asking_price=2500, db_path=self.db_path)
        lead, _ = CampaignService.add_one_lead_to_campaign(
            camp.id, email="investor@crypto.net", first_name="Satoshi", db_path=self.db_path
        )

        # Remove from campaign
        removed = CampaignService.remove_lead_from_campaign(camp.id, lead.id, db_path=self.db_path)
        self.assertTrue(removed)

        # Association count is 0
        self.assertEqual(CampaignService.get_campaign_lead_count(camp.id, db_path=self.db_path), 0)

        # Global lead still exists!
        global_lead = LeadService.get_lead_by_id(lead.id, db_path=self.db_path)
        self.assertNotNull = self.assertIsNotNone(global_lead)
        self.assertEqual(global_lead.email, "investor@crypto.net")

    def test_update_campaign_and_draft_persistence(self):
        camp = CampaignService.create_campaign(domain_name="draftdomain.com", asking_price=300, db_path=self.db_path)
        updated = CampaignService.update_campaign(
            camp.id,
            domain_name="https://FinalDomain.com",
            asking_price=750,
            current_step=2,
            db_path=self.db_path,
        )
        self.assertEqual(updated.domain_name, "finaldomain.com")
        self.assertEqual(updated.asking_price, 750)
        self.assertEqual(updated.current_step, 2)

    def test_duplicate_campaign(self):
        camp = CampaignService.create_campaign(domain_name="original.io", asking_price=900, db_path=self.db_path)
        CampaignService.add_one_lead_to_campaign(camp.id, email="contact1@lead.com", db_path=self.db_path)
        CampaignService.add_one_lead_to_campaign(camp.id, email="contact2@lead.com", db_path=self.db_path)

        duplicated = CampaignService.duplicate_campaign(camp.id, db_path=self.db_path)
        self.assertNotEqual(duplicated.id, camp.id)
        self.assertEqual(duplicated.domain_name, "original.io")
        self.assertEqual(duplicated.asking_price, 900)
        self.assertEqual(duplicated.status, CampaignStatus.DRAFT)

        # Both campaigns have the 2 leads
        self.assertEqual(CampaignService.get_campaign_lead_count(duplicated.id, db_path=self.db_path), 2)
        self.assertEqual(CampaignService.get_campaign_lead_count(camp.id, db_path=self.db_path), 2)

    def test_delete_campaign_preserves_global_leads(self):
        camp = CampaignService.create_campaign(domain_name="tobedeleted.org", asking_price=400, db_path=self.db_path)
        lead, _ = CampaignService.add_one_lead_to_campaign(camp.id, email="permanent@lead.com", db_path=self.db_path)

        # Delete campaign
        deleted = CampaignService.delete_campaign(camp.id, db_path=self.db_path)
        self.assertTrue(deleted)

        self.assertIsNone(CampaignService.get_campaign(camp.id, db_path=self.db_path))

        # Global lead MUST still exist
        global_lead = LeadService.get_lead_by_id(lead.id, db_path=self.db_path)
        self.assertIsNotNone(global_lead)
        self.assertEqual(global_lead.email, "permanent@lead.com")

if __name__ == "__main__":
    unittest.main()
