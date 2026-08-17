"""Unit tests for SpinService (Phase 4: Spintax Engine)."""

import unittest
from domain_mailer.services.spin_service import SpinService

class TestSpinService(unittest.TestCase):
    def test_validate_valid_syntax(self):
        valid_cases = [
            "Hello world",
            "{{Hello|Hi|Hey}} {{domain}} is for sale!",
            "{{Quick|Fast}} and {{simple|easy}} process.",
            "Special price of ${{asking_price}} for {{first_name}}.",
            "{{A|B|C|D|E}}",
        ]
        for text in valid_cases:
            is_valid, err = SpinService.validate_syntax(text)
            self.assertTrue(is_valid, f"Expected '{text}' to be valid, got err: {err}")
            self.assertIsNone(err)

    def test_validate_invalid_unclosed_brace(self):
        text = "Hello {{domain|brand"
        is_valid, err = SpinService.validate_syntax(text)
        self.assertFalse(is_valid)
        self.assertEqual(err, "Check the Spin Text syntax.")

    def test_validate_invalid_unopened_brace(self):
        text = "Hello domain|brand}}"
        is_valid, err = SpinService.validate_syntax(text)
        self.assertFalse(is_valid)
        self.assertEqual(err, "Check the Spin Text syntax.")

    def test_validate_invalid_empty_alternative(self):
        text = "Hello {{Hi||Hey}} there"
        is_valid, err = SpinService.validate_syntax(text)
        self.assertFalse(is_valid)
        self.assertEqual(err, "Check the Spin Text syntax.")

    def test_deterministic_spin_with_seed(self):
        text = "{{Hi|Hello|Hey}} {{first_name}}, would you be interested in {{domain}}?"
        out1 = SpinService.spin(text, seed=42)
        out2 = SpinService.spin(text, seed=42)
        self.assertEqual(out1, out2)

        # Ensure template variables without pipe are preserved
        self.assertIn("{{first_name}}", out1)
        self.assertIn("{{domain}}", out1)

    def test_spin_resolves_all_tokens(self):
        text = "{{OptionA|OptionB}} {{1|2|3}}"
        result = SpinService.spin(text, seed=123)
        self.assertTrue("OptionA" in result or "OptionB" in result)
        self.assertTrue("1" in result or "2" in result or "3" in result)
        self.assertNotIn("{{OptionA|OptionB}}", result)

    def test_generate_previews(self):
        text = "{{Hi|Hello|Greetings}} from {{Acme|DomainCo}}!"
        previews = SpinService.generate_previews(text, count=3, base_seed=10)
        self.assertEqual(len(previews), 3)
        for p in previews:
            self.assertTrue("Hi" in p or "Hello" in p or "Greetings" in p)
            self.assertTrue("Acme" in p or "DomainCo" in p)

    def test_empty_or_plain_text(self):
        self.assertEqual(SpinService.spin(""), "")
        self.assertEqual(SpinService.spin("Just plain text"), "Just plain text")
