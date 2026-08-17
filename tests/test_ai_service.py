"""Tests for AIService prompt formatting, JSON sanitization, and mocked generation."""

import unittest
from unittest.mock import patch, MagicMock
from domain_mailer.services.ai_service import AIService, STRICT_FACTUALITY_INSTRUCTION

class TestAIService(unittest.TestCase):
    def test_clean_json_text(self):
        # Markdown fenced code block
        raw1 = "```json\n{\"initial\": {\"subject\": \"Hello\", \"body\": \"World\"}}\n```"
        clean1 = AIService._clean_json_text(raw1)
        self.assertEqual(clean1, '{"initial": {"subject": "Hello", "body": "World"}}')

        # Generic markdown code block
        raw2 = "```\n{\"key\": 123}\n```"
        clean2 = AIService._clean_json_text(raw2)
        self.assertEqual(clean2, '{"key": 123}')

        # Text with prefix/suffix outside braces
        raw3 = "Here is your JSON output:\n{\"key\": \"val\"}\nHope this helps!"
        clean3 = AIService._clean_json_text(raw3)
        self.assertEqual(clean3, '{"key": "val"}')

    def test_render_prompt_strict_factuality_always_present(self):
        rendered = AIService.render_prompt(
            master_prompt="You are an outbound expert for domain {{domain}} priced at ${{price}}.",
            domain="venturehub.ai",
            price=1500,
            verified_data=None,
        )
        self.assertIn("STRICT FACTUALITY RULE", rendered)
        self.assertIn("You must NEVER invent, estimate, infer, approximate, or fabricate", rendered)
        self.assertIn("venturehub.ai", rendered)
        self.assertIn("$1500", rendered)

    def test_render_prompt_with_verified_data(self):
        v_data = {
            "search_volume": "10,000 / mo",
            "cpc": "$3.20",
            "comparable_sales": "hubai.com sold for $20k",
            "redirect_examples": "hub.io",
        }
        rendered = AIService.render_prompt(
            master_prompt="Domain: {{domain}}, Price: ${{price}}",
            domain="superventure.com",
            price=3000,
            verified_data=v_data,
        )
        self.assertIn("VERIFIED DATA METRICS (APPROVED TO MENTION)", rendered)
        self.assertIn("Search Volume: 10,000 / mo", rendered)
        self.assertIn("CPC: $3.20", rendered)
        self.assertIn("Comparable Sales: hubai.com sold for $20k", rendered)

    @patch.object(AIService, "_make_http_post")
    def test_test_connection_success(self, mock_http_post):
        mock_http_post.return_value = (200, '{"id": "test"}', {"id": "test"})

        success, msg = AIService.test_connection(
            base_url="https://api.openai.com/v1",
            api_key="sk-testkey123",
            model="gpt-4o-mini",
        )
        self.assertTrue(success)
        self.assertIn("Connection successful", msg)

    @patch.object(AIService, "_make_http_post")
    def test_generate_email_sequence_mocked(self, mock_http_post):
        content = """```json
        {
            "initial": {"subject": "Acquire nexus.ai", "body": "Hi {{first_name}}, nexus.ai is available."},
            "followup_1": {"subject": "Re: nexus.ai", "body": "Quick follow-up regarding nexus.ai."},
            "followup_2": {"subject": "nexus.ai opportunity", "body": "Checking if you received my prior note."},
            "followup_3": {"subject": "Pricing for nexus.ai", "body": "We are open to offers on nexus.ai."},
            "followup_4": {"subject": "Final note on nexus.ai", "body": "Closing the file on nexus.ai."}
        }
        ```"""
        mock_http_post.return_value = (200, "ok", {"choices": [{"message": {"content": content}}]})

        result = AIService.generate_email_sequence(
            base_url="https://api.openai.com/v1",
            api_key="sk-test",
            model="gpt-4o-mini",
            domain="nexus.ai",
            price=2500,
        )

        self.assertIn("initial", result)
        self.assertIn("followup_1", result)
        self.assertIn("followup_2", result)
        self.assertIn("followup_3", result)
        self.assertIn("followup_4", result)
        self.assertEqual(result["initial"]["subject"], "Acquire nexus.ai")
        self.assertEqual(result["followup_4"]["subject"], "Final note on nexus.ai")

    @patch.object(AIService, "_make_http_post")
    def test_generate_single_step_mocked(self, mock_http_post):
        mock_http_post.return_value = (
            200,
            "ok",
            {"choices": [{"message": {"content": '{"subject": "Fresh Follow-up 2", "body": "Brand new follow-up 2 body."}'}}]},
        )

        result = AIService.generate_single_step(
            base_url="https://api.openai.com/v1",
            api_key="sk-test",
            model="gpt-4o-mini",
            domain="nexus.ai",
            price=2500,
            step_number=3,
        )

        self.assertEqual(result["subject"], "Fresh Follow-up 2")
        self.assertEqual(result["body"], "Brand new follow-up 2 body.")

    @patch.object(AIService, "_make_http_post")
    def test_generate_variants_mocked(self, mock_http_post):
        mock_variants_json = """```json
        [
            {"variant_key": "A", "subject": "Original subject", "body": "Original body"},
            {"variant_key": "B", "subject": "Alternative subject B", "body": "Alternative body B"},
            {"variant_key": "C", "subject": "Alternative subject C", "body": "Alternative body C"}
        ]
        ```"""
        mock_http_post.return_value = (
            200,
            "ok",
            {"choices": [{"message": {"content": mock_variants_json}}]},
        )

        variants = AIService.generate_variants(
            base_url="https://api.openai.com/v1",
            api_key="sk-test",
            model="gpt-4o-mini",
            domain="brandcloud.com",
            price=5000,
            original_subject="Original subject",
            original_body="Original body",
            test_mode="Subject Only",
            variant_count=3,
        )

        self.assertEqual(len(variants), 2)
        self.assertEqual(variants[0]["variant_key"], "B")
        self.assertEqual(variants[0]["subject"], "Alternative subject B")
        self.assertEqual(variants[1]["variant_key"], "C")

if __name__ == "__main__":
    unittest.main()
