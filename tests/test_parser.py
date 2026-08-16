"""Tests for pasted lead parsing and CSV import parsing."""

import unittest
from domain_mailer.services.parser import (
    parse_pasted_leads,
    detect_csv_headers,
    parse_csv_content,
    normalize_email,
    normalize_domain,
    validate_price,
)

class TestParser(unittest.TestCase):
    def test_normalize_email(self):
        self.assertEqual(normalize_email("  User@Example.COM  "), "user@example.com")
        self.assertEqual(normalize_email(""), "")

    def test_normalize_domain(self):
        self.assertEqual(normalize_domain("https://ExampleDomain.com/"), "exampledomain.com")
        self.assertEqual(normalize_domain("www.ExampleDomain.com"), "exampledomain.com")
        self.assertEqual(normalize_domain("http://www.ExampleDomain.com/path?test=1"), "exampledomain.com")
        self.assertEqual(normalize_domain("   AIStartup.io  "), "aistartup.io")
        self.assertEqual(normalize_domain(""), "")

    def test_validate_price(self):
        valid, price, err = validate_price("499")
        self.assertTrue(valid)
        self.assertEqual(price, 499)

        valid, price, err = validate_price("$1,250")
        self.assertTrue(valid)
        self.assertEqual(price, 1250)

        valid, price, err = validate_price("-50")
        self.assertFalse(valid)
        self.assertIn("greater than 0", err)

        valid, price, err = validate_price("abc")
        self.assertFalse(valid)
        self.assertIn("valid numeric price", err)

        valid, price, err = validate_price("")
        self.assertFalse(valid)
        self.assertIn("required", err)

    def test_parse_pasted_single_emails(self):
        text = """
        alice@domain.com
        bob@domain.org
        """
        res = parse_pasted_leads(text)
        self.assertEqual(res.total_rows, 2)
        self.assertEqual(res.success_count, 2)
        self.assertEqual(res.leads[0].email, "alice@domain.com")
        self.assertEqual(res.leads[1].email, "bob@domain.org")

    def test_parse_pasted_with_name_and_company(self):
        text = """
        John Smith, john@acme.com, Acme Corporation
        Sarah Connor, sarah@cyberdyne.com, Cyberdyne Systems
        invalid-line-without-email
        """
        res = parse_pasted_leads(text)
        self.assertEqual(res.total_rows, 3)
        self.assertEqual(res.success_count, 2)
        self.assertEqual(res.error_count, 1)
        self.assertEqual(res.leads[0].first_name, "John")
        self.assertEqual(res.leads[0].last_name, "Smith")
        self.assertEqual(res.leads[0].company, "Acme Corporation")
        self.assertEqual(res.leads[1].first_name, "Sarah")
        self.assertEqual(res.leads[1].company, "Cyberdyne Systems")

    def test_detect_csv_headers(self):
        headers = ["First Name", "Last Name", "Email Address", "Company Name"]
        detected = detect_csv_headers(headers)
        self.assertEqual(detected["first_name"], "First Name")
        self.assertEqual(detected["last_name"], "Last Name")
        self.assertEqual(detected["email"], "Email Address")
        self.assertEqual(detected["company"], "Company Name")

    def test_parse_csv_content_automatic(self):
        csv_data = """first_name,last_name,email,company
Alice,Walker,alice@walker.com,Walker Inc
Bob,Marley,bob@reggae.com,Island Records
"""
        res = parse_csv_content(csv_data)
        self.assertEqual(res.total_rows, 2)
        self.assertEqual(res.success_count, 2)
        self.assertEqual(res.leads[0].first_name, "Alice")
        self.assertEqual(res.leads[0].email, "alice@walker.com")
        self.assertEqual(res.leads[1].company, "Island Records")

if __name__ == "__main__":
    unittest.main()
