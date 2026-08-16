"""Database engine and session management for DomainMailer."""

from __future__ import annotations
from contextlib import contextmanager
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from domain_mailer.config import DB_PATH
from domain_mailer.database.models import Base

_engine = None
_SessionFactory = None

def get_engine(db_path: str | None = None):
    global _engine
    if _engine is None or db_path is not None:
        target = f"sqlite:///{db_path}" if db_path else f"sqlite:///{DB_PATH}"
        _engine = create_engine(
            target,
            echo=False,
            connect_args={"check_same_thread": False},
        )
    return _engine

def init_db(db_path: str | None = None) -> None:
    """Initialize SQLite database and create all tables."""
    engine = get_engine(db_path)
    Base.metadata.create_all(bind=engine)
    global _SessionFactory
    _SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_session_factory():
    global _SessionFactory
    if _SessionFactory is None:
        init_db()
    return _SessionFactory

@contextmanager
def get_db(db_path: str | None = None) -> Generator[Session, None, None]:
    """Provide a transactional scope around a series of operations."""
    factory = get_session_factory()
    session: Session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
