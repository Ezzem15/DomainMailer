"""Database engine, performance optimizations, migration checks, and session management."""

from __future__ import annotations
import sqlite3
import logging
from contextlib import contextmanager
from typing import Generator
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, Session
from domain_mailer.config import DB_PATH
from domain_mailer.database.models import Base

logger = logging.getLogger("domain_mailer.database")

_engine = None
_SessionFactory = None
_current_db_path = None


def _set_sqlite_pragmas(dbapi_connection, connection_record):
    """Apply desktop-safe performance pragmas (WAL mode, busy timeout, normal sync)."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.execute("PRAGMA busy_timeout = 5000")
        cursor.execute("PRAGMA synchronous = NORMAL")
        cursor.execute("PRAGMA foreign_keys = ON")
    except Exception as e:
        logger.debug("Error setting SQLite pragmas: %s", e)
    finally:
        cursor.close()


def get_engine(db_path: str | None = None):
    global _engine, _current_db_path
    target_path = str(db_path) if db_path else str(DB_PATH)
    if _engine is None or _current_db_path != target_path:
        target = f"sqlite:///{target_path}"
        _engine = create_engine(
            target,
            echo=False,
            connect_args={"check_same_thread": False},
        )
        event.listen(_engine, "connect", _set_sqlite_pragmas)
        _current_db_path = target_path
    return _engine


def _run_sqlite_migrations(db_path: str | None = None) -> None:
    """Run minimal forward schema migrations and add required performance indexes on SQLite."""
    target_path = str(db_path) if db_path else str(DB_PATH)
    try:
        conn = sqlite3.connect(target_path)
        cur = conn.cursor()

        # Check existing tables
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in cur.fetchall()}

        # 1. Check campaign_email_steps for ab_testing / spin_text columns
        if "campaign_email_steps" in tables:
            cur.execute("PRAGMA table_info(campaign_email_steps)")
            cols = {row[1] for row in cur.fetchall()}
            if "ab_testing_enabled" not in cols:
                cur.execute("ALTER TABLE campaign_email_steps ADD COLUMN ab_testing_enabled BOOLEAN DEFAULT 0 NOT NULL")
            if "ab_test_mode" not in cols:
                cur.execute("ALTER TABLE campaign_email_steps ADD COLUMN ab_test_mode VARCHAR(50) DEFAULT 'Subject Only' NOT NULL")
            if "spin_text_enabled" not in cols:
                cur.execute("ALTER TABLE campaign_email_steps ADD COLUMN spin_text_enabled BOOLEAN DEFAULT 0 NOT NULL")

        # 2. Check campaign_leads for stopped_at / stopped_reason
        if "campaign_leads" in tables:
            cur.execute("PRAGMA table_info(campaign_leads)")
            cols = {row[1] for row in cur.fetchall()}
            if "stopped_at" not in cols:
                cur.execute("ALTER TABLE campaign_leads ADD COLUMN stopped_at DATETIME")
            if "stopped_reason" not in cols:
                cur.execute("ALTER TABLE campaign_leads ADD COLUMN stopped_reason VARCHAR(120)")

        # 3. Check email_accounts for rotation_weight
        if "email_accounts" in tables:
            cur.execute("PRAGMA table_info(email_accounts)")
            cols = {row[1] for row in cur.fetchall()}
            if "rotation_weight" not in cols:
                cur.execute("ALTER TABLE email_accounts ADD COLUMN rotation_weight INTEGER DEFAULT 10 NOT NULL")

        # 4. Performance Indexes (Safe forward-compatible index creation)
        if "campaigns" in tables:
            cur.execute("CREATE INDEX IF NOT EXISTS idx_campaigns_status ON campaigns(status)")
        
        if "campaign_leads" in tables:
            cur.execute("CREATE INDEX IF NOT EXISTS idx_campaign_leads_status ON campaign_leads(status)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_campaign_leads_camp_status ON campaign_leads(campaign_id, status)")

        if "email_messages" in tables:
            cur.execute("CREATE INDEX IF NOT EXISTS idx_email_messages_camp_seq_status ON email_messages(campaign_id, sequence_number, status)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_email_messages_camp_lead ON email_messages(campaign_id, campaign_lead_id)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_email_messages_status_sched ON email_messages(status, scheduled_at)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_email_messages_account ON email_messages(email_account_id)")

        if "email_account_usages" in tables:
            cur.execute("CREATE INDEX IF NOT EXISTS idx_email_account_usages_acc_sent ON email_account_usages(email_account_id, sent_at, status)")

        if "email_accounts" in tables:
            cur.execute("CREATE INDEX IF NOT EXISTS idx_email_accounts_enabled ON email_accounts(is_enabled)")

        conn.commit()
        conn.close()
    except Exception as e:
        logger.debug("Schema migration/index notice for %s: %s", target_path, e)


def init_db(db_path: str | None = None) -> None:
    """Initialize SQLite database, run backwards-compatible migrations, and create all tables."""
    engine = get_engine(db_path)
    # Run any table alterations for older schemas first
    _run_sqlite_migrations(db_path)
    # Create all new tables
    Base.metadata.create_all(bind=engine)
    global _SessionFactory
    _SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_session_factory(db_path: str | None = None):
    global _SessionFactory, _current_db_path
    target_path = str(db_path) if db_path else str(DB_PATH)
    if _SessionFactory is None or _current_db_path != target_path:
        init_db(db_path)
    return _SessionFactory


@contextmanager
def get_db(db_path: str | None = None) -> Generator[Session, None, None]:
    """Provide a transactional scope around a series of operations."""
    factory = get_session_factory(db_path)
    session: Session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
