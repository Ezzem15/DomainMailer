"""Suppression Service for managing global email suppression (unsubscribed, hard bounced, manual)."""

from __future__ import annotations
import logging
from typing import Optional, List
from sqlalchemy import select, delete
from domain_mailer.database.models import SuppressionEntry
from domain_mailer.database.session import get_db

logger = logging.getLogger("domain_mailer.suppression")

class SuppressionService:
    @staticmethod
    def normalize_email(email: str) -> str:
        return (email or "").strip().lower()

    @classmethod
    def is_suppressed(cls, email: str, db_path: str | None = None) -> bool:
        """Check if an email address is in the global suppression list."""
        norm = cls.normalize_email(email)
        if not norm:
            return False

        with get_db(db_path) as db:
            entry = db.scalar(
                select(SuppressionEntry).where(SuppressionEntry.normalized_email == norm)
            )
            return entry is not None

    @classmethod
    def add_suppression(
        cls,
        email: str,
        reason: str = "Unsubscribed",
        db_path: str | None = None,
    ) -> Optional[SuppressionEntry]:
        """Add an email address to the global suppression list."""
        norm = cls.normalize_email(email)
        if not norm:
            return None

        reason = (reason or "Unsubscribed").strip()
        with get_db(db_path) as db:
            existing = db.scalar(
                select(SuppressionEntry).where(SuppressionEntry.normalized_email == norm)
            )
            if existing:
                existing.reason = reason
                db.flush()
                db.refresh(existing)
                return existing

            entry = SuppressionEntry(
                normalized_email=norm,
                reason=reason,
            )
            db.add(entry)
            db.flush()
            db.refresh(entry)
            logger.info("Suppressed recipient: %s (reason=%s)", norm, reason)
            return entry

    @classmethod
    def remove_suppression(cls, email: str, db_path: str | None = None) -> bool:
        """Remove an email address from the suppression list."""
        norm = cls.normalize_email(email)
        if not norm:
            return False

        with get_db(db_path) as db:
            result = db.execute(
                delete(SuppressionEntry).where(SuppressionEntry.normalized_email == norm)
            )
            return bool(result.rowcount > 0)

    @classmethod
    def list_suppressions(cls, db_path: str | None = None) -> List[SuppressionEntry]:
        """List all global suppression entries ordered by creation date."""
        with get_db(db_path) as db:
            return list(
                db.scalars(
                    select(SuppressionEntry).order_by(SuppressionEntry.created_at.desc())
                ).all()
            )
