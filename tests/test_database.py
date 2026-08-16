"""Tests for database initialization and session management."""

import unittest
import tempfile
from pathlib import Path

try:
    import sqlalchemy
    from domain_mailer.database.session import init_db, get_db
    from domain_mailer.database.models import Lead, AppSetting, EmailAccount
    HAS_SQLALCHEMY = True
except ImportError:
    HAS_SQLALCHEMY = False

@unittest.skipUnless(HAS_SQLALCHEMY, "SQLAlchemy required for ORM tests")
class TestDatabase(unittest.TestCase):
    def test_database_initialization(self):
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        try:
            init_db(db_path)
            with get_db(db_path) as db:
                leads = db.query(Lead).all()
                settings = db.query(AppSetting).all()
                accounts = db.query(EmailAccount).all()
                self.assertEqual(len(leads), 0)
                self.assertEqual(len(settings), 0)
                self.assertEqual(len(accounts), 0)
        finally:
            Path(db_path).unlink(missing_ok=True)

if __name__ == "__main__":
    unittest.main()
