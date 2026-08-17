"""Campaign service for managing campaigns, associations, and workflow state."""

from __future__ import annotations
from typing import Optional
from sqlalchemy import select, func, delete
from domain_mailer.database.models import (
    Campaign,
    CampaignLead,
    CampaignEmailStep,
    CampaignVariant,
    CampaignVariantAssignment,
    CampaignSendingSettings,
    CampaignSendingAccount,
    EmailAccount,
    Lead,
    CampaignStatus,
    LeadStatus,
)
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

            # Copy email steps and their variants (without recipient assignments)
            existing_steps = db.scalars(
                select(CampaignEmailStep)
                .where(CampaignEmailStep.campaign_id == campaign_id)
                .order_by(CampaignEmailStep.step_number.asc())
            ).all()

            for step in existing_steps:
                new_step = CampaignEmailStep(
                    campaign_id=new_campaign.id,
                    step_number=step.step_number,
                    step_type=step.step_type,
                    subject=step.subject,
                    body=step.body,
                    timing_mode=step.timing_mode,
                    delay_value=step.delay_value,
                    delay_unit=step.delay_unit,
                    scheduled_datetime=step.scheduled_datetime,
                    ab_testing_enabled=step.ab_testing_enabled,
                    ab_test_mode=step.ab_test_mode,
                    spin_text_enabled=step.spin_text_enabled,
                )
                db.add(new_step)
                db.flush()

                # Copy variants for this step
                existing_variants = db.scalars(
                    select(CampaignVariant)
                    .where(CampaignVariant.campaign_email_step_id == step.id)
                    .order_by(CampaignVariant.variant_key.asc())
                ).all()

                for var in existing_variants:
                    new_var = CampaignVariant(
                        campaign_email_step_id=new_step.id,
                        variant_key=var.variant_key,
                        subject=var.subject,
                        body=var.body,
                        allocation_percent=var.allocation_percent,
                    )
                    db.add(new_var)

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

    @staticmethod
    def get_campaign_steps(campaign_id: int, db_path: str | None = None) -> list[CampaignEmailStep]:
        """Get all email sequence steps for a campaign, ordered by step_number."""
        with get_db(db_path) as db:
            stmt = (
                select(CampaignEmailStep)
                .where(CampaignEmailStep.campaign_id == campaign_id)
                .order_by(CampaignEmailStep.step_number.asc())
            )
            return list(db.scalars(stmt).all())

    @staticmethod
    def get_campaign_step(campaign_id: int, step_number: int, db_path: str | None = None) -> Optional[CampaignEmailStep]:
        """Get a single email step by campaign ID and step number."""
        with get_db(db_path) as db:
            stmt = select(CampaignEmailStep).where(
                CampaignEmailStep.campaign_id == campaign_id,
                CampaignEmailStep.step_number == step_number,
            )
            return db.scalar(stmt)

    @staticmethod
    def ensure_default_steps(campaign_id: int, db_path: str | None = None) -> list[CampaignEmailStep]:
        """
        Ensure the campaign has the default 5 steps defined.
        Defaults:
        - Step 1: Initial Email
        - Step 2: Follow-up 1 (After 3 Days)
        - Step 3: Follow-up 2 (After 4 Days)
        - Step 4: Follow-up 3 (After 5 Days)
        - Step 5: Follow-up 4 / Final (After 7 Days)
        """
        default_configs = [
            {"step_number": 1, "step_type": "Initial", "delay_value": 0, "delay_unit": "Days"},
            {"step_number": 2, "step_type": "FollowUp", "delay_value": 3, "delay_unit": "Days"},
            {"step_number": 3, "step_type": "FollowUp", "delay_value": 4, "delay_unit": "Days"},
            {"step_number": 4, "step_type": "FollowUp", "delay_value": 5, "delay_unit": "Days"},
            {"step_number": 5, "step_type": "FollowUp", "delay_value": 7, "delay_unit": "Days"},
        ]

        with get_db(db_path) as db:
            existing = db.scalars(
                select(CampaignEmailStep)
                .where(CampaignEmailStep.campaign_id == campaign_id)
                .order_by(CampaignEmailStep.step_number.asc())
            ).all()

            if len(existing) == 5:
                return list(existing)

            existing_nums = {s.step_number for s in existing}
            for cfg in default_configs:
                if cfg["step_number"] not in existing_nums:
                    step = CampaignEmailStep(
                        campaign_id=campaign_id,
                        step_number=cfg["step_number"],
                        step_type=cfg["step_type"],
                        subject="",
                        body="",
                        timing_mode="After",
                        delay_value=cfg["delay_value"],
                        delay_unit=cfg["delay_unit"],
                    )
                    db.add(step)

            db.flush()
            stmt = (
                select(CampaignEmailStep)
                .where(CampaignEmailStep.campaign_id == campaign_id)
                .order_by(CampaignEmailStep.step_number.asc())
            )
            return list(db.scalars(stmt).all())

    @staticmethod
    def save_campaign_step(
        campaign_id: int,
        step_number: int,
        subject: str,
        body: str,
        timing_mode: str = "After",
        delay_value: int = 3,
        delay_unit: str = "Days",
        scheduled_datetime: Any = None,
        db_path: str | None = None,
    ) -> CampaignEmailStep:
        """Upsert a single campaign email step."""
        with get_db(db_path) as db:
            step = db.scalar(
                select(CampaignEmailStep).where(
                    CampaignEmailStep.campaign_id == campaign_id,
                    CampaignEmailStep.step_number == step_number,
                )
            )
            if not step:
                step = CampaignEmailStep(
                    campaign_id=campaign_id,
                    step_number=step_number,
                    step_type="Initial" if step_number == 1 else "FollowUp",
                )
                db.add(step)

            step.subject = subject
            step.body = body
            step.timing_mode = timing_mode
            step.delay_value = delay_value
            step.delay_unit = delay_unit
            step.scheduled_datetime = scheduled_datetime

            db.flush()
            db.refresh(step)
            return step

    @staticmethod
    def save_all_campaign_steps(
        campaign_id: int,
        steps_data: list[dict[str, Any]],
        db_path: str | None = None,
    ) -> list[CampaignEmailStep]:
        """Batch save / update all email steps for a campaign."""
        results = []
        with get_db(db_path) as db:
            for s_data in steps_data:
                s_num = s_data.get("step_number", 1)
                step = db.scalar(
                    select(CampaignEmailStep).where(
                        CampaignEmailStep.campaign_id == campaign_id,
                        CampaignEmailStep.step_number == s_num,
                    )
                )
                if not step:
                    step = CampaignEmailStep(
                        campaign_id=campaign_id,
                        step_number=s_num,
                        step_type="Initial" if s_num == 1 else "FollowUp",
                    )
                    db.add(step)

                if "subject" in s_data:
                    step.subject = s_data["subject"]
                if "body" in s_data:
                    step.body = s_data["body"]
                if "timing_mode" in s_data:
                    step.timing_mode = s_data["timing_mode"]
                if "delay_value" in s_data:
                    step.delay_value = int(s_data["delay_value"])
                if "delay_unit" in s_data:
                    step.delay_unit = str(s_data["delay_unit"])
                if "scheduled_datetime" in s_data:
                    step.scheduled_datetime = s_data["scheduled_datetime"]
                if "ab_testing_enabled" in s_data:
                    step.ab_testing_enabled = bool(s_data["ab_testing_enabled"])
                if "ab_test_mode" in s_data:
                    step.ab_test_mode = str(s_data["ab_test_mode"])
                if "spin_text_enabled" in s_data:
                    step.spin_text_enabled = bool(s_data["spin_text_enabled"])

            db.flush()
            stmt = (
                select(CampaignEmailStep)
                .where(CampaignEmailStep.campaign_id == campaign_id)
                .order_by(CampaignEmailStep.step_number.asc())
            )
            return list(db.scalars(stmt).all())

    @staticmethod
    def validate_variant_allocation(variants_data: list[dict[str, Any]]) -> tuple[bool, str]:
        """Validate that variant percentage allocations sum exactly to 100%."""
        if not variants_data:
            return True, ""
        total = sum(int(v.get("allocation_percent", 0)) for v in variants_data)
        if total != 100:
            return False, "Variant allocation must total 100%."
        return True, ""

    @staticmethod
    def get_step_variants(step_id: int, db_path: str | None = None) -> list[CampaignVariant]:
        """Retrieve all variants for a given email step ordered by variant key (A, B, C, D)."""
        with get_db(db_path) as db:
            stmt = (
                select(CampaignVariant)
                .where(CampaignVariant.campaign_email_step_id == step_id)
                .order_by(CampaignVariant.variant_key.asc())
            )
            return list(db.scalars(stmt).all())

    @staticmethod
    def ensure_default_variants(step_id: int, db_path: str | None = None) -> list[CampaignVariant]:
        """
        Ensure at least Variant A and Variant B exist for an email step.
        Variant A defaults to the step's subject and body with 50% allocation.
        Variant B defaults to 50% allocation.
        """
        with get_db(db_path) as db:
            step = db.get(CampaignEmailStep, step_id)
            if not step:
                return []

            existing = list(
                db.scalars(
                    select(CampaignVariant)
                    .where(CampaignVariant.campaign_email_step_id == step_id)
                    .order_by(CampaignVariant.variant_key.asc())
                ).all()
            )

            if len(existing) >= 2:
                return existing

            existing_keys = {v.variant_key: v for v in existing}

            if "A" not in existing_keys:
                var_a = CampaignVariant(
                    campaign_email_step_id=step_id,
                    variant_key="A",
                    subject=step.subject,
                    body=step.body,
                    allocation_percent=50,
                )
                db.add(var_a)

            if "B" not in existing_keys:
                var_b = CampaignVariant(
                    campaign_email_step_id=step_id,
                    variant_key="B",
                    subject=step.subject,
                    body=step.body,
                    allocation_percent=50,
                )
                db.add(var_b)

            db.flush()
            stmt = (
                select(CampaignVariant)
                .where(CampaignVariant.campaign_email_step_id == step_id)
                .order_by(CampaignVariant.variant_key.asc())
            )
            return list(db.scalars(stmt).all())

    @staticmethod
    def save_step_variants(
        step_id: int,
        variants_data: list[dict[str, Any]],
        ab_testing_enabled: Optional[bool] = None,
        ab_test_mode: Optional[str] = None,
        spin_text_enabled: Optional[bool] = None,
        db_path: str | None = None,
    ) -> list[CampaignVariant]:
        """
        Persist A/B variants for a step, update A/B and Spin flags, and maintain variant allocations.
        Disabling A/B preserves previously saved variants in the database.
        """
        with get_db(db_path) as db:
            step = db.get(CampaignEmailStep, step_id)
            if not step:
                raise ValueError(f"Campaign email step {step_id} not found.")

            if ab_testing_enabled is not None:
                step.ab_testing_enabled = ab_testing_enabled
            if ab_test_mode is not None:
                step.ab_test_mode = ab_test_mode
            if spin_text_enabled is not None:
                step.spin_text_enabled = spin_text_enabled

            if variants_data:
                # Validate allocations if provided
                is_valid, err = CampaignService.validate_variant_allocation(variants_data)
                if not is_valid:
                    raise ValueError(err)

                keep_keys = {v["variant_key"] for v in variants_data if "variant_key" in v}
                
                # Delete removed variants (unless user is just disabling A/B)
                if ab_testing_enabled is not False and len(keep_keys) >= 2:
                    current_variants = list(
                        db.scalars(
                            select(CampaignVariant).where(CampaignVariant.campaign_email_step_id == step_id)
                        ).all()
                    )
                    for cv in current_variants:
                        if cv.variant_key not in keep_keys and cv.variant_key != "A":
                            db.delete(cv)

                for v_info in variants_data:
                    v_key = v_info.get("variant_key", "A")
                    var = db.scalar(
                        select(CampaignVariant).where(
                            CampaignVariant.campaign_email_step_id == step_id,
                            CampaignVariant.variant_key == v_key,
                        )
                    )
                    if not var:
                        var = CampaignVariant(
                            campaign_email_step_id=step_id,
                            variant_key=v_key,
                        )
                        db.add(var)

                    if "subject" in v_info:
                        var.subject = str(v_info["subject"])
                    if "body" in v_info:
                        var.body = str(v_info["body"])
                    if "allocation_percent" in v_info:
                        var.allocation_percent = int(v_info["allocation_percent"])

            db.flush()
            stmt = (
                select(CampaignVariant)
                .where(CampaignVariant.campaign_email_step_id == step_id)
                .order_by(CampaignVariant.variant_key.asc())
            )
            return list(db.scalars(stmt).all())

    @staticmethod
    def assign_lead_to_variant(
        campaign_id: int,
        campaign_lead_id: int,
        email_step_id: int,
        db_path: str | None = None,
    ) -> Optional[CampaignVariant]:
        """
        Retrieve or deterministically create a stable recipient-to-variant assignment.
        Ensures that once a lead is assigned a variant for a step, that assignment
        never changes across restarts, retries, or pauses.
        """
        with get_db(db_path) as db:
            # 1. Check if an assignment already exists
            existing_assignment = db.scalar(
                select(CampaignVariantAssignment).where(
                    CampaignVariantAssignment.campaign_lead_id == campaign_lead_id,
                    CampaignVariantAssignment.campaign_email_step_id == email_step_id,
                )
            )
            if existing_assignment:
                return db.get(CampaignVariant, existing_assignment.variant_id)

            # 2. Check if A/B testing is enabled and variants exist
            step = db.get(CampaignEmailStep, email_step_id)
            if not step or not step.ab_testing_enabled:
                return None

            variants = list(
                db.scalars(
                    select(CampaignVariant)
                    .where(CampaignVariant.campaign_email_step_id == email_step_id)
                    .order_by(CampaignVariant.variant_key.asc())
                ).all()
            )
            if not variants:
                return None

            # 3. Deterministically choose a variant based on allocation percentages
            # Use deterministic hash combination of campaign_lead_id and email_step_id
            hash_val = (campaign_lead_id * 2654435761 + email_step_id * 2246822519) % 100
            
            cumulative = 0
            chosen_variant = variants[0]
            for v in variants:
                cumulative += v.allocation_percent
                if hash_val < cumulative:
                    chosen_variant = v
                    break

            # 4. Persist the stable assignment
            assignment = CampaignVariantAssignment(
                campaign_id=campaign_id,
                campaign_lead_id=campaign_lead_id,
                campaign_email_step_id=email_step_id,
                variant_id=chosen_variant.id,
            )
            db.add(assignment)
            db.flush()
            return chosen_variant

    @staticmethod
    def get_lead_variant_assignment(
        campaign_lead_id: int,
        email_step_id: int,
        db_path: str | None = None,
    ) -> Optional[CampaignVariantAssignment]:
        """Retrieve existing stable variant assignment for a lead and step if any."""
        with get_db(db_path) as db:
            return db.scalar(
                select(CampaignVariantAssignment).where(
                    CampaignVariantAssignment.campaign_lead_id == campaign_lead_id,
                    CampaignVariantAssignment.campaign_email_step_id == email_step_id,
                )
            )

    @staticmethod
    def ensure_default_sending_settings(
        campaign_id: int, db_path: str | None = None
    ) -> CampaignSendingSettings:
        """Ensure a campaign has sending settings initialized with sensible defaults."""
        with get_db(db_path) as db:
            settings = db.scalar(
                select(CampaignSendingSettings).where(
                    CampaignSendingSettings.campaign_id == campaign_id
                )
            )
            if not settings:
                # Look for first enabled email account to set as default primary
                first_account = db.scalar(
                    select(EmailAccount).where(EmailAccount.is_enabled == True).order_by(EmailAccount.id.asc())
                )
                settings = CampaignSendingSettings(
                    campaign_id=campaign_id,
                    primary_email_account_id=first_account.id if first_account else None,
                    rotation_enabled=False,
                    rotation_strategy="RoundRobin",
                    daily_limit=50,
                    delay_value=30,
                    delay_unit="Seconds",
                    start_mode="Immediate",
                )
                db.add(settings)
                db.flush()
                db.refresh(settings)
            return settings

    @staticmethod
    def get_sending_settings(
        campaign_id: int, db_path: str | None = None
    ) -> Optional[CampaignSendingSettings]:
        """Retrieve sending settings for a campaign."""
        with get_db(db_path) as db:
            return db.scalar(
                select(CampaignSendingSettings).where(
                    CampaignSendingSettings.campaign_id == campaign_id
                )
            )

    @staticmethod
    def save_sending_settings(
        campaign_id: int,
        primary_email_account_id: Optional[int] = None,
        rotation_enabled: bool = False,
        rotation_strategy: str = "RoundRobin",
        daily_limit: int = 50,
        delay_value: int = 30,
        delay_unit: str = "Seconds",
        start_mode: str = "Immediate",
        scheduled_datetime: Any = None,
        rotation_accounts_data: Optional[list[dict[str, Any]]] = None,
        db_path: str | None = None,
    ) -> CampaignSendingSettings:
        """Upsert campaign sending settings and rotation account weights."""
        with get_db(db_path) as db:
            settings = db.scalar(
                select(CampaignSendingSettings).where(
                    CampaignSendingSettings.campaign_id == campaign_id
                )
            )
            if not settings:
                settings = CampaignSendingSettings(campaign_id=campaign_id)
                db.add(settings)
                db.flush()

            settings.primary_email_account_id = primary_email_account_id
            settings.rotation_enabled = bool(rotation_enabled)
            settings.rotation_strategy = str(rotation_strategy or "RoundRobin")
            settings.daily_limit = max(1, int(daily_limit or 50))
            settings.delay_value = max(0, int(delay_value or 30))
            settings.delay_unit = str(delay_unit or "Seconds")
            settings.start_mode = str(start_mode or "Immediate")
            settings.scheduled_datetime = scheduled_datetime

            if rotation_accounts_data is not None:
                # Clear existing rotation accounts
                current_ra = list(
                    db.scalars(
                        select(CampaignSendingAccount).where(
                            CampaignSendingAccount.campaign_sending_settings_id == settings.id
                        )
                    ).all()
                )
                for ra in current_ra:
                    db.delete(ra)
                db.flush()

                # Add new accounts
                pos = 0
                for item in rotation_accounts_data:
                    acc_id = item.get("email_account_id")
                    if acc_id:
                        w = max(1, int(item.get("weight", 10)))
                        ra = CampaignSendingAccount(
                            campaign_sending_settings_id=settings.id,
                            email_account_id=acc_id,
                            weight=w,
                            position=pos,
                        )
                        db.add(ra)
                        pos += 1

            db.flush()
            db.refresh(settings)
            return settings


