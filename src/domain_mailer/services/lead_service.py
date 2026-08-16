"""Lead service for managing leads with validation, search, and duplicate prevention."""

from __future__ import annotations
from typing import Optional
from sqlalchemy import select, or_, func
from domain_mailer.database.models import Lead, LeadStatus
from domain_mailer.database.session import get_db
from domain_mailer.services.parser import normalize_email, is_valid_email, ParsedLead

class DuplicateLeadError(Exception):
    pass

class InvalidEmailError(Exception):
    pass

class LeadService:
    @staticmethod
    def create_lead(
        email: str,
        first_name: str = "",
        last_name: str = "",
        company: str = "",
        status: LeadStatus = LeadStatus.NEW,
        notes: str = "",
        db_path: str | None = None,
    ) -> Lead:
        """Create a single lead with normalization and duplicate check."""
        normalized = normalize_email(email)
        if not is_valid_email(normalized):
            raise InvalidEmailError("Please enter a valid email.")

        with get_db(db_path) as db:
            existing = db.scalar(select(Lead).where(func.lower(Lead.email) == normalized))
            if existing:
                raise DuplicateLeadError("This email already exists.")

            lead = Lead(
                email=normalized,
                first_name=first_name.strip() if first_name else None,
                last_name=last_name.strip() if last_name else None,
                company=company.strip() if company else None,
                status=status,
                notes=notes.strip() if notes else None,
            )
            db.add(lead)
            db.flush()
            db.refresh(lead)
            # Detach/copy data for return
            lead_dict = lead.to_dict()
            return lead

    @staticmethod
    def get_lead_by_id(lead_id: int, db_path: str | None = None) -> Optional[Lead]:
        with get_db(db_path) as db:
            return db.get(Lead, lead_id)

    @staticmethod
    def get_all_leads(
        search: str = "",
        status_filter: Optional[LeadStatus] = None,
        db_path: str | None = None,
    ) -> list[Lead]:
        """Fetch leads matching search query and status filter."""
        with get_db(db_path) as db:
            query = select(Lead)
            if status_filter:
                query = query.where(Lead.status == status_filter)

            if search:
                term = f"%{search.strip().lower()}%"
                query = query.where(
                    or_(
                        func.lower(Lead.email).like(term),
                        func.lower(Lead.first_name).like(term),
                        func.lower(Lead.last_name).like(term),
                        func.lower(Lead.company).like(term),
                    )
                )

            query = query.order_by(Lead.created_at.desc())
            return list(db.scalars(query).all())

    @staticmethod
    def update_lead(
        lead_id: int,
        email: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        company: Optional[str] = None,
        status: Optional[LeadStatus] = None,
        notes: Optional[str] = None,
        db_path: str | None = None,
    ) -> Optional[Lead]:
        with get_db(db_path) as db:
            lead = db.get(Lead, lead_id)
            if not lead:
                return None

            if email is not None:
                norm = normalize_email(email)
                if not is_valid_email(norm):
                    raise InvalidEmailError("Please enter a valid email.")
                existing = db.scalar(
                    select(Lead).where(func.lower(Lead.email) == norm, Lead.id != lead_id)
                )
                if existing:
                    raise DuplicateLeadError("This email already exists.")
                lead.email = norm

            if first_name is not None:
                lead.first_name = first_name.strip() if first_name else None
            if last_name is not None:
                lead.last_name = last_name.strip() if last_name else None
            if company is not None:
                lead.company = company.strip() if company else None
            if status is not None:
                lead.status = status
            if notes is not None:
                lead.notes = notes.strip() if notes else None

            db.flush()
            db.refresh(lead)
            return lead

    @staticmethod
    def delete_lead(lead_id: int, db_path: str | None = None) -> bool:
        with get_db(db_path) as db:
            lead = db.get(Lead, lead_id)
            if not lead:
                return False
            db.delete(lead)
            return True

    @staticmethod
    def batch_insert_leads(
        parsed_leads: list[ParsedLead],
        skip_duplicates: bool = True,
        db_path: str | None = None,
    ) -> dict:
        """
        Batch insert leads, tracking added vs duplicate/failed leads.
        Returns {'added': count, 'skipped_duplicates': count, 'errors': []}
        """
        added = 0
        skipped = 0
        errors = []

        with get_db(db_path) as db:
            for p in parsed_leads:
                norm = normalize_email(p.email)
                if not is_valid_email(norm):
                    errors.append(f"Invalid email: {p.email}")
                    continue

                existing = db.scalar(select(Lead).where(func.lower(Lead.email) == norm))
                if existing:
                    if skip_duplicates:
                        skipped += 1
                        continue
                    else:
                        errors.append(f"Duplicate email: {norm}")
                        continue

                lead = Lead(
                    email=norm,
                    first_name=p.first_name.strip() if p.first_name else None,
                    last_name=p.last_name.strip() if p.last_name else None,
                    company=p.company.strip() if p.company else None,
                    status=LeadStatus.NEW,
                )
                db.add(lead)
                added += 1

        return {
            "added": added,
            "skipped_duplicates": skipped,
            "error_count": len(errors),
            "errors": errors,
        }
