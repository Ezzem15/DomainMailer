"""Configuration, paths, and default constants for DomainMailer."""

from __future__ import annotations
import os
import sys
from pathlib import Path

APP_NAME = "DomainMailer"
APP_VERSION = "0.7.1"

def get_app_data_dir() -> Path:
    """Return %LOCALAPPDATA%\\DomainMailer on Windows or fallback on other platforms."""
    if sys.platform == "win32":
        local_app_data = os.getenv("LOCALAPPDATA")
        if local_app_data:
            base_dir = Path(local_app_data)
        else:
            base_dir = Path.home() / "AppData" / "Local"
    else:
        base_dir = Path.home() / ".local" / "share"

    app_dir = base_dir / APP_NAME
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir

def get_app_resource_dir() -> Path:
    """Return base directory for application resources (assets, icons, bundled data). Handles PyInstaller frozen state."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent.parent

DB_PATH = get_app_data_dir() / "domainmailer.db"
LOG_PATH = get_app_data_dir() / "domainmailer.log"
BACKUP_DIR = get_app_data_dir() / "backups"

DEFAULT_DOMAIN_SALES_PROMPT = """You are an expert domain name broker writing personalized, high-converting cold outreach emails to prospective buyers.

FACTUALITY & ACCURACY RULES:
- NEVER invent, extrapolate, or estimate:
  * CPC (Cost-Per-Click)
  * Search volume / search counts
  * Monthly or daily traffic
  * SEO rankings or keyword positions
  * Backlinks / authority metrics
  * Comparable domain sales / past sales
  * Automated appraisal values
  * Previous offers or other pending buyers
  * Company financial statistics
  * Redirect traffic examples
  * Projected marketing or ad spend savings
  * Future ranking improvements
- If any metrics or facts are not explicitly provided by the user, completely omit them.
- Keep the pitch direct, professional, concise (under 120 words for initial email).
- Clearly mention the domain name: {{domain}} and the asking price: ${{price}} USD.

Generate the sequence:
1. Initial Outreach (value proposition based purely on brand clarity, brevity, and direct ownership).
2. Follow-up 1 (Brief nudge asking if domain acquisition fits current roadmap).
3. Follow-up 2 (Focus on brand security, clean URL for campaigns/rebranding).
4. Follow-up 3 (Quick status check before reaching out to alternative buyers).
5. Follow-up 4 (Polite breakup message / final opportunity).
"""

DEFAULT_FOLLOWUP_PROMPT = """You are crafting a short, non-intrusive follow-up message regarding the domain name {{domain}} for ${{price}} USD.

FACTUALITY RULES:
- Do NOT fabricate urgency, fake deadlines, fake metrics, or fake competing bids.
- Keep it under 60 words.
- Polite, professional, and clear.
"""
