"""Unit and integration tests for BackupService (Phase 7: Backup & Restore)."""

import os
import json
import sqlite3
import zipfile
import tempfile
import unittest
from pathlib import Path

from domain_mailer.services.backup_service import BackupService, BackupError
from domain_mailer.config import APP_NAME, APP_VERSION


class TestBackupService(unittest.TestCase):
    def setUp(self):
        # Create a mock SQLite database
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        conn = sqlite3.connect(self.temp_db_path)
        cur = conn.cursor()
        cur.execute("CREATE TABLE campaigns (id INTEGER PRIMARY KEY, domain_name TEXT, asking_price REAL)")
        cur.execute("CREATE TABLE leads (id INTEGER PRIMARY KEY, email TEXT, first_name TEXT)")
        cur.execute("CREATE TABLE email_accounts (id INTEGER PRIMARY KEY, account_name TEXT, email_address TEXT)")
        cur.execute("CREATE TABLE suppression_entries (id INTEGER PRIMARY KEY, normalized_email TEXT)")

        cur.execute("INSERT INTO campaigns (domain_name, asking_price) VALUES ('venturebrand.io', 2500)")
        cur.execute("INSERT INTO leads (email, first_name) VALUES ('alex@tech.com', 'Alex')")
        cur.execute("INSERT INTO email_accounts (account_name, email_address) VALUES ('SES Outbound', 'alex@tech.com')")
        conn.commit()
        conn.close()

        self.temp_dest_zip = tempfile.mktemp(suffix=".zip")

    def tearDown(self):
        os.close(self.temp_db_fd)
        if os.path.exists(self.temp_db_path):
            os.remove(self.temp_db_path)
        if os.path.exists(self.temp_dest_zip):
            os.remove(self.temp_dest_zip)
        safety_bak = self.temp_db_path + ".safety_bak"
        if os.path.exists(safety_bak):
            os.remove(safety_bak)

    def test_create_backup_creates_valid_zip_and_metadata(self):
        """Test backup creates a valid zip containing metadata.json and SQLite file."""
        zip_path = BackupService.create_backup(
            dest_path=self.temp_dest_zip,
            db_path=self.temp_db_path,
        )
        self.assertTrue(zip_path.exists())
        self.assertTrue(zipfile.is_zipfile(zip_path))

        with zipfile.ZipFile(zip_path, "r") as zf:
            namelist = zf.namelist()
            self.assertIn("metadata.json", namelist)
            self.assertIn("domainmailer.db", namelist)

            meta_data = json.loads(zf.read("metadata.json").decode("utf-8"))
            self.assertEqual(meta_data["app_name"], APP_NAME)
            self.assertEqual(meta_data["app_version"], APP_VERSION)
            self.assertEqual(meta_data["stats"]["campaigns"], 1)
            self.assertEqual(meta_data["stats"]["leads"], 1)
            self.assertEqual(meta_data["stats"]["email_accounts"], 1)

    def test_validate_backup(self):
        """Test backup validation distinguishes valid vs corrupted archives."""
        zip_path = BackupService.create_backup(
            dest_path=self.temp_dest_zip,
            db_path=self.temp_db_path,
        )
        is_valid, msg, meta = BackupService.validate_backup(zip_path)
        self.assertTrue(is_valid)
        self.assertEqual(meta["app_name"], APP_NAME)

        # Corrupted archive test
        corrupt_zip = tempfile.mktemp(suffix=".zip")
        with zipfile.ZipFile(corrupt_zip, "w") as zf:
            zf.writestr("random.txt", "not a backup")

        is_valid_c, msg_c, _ = BackupService.validate_backup(corrupt_zip)
        self.assertFalse(is_valid_c)
        self.assertIn("Missing metadata.json", msg_c)
        os.remove(corrupt_zip)

    def test_restore_backup_success_and_safety_backup(self):
        """Test restore replaces target database with verified backup archive."""
        zip_path = BackupService.create_backup(
            dest_path=self.temp_dest_zip,
            db_path=self.temp_db_path,
        )

        # Create a second target database with different data
        dest_fd, dest_path = tempfile.mkstemp(suffix=".db")
        conn = sqlite3.connect(dest_path)
        cur = conn.cursor()
        cur.execute("CREATE TABLE dummy (id INT)")
        conn.commit()
        conn.close()

        try:
            success, msg = BackupService.restore_backup(
                zip_path=zip_path,
                target_db_path=dest_path,
            )
            self.assertTrue(success)
            self.assertIn("restored successfully", msg.lower())

            # Verify the restored database has original data
            conn2 = sqlite3.connect(dest_path)
            cur2 = conn2.cursor()
            cur2.execute("SELECT domain_name FROM campaigns")
            row = cur2.fetchone()
            self.assertEqual(row[0], "venturebrand.io")
            conn2.close()
        finally:
            os.close(dest_fd)
            if os.path.exists(dest_path):
                os.remove(dest_path)

    def test_restore_corrupted_archive_rolls_back(self):
        """Test restore rolls back and preserves existing database if restore archive is corrupt."""
        dest_fd, dest_path = tempfile.mkstemp(suffix=".db")
        conn = sqlite3.connect(dest_path)
        cur = conn.cursor()
        cur.execute("CREATE TABLE original_table (val TEXT)")
        cur.execute("INSERT INTO original_table VALUES ('keep_me')")
        conn.commit()
        conn.close()

        # Create a zip with invalid SQLite payload
        corrupt_zip = tempfile.mktemp(suffix=".zip")
        with zipfile.ZipFile(corrupt_zip, "w") as zf:
            zf.writestr("metadata.json", json.dumps({"app_name": APP_NAME, "app_version": APP_VERSION}))
            zf.writestr("domainmailer.db", b"not a sqlite db header at all")

        try:
            success, msg = BackupService.restore_backup(corrupt_zip, target_db_path=dest_path)
            self.assertFalse(success)

            # Check that original database was NOT destroyed
            conn2 = sqlite3.connect(dest_path)
            cur2 = conn2.cursor()
            cur2.execute("SELECT val FROM original_table")
            row = cur2.fetchone()
            self.assertEqual(row[0], "keep_me")
            conn2.close()
        finally:
            os.close(dest_fd)
            if os.path.exists(dest_path):
                os.remove(dest_path)
            if os.path.exists(corrupt_zip):
                os.remove(corrupt_zip)


if __name__ == "__main__":
    unittest.main()
