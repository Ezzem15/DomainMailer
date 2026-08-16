# DomainMailer (Phase 1)

DomainMailer is a modern Windows desktop application specifically built for selling domain names using cold email outreach.

Target Environment: **Python 3.14 on Windows**

## Core Architecture
- **GUI**: PySide6 (Qt 6)
- **Database**: SQLite with SQLAlchemy 2.0 ORM (`%LOCALAPPDATA%\DomainMailer\domainmailer.db`)
- **Key Storage**: `keyring` (system credential manager with secure local fallback)
- **HTTP Client**: `httpx`

## Workflow & Navigation
1. **Dashboard**: Clean campaign-oriented view with single primary action.
2. **New Campaign**: 4-step wizard shell (Domain & USD Price → Leads → Emails → Send).
3. **Campaigns**: Campaign management shell.
4. **Leads**: Full lead management (Search, Add One Lead, Paste Leads multi-format parsing, CSV Import with automatic header detection, duplicate normalization).
5. **Settings**: 4 clean sections (AI, Email Accounts, Prompts seeded with strict non-invented facts rules, General timing/backup preferences).

## Running on Windows (Python 3.14)
```powershell
# Create virtual environment with Python 3.14
python -m venv .venv

# Install project in editable mode
.\.venv\Scripts\python.exe -m pip install -e .

# Run test suite
.\.venv\Scripts\python.exe -m pytest

# Launch Application
.\.venv\Scripts\python.exe -m domain_mailer
```
