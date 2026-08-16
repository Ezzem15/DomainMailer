"""Tests for settings persistence and default prompt configurations."""

import unittest
import tempfile
from pathlib import Path

try:
    import sqlalchemy
    from domain_mailer.database.session import init_db
    from domain_mailer.services.settings_service import SettingsService
    from domain_mailer.config import DEFAULT_DOMAIN_SALES_PROMPT
    HAS_SQLALCHEMY = True
except ImportError:
    HAS_SQLALCHEMY = False

@unittest.skipUnless(HAS_SQLALCHEMY, "SQLAlchemy required for ORM tests")
class TestSettingsService(unittest.TestCase):
    def setUp(self):
        self.temp_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.db_path = self.temp_file.name
        self.temp_file.close()
        init_db(self.db_path)

    def tearDown(self):
        Path(self.db_path).unlink(missing_ok=True)

    def test_ai_settings_roundtrip(self):
        SettingsService.save_ai_settings(
            base_url="https://api.custom-ai.com/v1",
            model="custom-gpt-4o",
            api_key="secret-key-12345",
            db_path=self.db_path,
        )
        ai = SettingsService.get_ai_settings(db_path=self.db_path)
        self.assertEqual(ai["base_url"], "https://api.custom-ai.com/v1")
        self.assertEqual(ai["model"], "custom-gpt-4o")
        self.assertEqual(ai["api_key"], "secret-key-12345")

    def test_prompt_defaults_and_factuality_rules(self):
        prompts = SettingsService.get_prompts(db_path=self.db_path)
        sales_prompt = prompts["domain_sales_prompt"]
        self.assertIn("CPC", sales_prompt)
        self.assertIn("Search volume", sales_prompt)
        self.assertIn("omit", sales_prompt)
        self.assertIn("{{domain}}", sales_prompt)
        self.assertIn("{{price}}", sales_prompt)

    def test_general_settings_roundtrip(self):
        timings = {"followup_1": 2, "followup_2": 3, "followup_3": 6, "followup_4": 9}
        SettingsService.save_general_settings(default_followups=4, timings=timings, db_path=self.db_path)

        gen = SettingsService.get_general_settings(db_path=self.db_path)
        self.assertEqual(gen["default_followups"], 4)
        self.assertEqual(gen["timings"]["followup_1"], 2)
        self.assertEqual(gen["timings"]["followup_4"], 9)

if __name__ == "__main__":
    unittest.main()
