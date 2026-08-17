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

    def test_ensure_default_steps_and_save_step(self):
        camp = CampaignService.create_campaign(domain_name="emailsteps.com", asking_price=750, db_path=self.db_path)
        
        # Ensures 5 default empty steps
        steps = CampaignService.ensure_default_steps(camp.id, db_path=self.db_path)
        self.assertEqual(len(steps), 5)
        self.assertEqual(steps[0].step_number, 1)
        self.assertEqual(steps[0].step_type, "Initial")
        self.assertEqual(steps[1].step_type, "FollowUp")

        # Save single step updates
        updated_step = CampaignService.save_campaign_step(
            campaign_id=camp.id,
            step_number=1,
            subject="Interested in emailsteps.com?",
            body="Hi {{first_name}}, I noticed your brand...",
            timing_mode="After",
            delay_value=0,
            delay_unit="Days",
            db_path=self.db_path,
        )
        self.assertEqual(updated_step.subject, "Interested in emailsteps.com?")
        self.assertEqual(updated_step.body, "Hi {{first_name}}, I noticed your brand...")

        # Re-fetch steps from DB
        fetched = CampaignService.get_campaign_steps(camp.id, db_path=self.db_path)
        self.assertEqual(len(fetched), 5)
        self.assertEqual(fetched[0].subject, "Interested in emailsteps.com?")

    def test_save_all_campaign_steps(self):
        camp = CampaignService.create_campaign(domain_name="multisteps.com", asking_price=1500, db_path=self.db_path)
        steps_data = [
            {"step_number": 1, "step_type": "Initial", "subject": "Subj 1", "body": "Body 1"},
            {"step_number": 2, "step_type": "FollowUp", "subject": "Subj 2", "body": "Body 2", "delay_value": 3, "delay_unit": "Days"},
            {"step_number": 3, "step_type": "FollowUp", "subject": "Subj 3", "body": "Body 3", "delay_value": 5, "delay_unit": "Days"},
            {"step_number": 4, "step_type": "FollowUp", "subject": "Subj 4", "body": "Body 4", "delay_value": 7, "delay_unit": "Days"},
            {"step_number": 5, "step_type": "FollowUp", "subject": "Subj 5", "body": "Body 5", "delay_value": 10, "delay_unit": "Days"},
        ]
        saved = CampaignService.save_all_campaign_steps(camp.id, steps_data, db_path=self.db_path)
        self.assertEqual(len(saved), 5)
        self.assertEqual(saved[4].subject, "Subj 5")
        self.assertEqual(saved[4].delay_value, 10)

    def test_duplicate_campaign_copies_email_steps(self):
        camp = CampaignService.create_campaign(domain_name="stepcopy.io", asking_price=2000, db_path=self.db_path)
        CampaignService.save_campaign_step(
            camp.id,
            step_number=1,
            subject="Custom Initial",
            body="Custom Initial Body",
            db_path=self.db_path,
        )
        CampaignService.save_campaign_step(
            camp.id,
            step_number=2,
            subject="Custom Follow-up 1",
            body="Custom Follow-up Body",
            delay_value=4,
            db_path=self.db_path,
        )

        duplicated = CampaignService.duplicate_campaign(camp.id, db_path=self.db_path)
        dup_steps = CampaignService.get_campaign_steps(duplicated.id, db_path=self.db_path)
        self.assertEqual(len(dup_steps), 2)
        self.assertEqual(dup_steps[0].subject, "Custom Initial")
        self.assertEqual(dup_steps[1].subject, "Custom Follow-up 1")
        self.assertEqual(dup_steps[1].delay_value, 4)

    def test_variant_crud_and_validation(self):
        camp = CampaignService.create_campaign(domain_name="abtest.com", asking_price=3000, db_path=self.db_path)
        step = CampaignService.save_campaign_step(
            camp.id,
            step_number=1,
            subject="Initial Subject",
            body="Initial Body",
            db_path=self.db_path,
        )

        variants_data = [
            {"variant_key": "A", "subject": "Subject A", "body": "Body A", "allocation_percent": 50},
            {"variant_key": "B", "subject": "Subject B", "body": "Body B", "allocation_percent": 50},
        ]
        saved = CampaignService.save_step_variants(
            step_id=step.id,
            variants_data=variants_data,
            ab_testing_enabled=True,
            ab_test_mode="Subject Only",
            spin_text_enabled=True,
            db_path=self.db_path,
        )
        self.assertEqual(len(saved), 2)

        # Retrieve step and variants
        db_step = CampaignService.get_campaign_steps(camp.id, db_path=self.db_path)[0]
        self.assertTrue(db_step.ab_testing_enabled)
        self.assertEqual(db_step.ab_test_mode, "Subject Only")
        self.assertTrue(db_step.spin_text_enabled)

        vars_list = CampaignService.get_step_variants(step.id, db_path=self.db_path)
        self.assertEqual(len(vars_list), 2)
        self.assertEqual(vars_list[0].variant_key, "A")
        self.assertEqual(vars_list[1].variant_key, "B")

    def test_variant_allocation_sum_validation(self):
        camp = CampaignService.create_campaign(domain_name="abfail.com", asking_price=1000, db_path=self.db_path)
        step = CampaignService.save_campaign_step(camp.id, step_number=1, db_path=self.db_path)

        invalid_variants = [
            {"variant_key": "A", "subject": "Subj A", "allocation_percent": 40},
            {"variant_key": "B", "subject": "Subj B", "allocation_percent": 40},
        ]
        with self.assertRaises(ValueError):
            CampaignService.save_step_variants(
                step_id=step.id,
                variants_data=invalid_variants,
                ab_testing_enabled=True,
                db_path=self.db_path,
            )

    def test_deterministic_lead_assignment(self):
        camp = CampaignService.create_campaign(domain_name="stableassign.com", asking_price=2500, db_path=self.db_path)
        lead = LeadService.create_lead(email="testlead@corp.com", db_path=self.db_path)
        CampaignService.add_lead_to_campaign(camp.id, lead.id, db_path=self.db_path)

        c_leads = CampaignService.get_campaign_leads(camp.id, db_path=self.db_path)
        camp_lead_id = c_leads[0].id

        step = CampaignService.save_campaign_step(camp.id, step_number=1, db_path=self.db_path)
        CampaignService.save_step_variants(
            step_id=step.id,
            variants_data=[
                {"variant_key": "A", "subject": "A", "allocation_percent": 50},
                {"variant_key": "B", "subject": "B", "allocation_percent": 50},
            ],
            ab_testing_enabled=True,
            db_path=self.db_path,
        )

        assigned_var1 = CampaignService.assign_lead_to_variant(camp_lead_id, step.id, db_path=self.db_path)
        self.assertIsNotNone(assigned_var1)

        # Call again -> must return identical assignment
        assigned_var2 = CampaignService.assign_lead_to_variant(camp_lead_id, step.id, db_path=self.db_path)
        self.assertEqual(assigned_var1.id, assigned_var2.id)
        self.assertEqual(assigned_var1.variant_key, assigned_var2.variant_key)

    def test_duplicate_campaign_copies_variants(self):
        camp = CampaignService.create_campaign(domain_name="dupvariants.com", asking_price=5000, db_path=self.db_path)
        step = CampaignService.save_campaign_step(camp.id, step_number=1, db_path=self.db_path)
        CampaignService.save_step_variants(
            step_id=step.id,
            variants_data=[
                {"variant_key": "A", "subject": "Orig A", "allocation_percent": 30},
                {"variant_key": "B", "subject": "Orig B", "allocation_percent": 70},
            ],
            ab_testing_enabled=True,
            ab_test_mode="Subject + Body",
            spin_text_enabled=True,
            db_path=self.db_path,
        )

        duplicated = CampaignService.duplicate_campaign(camp.id, db_path=self.db_path)
        dup_steps = CampaignService.get_campaign_steps(duplicated.id, db_path=self.db_path)
        self.assertEqual(len(dup_steps), 1)
        self.assertTrue(dup_steps[0].ab_testing_enabled)
        self.assertEqual(dup_steps[0].ab_test_mode, "Subject + Body")
        self.assertTrue(dup_steps[0].spin_text_enabled)

        dup_variants = CampaignService.get_step_variants(dup_steps[0].id, db_path=self.db_path)
        self.assertEqual(len(dup_variants), 2)
        self.assertEqual(dup_variants[0].variant_key, "A")
        self.assertEqual(dup_variants[0].allocation_percent, 30)
        self.assertEqual(dup_variants[1].variant_key, "B")
        self.assertEqual(dup_variants[1].allocation_percent, 70)

if __name__ == "__main__":
    unittest.main()
