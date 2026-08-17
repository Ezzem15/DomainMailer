"""Settings service for AI configurations, prompt templates, and general settings."""

from __future__ import annotations
import json
from typing import Any, Optional
from sqlalchemy import select
from domain_mailer.config import (
    APP_NAME,
    DEFAULT_DOMAIN_SALES_PROMPT,
    DEFAULT_FOLLOWUP_PROMPT,
)
from domain_mailer.database.models import AppSetting, EmailAccount
from domain_mailer.database.session import get_db

KEYRING_SERVICE_NAME = f"{APP_NAME}_AI"
KEYRING_API_KEY_ACCOUNT = "ai_api_key"

_in_memory_ai_api_key = ""

class SettingsService:
    @staticmethod
    def get_setting(key: str, default: str = "", db_path: str | None = None) -> str:
        with get_db(db_path) as db:
            setting = db.scalar(select(AppSetting).where(AppSetting.key == key))
            return setting.value if setting else default

    @staticmethod
    def set_setting(key: str, value: str, db_path: str | None = None) -> None:
        with get_db(db_path) as db:
            setting = db.scalar(select(AppSetting).where(AppSetting.key == key))
            if setting:
                setting.value = value
            else:
                db.add(AppSetting(key=key, value=value))

    @staticmethod
    def get_ai_settings(db_path: str | None = None) -> dict[str, str]:
        base_url = SettingsService.get_setting("ai_base_url", "https://api.openai.com/v1", db_path)
        model = SettingsService.get_setting("ai_model", "gpt-4o-mini", db_path)
        api_key = SettingsService.get_ai_api_key(db_path)
        return {
            "base_url": base_url,
            "model": model,
            "api_key": api_key,
        }

    @staticmethod
    def save_ai_settings(base_url: str, model: str, api_key: str, db_path: str | None = None) -> None:
        SettingsService.set_setting("ai_base_url", base_url.strip(), db_path)
        SettingsService.set_setting("ai_model", model.strip(), db_path)
        SettingsService.set_ai_api_key(api_key.strip(), db_path)

    @staticmethod
    def get_ai_api_key(db_path: str | None = None) -> str:
        """Attempt to read from system keyring; fall back to session in-memory storage."""
        global _in_memory_ai_api_key
        try:
            import keyring
            key = keyring.get_password(KEYRING_SERVICE_NAME, KEYRING_API_KEY_ACCOUNT)
            if key is not None and key != "":
                return key
        except Exception:
            pass
        return _in_memory_ai_api_key

    @staticmethod
    def set_ai_api_key(api_key: str, db_path: str | None = None) -> None:
        global _in_memory_ai_api_key
        _in_memory_ai_api_key = api_key
        try:
            import keyring
            keyring.set_password(KEYRING_SERVICE_NAME, KEYRING_API_KEY_ACCOUNT, api_key)
        except Exception:
            pass

    @staticmethod
    def get_prompts(db_path: str | None = None) -> dict[str, str]:
        sales_prompt = SettingsService.get_setting("prompt_domain_sales", DEFAULT_DOMAIN_SALES_PROMPT, db_path)
        followup_prompt = SettingsService.get_setting("prompt_followup", DEFAULT_FOLLOWUP_PROMPT, db_path)
        return {
            "domain_sales_prompt": sales_prompt,
            "followup_prompt": followup_prompt,
        }

    @staticmethod
    def save_prompts(sales_prompt: str, followup_prompt: str, db_path: str | None = None) -> None:
        SettingsService.set_setting("prompt_domain_sales", sales_prompt, db_path)
        SettingsService.set_setting("prompt_followup", followup_prompt, db_path)

    @staticmethod
    def get_general_settings(db_path: str | None = None) -> dict[str, Any]:
        default_followups = int(SettingsService.get_setting("general_default_followups", "4", db_path))
        timings_str = SettingsService.get_setting(
            "general_followup_timings",
            json.dumps({"followup_1": 3, "followup_2": 4, "followup_3": 5, "followup_4": 7}),
            db_path,
        )
        try:
            timings = json.loads(timings_str)
        except Exception:
            timings = {"followup_1": 3, "followup_2": 4, "followup_3": 5, "followup_4": 7}

        return {
            "default_followups": default_followups,
            "timings": timings,
        }

    @staticmethod
    def save_general_settings(default_followups: int, timings: dict[str, int], db_path: str | None = None) -> None:
        SettingsService.set_setting("general_default_followups", str(default_followups), db_path)
        SettingsService.set_setting("general_followup_timings", json.dumps(timings), db_path)

    @staticmethod
    def get_email_accounts(db_path: str | None = None) -> list[EmailAccount]:
        with get_db(db_path) as db:
            return list(db.scalars(select(EmailAccount).order_by(EmailAccount.id.asc())).all())
