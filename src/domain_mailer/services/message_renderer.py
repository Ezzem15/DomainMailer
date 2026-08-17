"""Message Renderer Service for deterministic A/B, Spintax, and variable interpolation."""

from __future__ import annotations
import re
from typing import Optional, Tuple, Any
from domain_mailer.database.models import (
    Campaign,
    Lead,
    CampaignLead,
    CampaignEmailStep,
    CampaignVariant,
)
from domain_mailer.services.spin_service import SpinService
from domain_mailer.services.campaign_service import CampaignService

class MessageRenderer:
    @staticmethod
    def replace_variables(text: str, campaign: Campaign, lead: Lead) -> str:
        """
        Replace template variables:
        {{domain}}, {{price}}, {{first_name}}, {{last_name}}, {{company}}, {{job_title}}, {{website}}.
        Formats price as '$375'. Safely replaces missing optional fields with empty strings.
        """
        if not text:
            return ""

        price_str = f"${campaign.asking_price:,}" if campaign.asking_price else "$0"
        # Standard replacement dictionary
        vars_map = {
            "domain": campaign.domain_name or "",
            "price": price_str,
            "first_name": lead.first_name or "",
            "last_name": lead.last_name or "",
            "company": lead.company or "",
            "job_title": getattr(lead, "job_title", "") or "",
            "website": getattr(lead, "website", "") or "",
        }

        # Replace double braces case-insensitively for known variables
        def _replace_var(match: re.Match) -> str:
            raw_key = match.group(1).strip().lower()
            if raw_key in vars_map:
                return str(vars_map[raw_key])
            # If not a known variable or if it's already resolved spin, return unchanged or stripped
            return match.group(0)

        # Regex matching {{var_name}} where var_name doesn't contain '|'
        return re.sub(r"\{\{([a-zA-Z0-9_\s]+)\}\}", _replace_var, text)

    @classmethod
    def render_email(
        cls,
        campaign: Campaign,
        lead: Lead,
        campaign_lead: CampaignLead,
        step: CampaignEmailStep,
        db_path: str | None = None,
    ) -> Tuple[str, str, Optional[int], str, str]:
        """
        Execute the exact Phase 4 / Phase 6 rendering pipeline:
        1. Determine subject/body template based on A/B testing and mode.
        2. Resolve Spin Text deterministically with seed based on lead & step.
        3. Interpolate variables ({{domain}}, {{price}}, etc.).
        Returns (rendered_subject, rendered_body, variant_id, subject_template, body_template).
        """
        subject_template = step.subject or ""
        body_template = step.body or ""
        variant_id: Optional[int] = None

        # 1. A/B testing check
        if step.ab_testing_enabled:
            chosen_variant = CampaignService.assign_lead_to_variant(
                campaign_id=campaign.id,
                campaign_lead_id=campaign_lead.id,
                email_step_id=step.id,
                db_path=db_path,
            )
            if chosen_variant:
                variant_id = chosen_variant.id
                mode = step.ab_test_mode or "Subject + Body"
                if mode == "Subject Only":
                    subject_template = chosen_variant.subject or subject_template
                elif mode == "Body Only":
                    body_template = chosen_variant.body or body_template
                else:  # "Subject + Body"
                    subject_template = chosen_variant.subject or subject_template
                    body_template = chosen_variant.body or body_template

        # 2. Deterministic Spin Text resolution
        # Seed based on lead id and step id so it's 100% reproducible across retries/restarts
        spin_seed_subj = f"subj_{campaign.id}_{lead.id}_{step.id}"
        spin_seed_body = f"body_{campaign.id}_{lead.id}_{step.id}"

        spun_subject = SpinService.resolve_spin(subject_template, seed=spin_seed_subj)
        spun_body = SpinService.resolve_spin(body_template, seed=spin_seed_body)

        # 3. Variable Replacement
        rendered_subject = cls.replace_variables(spun_subject, campaign, lead).strip()
        rendered_body = cls.replace_variables(spun_body, campaign, lead)

        return (
            rendered_subject,
            rendered_body,
            variant_id,
            subject_template,
            body_template,
        )
