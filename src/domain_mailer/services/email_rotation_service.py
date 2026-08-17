"""Email Rotation Service for Round Robin and Weighted account rotation with eligibility filtering."""

from __future__ import annotations
import random
import logging
from datetime import datetime
from typing import Optional, Tuple, List, Any
from sqlalchemy import select
from domain_mailer.database.models import (
    EmailAccount,
    CampaignSendingSettings,
    CampaignSendingAccount,
)
from domain_mailer.database.session import get_db
from domain_mailer.services.email_account_service import EmailAccountService

logger = logging.getLogger("domain_mailer.rotation")

class EmailRotationService:
    @staticmethod
    def validate_rotation_setup(
        selected_accounts: list[dict[str, Any]],
    ) -> Tuple[bool, Optional[str]]:
        """
        Validate rotation accounts and weights.
        Requires at least 2 accounts, and all weights must be positive integers.
        """
        if len(selected_accounts) < 2:
            return False, "Select at least two email accounts for rotation."

        for acc in selected_accounts:
            weight = acc.get("weight", 10)
            if weight is None or int(weight) <= 0:
                return False, "All rotation account weights must be greater than 0."

        return True, None

    @classmethod
    def select_next_account_for_campaign(
        cls,
        campaign_id: int,
        at_time: Optional[datetime] = None,
        required_delay_seconds: Optional[int] = None,
        seed: Optional[int | str] = None,
        db_path: str | None = None,
    ) -> Tuple[Optional[EmailAccount], Optional[str]]:
        """
        Select the next eligible sending account for a campaign based on its sending settings.
        If Rotation is disabled, returns the primary account if eligible.
        If Rotation is enabled, executes Round Robin or Weighted selection among eligible accounts.
        Updates persistent rotation state.
        """
        with get_db(db_path) as db:
            settings = db.scalar(
                select(CampaignSendingSettings).where(
                    CampaignSendingSettings.campaign_id == campaign_id
                )
            )
            if not settings:
                return None, "Campaign sending settings not configured."

            # Case 1: Single account (Rotation Disabled)
            if not settings.rotation_enabled:
                if not settings.primary_email_account_id:
                    return None, "No primary email account selected for this campaign."

                account = db.get(EmailAccount, settings.primary_email_account_id)
                if not account:
                    return None, "Selected primary email account does not exist."

                is_ok, reason = EmailAccountService.is_account_eligible(
                    account,
                    at_time=at_time,
                    required_delay_seconds=required_delay_seconds or settings.delay_value,
                    db_path=db_path,
                )
                if not is_ok:
                    return None, reason
                return account, None

            # Case 2: Email Rotation Enabled
            rot_accounts = list(
                db.scalars(
                    select(CampaignSendingAccount)
                    .where(CampaignSendingAccount.campaign_sending_settings_id == settings.id)
                    .order_by(CampaignSendingAccount.position.asc())
                ).all()
            )

            if len(rot_accounts) < 2:
                return None, "Rotation requires at least two configured sending accounts."

            # Load accounts and filter eligible ones
            candidate_pairs: list[tuple[EmailAccount, int, CampaignSendingAccount]] = []
            for ra in rot_accounts:
                acc = db.get(EmailAccount, ra.email_account_id)
                if acc and acc.is_enabled:
                    candidate_pairs.append((acc, ra.weight, ra))

            if not candidate_pairs:
                return None, "No enabled accounts are configured in rotation."

            # Check eligibility for candidates
            eligible_pairs: list[tuple[EmailAccount, int, CampaignSendingAccount]] = []
            ineligibility_reasons: list[str] = []
            for acc, weight, ra in candidate_pairs:
                is_ok, reason = EmailAccountService.is_account_eligible(
                    acc,
                    at_time=at_time,
                    required_delay_seconds=required_delay_seconds or settings.delay_value,
                    db_path=db_path,
                )
                if is_ok:
                    eligible_pairs.append((acc, weight, ra))
                else:
                    ineligibility_reasons.append(f"{acc.email_address}: {reason}")

            if not eligible_pairs:
                msg = "No rotation account is currently eligible. " + "; ".join(ineligibility_reasons[:2])
                return None, msg

            chosen_account: Optional[EmailAccount] = None

            # Round Robin selection
            if settings.rotation_mode == "Round Robin":
                # Find the next eligible account starting from settings.last_rotation_index
                n = len(candidate_pairs)
                curr_idx = settings.last_rotation_index % n

                # Circular search starting from curr_idx
                eligible_acc_ids = {acc.id for acc, _, _ in eligible_pairs}
                selected_candidate_idx = None
                for i in range(n):
                    check_idx = (curr_idx + i) % n
                    cand_acc, _, _ = candidate_pairs[check_idx]
                    if cand_acc.id in eligible_acc_ids:
                        chosen_account = cand_acc
                        selected_candidate_idx = check_idx
                        break

                if chosen_account is not None and selected_candidate_idx is not None:
                    # Update persistent pointer to the next position after the chosen one
                    settings.last_rotation_index = (selected_candidate_idx + 1) % n
                    db.flush()

            # Weighted Rotation selection
            else:
                total_weight = sum(w for _, w, _ in eligible_pairs)
                if total_weight <= 0:
                    chosen_account = eligible_pairs[0][0]
                else:
                    if seed is not None:
                        # Deterministic selection based on seed
                        rng = random.Random(seed)
                        pick_val = rng.randint(1, total_weight)
                    else:
                        pick_val = random.randint(1, total_weight)

                    cumulative = 0
                    for acc, weight, _ in eligible_pairs:
                        cumulative += weight
                        if pick_val <= cumulative:
                            chosen_account = acc
                            break

                    if not chosen_account:
                        chosen_account = eligible_pairs[0][0]

            return chosen_account, None

    @classmethod
    def choose_round_robin_account(
        cls,
        accounts: list[EmailAccount],
        current_index: int,
        eligible_account_ids: set[int],
    ) -> Tuple[Optional[EmailAccount], int]:
        """
        Pure deterministic helper for Round Robin selection skipping ineligible accounts.
        Returns (chosen_account, next_index).
        """
        if not accounts:
            return None, current_index

        n = len(accounts)
        start_idx = current_index % n

        for offset in range(n):
            idx = (start_idx + offset) % n
            acc = accounts[idx]
            if acc.id in eligible_account_ids and acc.is_enabled:
                return acc, (idx + 1) % n

        return None, current_index

    @classmethod
    def choose_weighted_account(
        cls,
        account_weight_pairs: list[tuple[EmailAccount, int]],
        seed: Optional[int | str] = None,
    ) -> Optional[EmailAccount]:
        """
        Pure deterministic helper for Weighted Rotation selection.
        """
        if not account_weight_pairs:
            return None

        total_weight = sum(w for _, w in account_weight_pairs if w > 0)
        if total_weight <= 0:
            return account_weight_pairs[0][0]

        rng = random.Random(seed) if seed is not None else random.Random()
        pick_val = rng.randint(1, total_weight)

        cumulative = 0
        for acc, weight in account_weight_pairs:
            if weight > 0:
                cumulative += weight
                if pick_val <= cumulative:
                    return acc

        return account_weight_pairs[0][0]
