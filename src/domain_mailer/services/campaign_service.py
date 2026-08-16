"""Campaign service for managing campaigns, associations, and workflow state."""

from __future__ import annotations
from typing import Optional
from sqlalchemy import select, func, delete
from domain_mailer.database.models import Campaign, CampaignLead, Lead, CampaignStatus, LeadStatus
from domain_mailer.database.session import get_db
from domain_mailer.services.parser import (
    normalize_domain,
    validate_price,
    normalize_email,
    is_valid_email,
    parse_pasted_leads,
    parse_csv_content,
)

class CampaignService:
    @staticmethod
    def create_campaign(
        domain_name: str,
        asking_price: int | float | str = 499,
        status: CampaignStatus = CampaignStatus.DRAFT,
        current_step: int = 1,
        db_path: str | None = None,
    ) -> Campaign:
        """Create a new campaign with normalized domain and validated price."""
        norm_domain = normalize_domain(domain_name)
        if not norm_domain:
            raise ValueError("Domain name is required.")

        is_valid, price_val, err = validate_price(asking_price)
        if not is_valid or price_val is None:
            raise ValueError(err or "Invalid asking price.")

        with get_db(db_path) as db:
            campaign = Campaign(
                domain_name=norm_domain,
                asking_price=price_val,
                status=status,
                current_step=current_step,
            )
            db.add(campaign)
            db.flush()
            db.refresh(campaign)
            return campaign

    @staticmethod
    def get_campaign(campaign_id: int, db_path: str | None = None) -> Optional[Campaign]:
        """Fetch campaign by ID."""
        with get_db(db_path) as db:
            return db.get(Campaign, campaign_id)

    @staticmethod
    def list_campaigns(db_path: str | None = None) -> list[Campaign]:
        """List all campaigns ordered by most recently updated."""
        with get_db(db_path) as db:
            stmt = select(Campaign).order_by(Campaign.updated_at.desc())
            return list(db.scalars(stmt).all())

    @staticmethod
    def update_campaign(
        campaign_id: int,
        domain_name: Optional[str] = None,
        asking_price: Optional[int | float | str] = None,
        status: Optional[CampaignStatus] = None,
        current_step: Optional[int] = None,
        db_path: str | None = None,
    ) -> Optional[Campaign]:
        """Update campaign properties without altering unchanged fields."""
        with get_db(db_path) as db:
            campaign = db.get(Campaign, campaign_id)
            if not campaign:
                return None

            if domain_name is not None:
                norm_domain = normalize_domain(domain_name)
                if not norm_domain:
                    raise ValueError("Domain name cannot be empty.")
                campaign.domain_name = norm_domain

            if asking_price is not None:
                is_valid, price_val, err = validate_price(asking_price)
                if not is_valid or price_val is None:
                    raise ValueError(err or "Invalid asking price.")
                campaign.asking_price = price_val

            if status is not None:
                campaign.status = status

            if current_step is not None:
                campaign.current_step = current_step

            db.flush()
            db.refresh(campaign)
            return campaign

    @staticmethod
    def duplicate_campaign(campaign_id: int, db_path: str | None = None) -> Optional[Campaign]:
        """
        Duplicate a campaign: copies domain, price, and lead associations.
        Status is reset to Draft. Leads themselves are not duplicated.
        """
        with get_db(db_path) as db:
            original = db.get(Campaign, campaign_id)
            if not original:
                return None

            new_campaign = Campaign(
                domain_name=original.domain_name,
                asking_price=original.asking_price,
                status=CampaignStatus.DRAFT,
                current_step=1,
            )
            db.add(new_campaign)
            db.flush()

            # Copy lead associations
            existing_assocs = db.scalars(
                select(CampaignLead).where(CampaignLead.campaign_id == campaign_id)
            ).all()

            for assoc in existing_assocs:
                new_assoc = CampaignLead(
                    campaign_id=new_campaign.id,
                    lead_id=assoc.lead_id,
                )
                db.add(new_assoc)

            db.flush()
            db.refresh(new_campaign)
            return new_campaign

    @staticmethod
    def delete_campaign(campaign_id: int, db_path: str | None = None) -> bool:
        """
        Delete a campaign and its CampaignLead associations.
        Does NOT delete global Lead records.
        """
        with get_db(db_path) as db:
            campaign = db.get(Campaign, campaign_id)
            if not campaign:
                return False
            db.delete(campaign)
            return True

    @staticmethod
    def get_campaign_leads(campaign_id: int, db_path: str | None = None) -> list[Lead]:
        """Retrieve all leads associated with the given campaign."""
        with get_db(db_path) as db:
            stmt = (
                select(Lead)
                .join(CampaignLead, CampaignLead.lead_id == Lead.id)
                .where(CampaignLead.campaign_id == campaign_id)
                .order_by(CampaignLead.created_at.asc())
            )
            return list(db.scalars(stmt).all())

    @staticmethod
    def get_campaign_lead_count(campaign_id: int, db_path: str | None = None) -> int:
        """Get the total count of leads attached to a campaign."""
        with get_db(db_path) as db:
            stmt = (
                select(func.count(CampaignLead.id))
                .where(CampaignLead.campaign_id == campaign_id)
            )
            return db.scalar(stmt) or 0

    @staticmethod
    def add_lead_to_campaign(
        campaign_id: int,
        lead_id: int,
        db_path: str | None = None,
    ) -> bool:
        """
        Associate an existing lead with a campaign.
        Returns True if newly added, False if duplicate association.
        """
        with get_db(db_path) as db:
            existing = db.scalar(
                select(CampaignLead).where(
                    CampaignLead.campaign_id == campaign_id,
                    CampaignLead.lead_id == lead_id,
                )
            )
            if existing:
                return False

            assoc = CampaignLead(campaign_id=campaign_id, lead_id=lead_id)
            db.add(assoc)
            return True

    @staticmethod
    def add_one_lead_to_campaign(
        campaign_id: int,
        email: str,
        first_name: str = "",
        last_name: str = "",
        company: str = "",
        db_path: str | None = None,
    ) -> tuple[Lead, bool]:
        """
        Add or find a global lead and associate with the campaign.
        Returns (lead, is_newly_associated).
        """
        norm_email = normalize_email(email)
        if not is_valid_email(norm_email):
            raise ValueError("Invalid email format.")

        with get_db(db_path) as db:
            # Check global lead
            lead = db.scalar(select(Lead).where(func.lower(Lead.email) == norm_email))
            if not lead:
                lead = Lead(
                    email=norm_email,
                    first_name=first_name.strip() if first_name else None,
                    last_name=last_name.strip() if last_name else None,
                    company=company.strip() if company else None,
                    status=LeadStatus.NEW,
                )
                db.add(lead)
                db.flush()
                db.refresh(lead)

            # Check association
            assoc = db.scalar(
                select(CampaignLead).where(
                    CampaignLead.campaign_id == campaign_id,
                    CampaignLead.lead_id == lead.id,
                )
            )
            is_new = False
            if not assoc:
                assoc = CampaignLead(campaign_id=campaign_id, lead_id=lead.id)
                db.add(assoc)
                is_new = True

            return lead, is_new

    @staticmethod
    def paste_leads_to_campaign(
        campaign_id: int,
        text: str,
        db_path: str | None = None,
    ) -> dict:
        """
        Parse pasted leads, upsert/find in global leads, and associate to campaign.
        Returns {'added': count, 'skipped_duplicates': count, 'error_count': count, 'errors': list}
        """
        parsed = parse_pasted_leads(text)
        added = 0
        skipped = 0

        with get_db(db_path) as db:
            for p in parsed.leads:
                norm_email = normalize_email(p.email)
                if not is_valid_email(norm_email):
                    continue

                lead = db.scalar(select(Lead).where(func.lower(Lead.email) == norm_email))
                if not lead:
                    lead = Lead(
                        email=norm_email,
                        first_name=p.first_name.strip() if p.first_name else None,
                        last_name=p.last_name.strip() if p.last_name else None,
                        company=p.company.strip() if p.company else None,
                        status=LeadStatus.NEW,
                    )
                    db.add(lead)
                    db.flush()
                    db.refresh(lead)

                # Check if already associated with this campaign
                assoc = db.scalar(
                    select(CampaignLead).where(
                        CampaignLead.campaign_id == campaign_id,
                        CampaignLead.lead_id == lead.id,
                    )
                )
                if not assoc:
                    assoc = CampaignLead(campaign_id=campaign_id, lead_id=lead.id)
                    db.add(assoc)
                    added += 1
                else:
                    skipped += 1

        return {
            "added": added,
            "skipped_duplicates": skipped,
            "error_count": parsed.error_count,
            "errors": parsed.errors,
        }

    @staticmethod
    def import_csv_leads_to_campaign(
        campaign_id: int,
        csv_text: str,
        column_mapping: dict[str, str] | None = None,
        db_path: str | None = None,
    ) -> dict:
        """
        Import leads from CSV and associate to campaign.
        """
        parsed = parse_csv_content(csv_text, column_mapping)
        added = 0
        skipped = 0

        with get_db(db_path) as db:
            for p in parsed.leads:
                norm_email = normalize_email(p.email)
                if not is_valid_email(norm_email):
                    continue

                lead = db.scalar(select(Lead).where(func.lower(Lead.email) == norm_email))
                if not lead:
                    lead = Lead(
                        email=norm_email,
                        first_name=p.first_name.strip() if p.first_name else None,
                        last_name=p.last_name.strip() if p.last_name else None,
                        company=p.company.strip() if p.company else None,
                        status=LeadStatus.NEW,
                    )
                    db.add(lead)
                    db.flush()
                    db.refresh(lead)

                assoc = db.scalar(
                    select(CampaignLead).where(
                        CampaignLead.campaign_id == campaign_id,
                        CampaignLead.lead_id == lead.id,
                    )
                )
                if not assoc:
                    assoc = CampaignLead(campaign_id=campaign_id, lead_id=lead.id)
                    db.add(assoc)
                    added += 1
                else:
                    skipped += 1

        return {
            "added": added,
            "skipped_duplicates": skipped,
            "error_count": parsed.error_count,
            "errors": parsed.errors,
        }

    @staticmethod
    def remove_lead_from_campaign(
        campaign_id: int,
        lead_id: int,
        db_path: str | None = None,
    ) -> bool:
        """
        Remove a lead association from THIS campaign only.
        Does NOT delete the lead from the global Leads table.
        """
        with get_db(db_path) as db:
            stmt = delete(CampaignLead).where(
                CampaignLead.campaign_id == campaign_id,
                CampaignLead.lead_id == lead_id,
            )
            res = db.execute(stmt)
            return res.rowcount > 0
