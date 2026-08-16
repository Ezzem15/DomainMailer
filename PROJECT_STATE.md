# DomainMailer — Project State

- **Version**: 0.1.0 (Phase 1)
- **Python Version**: 3.14.x
- **Target OS**: Windows Desktop (x64)
- **Current Phase**: Phase 1 — UX/UI Foundation + Leads + Settings

## Architecture & Tech Stack
- **GUI Framework**: PySide6 (Qt for Python)
- **Database**: SQLite (SQLAlchemy 2.0 ORM, stored in `%LOCALAPPDATA%\DomainMailer\domainmailer.db`)
- **Key Storage**: `keyring` for secure API token persistence
- **Layout**: `src`-layout (`src/domain_mailer/`, `tests/`)
- **Web Live Companion**: React 19 + TypeScript + Tailwind CSS (Google AI Studio Preview)

## Phase 1 Completed Scope
- [x] Python 3.14 compatible `pyproject.toml` specification (`requires-python = ">=3.14,<3.15"`)
- [x] Centralized UI Design System & Qt Stylesheet (Modern Windows desktop aesthetic, large readable typography, spacious cards, consistent controls, minimal technical jargon)
- [x] Application Main Window with responsive sidebar navigation:
  1. Dashboard
  2. New Campaign
  3. Campaigns
  4. Leads
  5. Settings
- [x] **Dashboard**: Clean campaign-centric view with clear empty state ("No campaigns yet", "Create your first domain outreach campaign", "Create Campaign" CTA).
- [x] **New Campaign (Shell/Wizard UI)**: 4-step progress header (1 Domain, 2 Leads, 3 Emails, 4 Send), Step 1 form with Domain Name input and Asking Price with USD `$499` display formatting (no currency selector).
- [x] **Campaigns (Shell)**: Clean campaign list container ready for future campaign management.
- [x] **Leads Management (Full Phase 1 CRUD & Import)**:
  - Data table with columns: Name, Email, Company, Status (`New`, `Contacted`, `Replied`, `Interested`, `Not Interested`, `Bounced`, `Unsubscribed`), Actions (Edit, Delete).
  - Search filter by Name, Email, Company, or Status.
  - Case-insensitive email normalization and duplicate prevention (`john@example.com` == `JOHN@example.com`).
  - **Add One Lead Modal**: First Name, Last Name, Email (mandatory), Company. Friendly validation.
  - **Paste Leads Modal**: Parses raw emails, `Name, email, company`, multi-line lists with auto-detection and summary (`X leads added`, `Y rows could not be added`).
  - **CSV Import Modal**: Automatic header mapping (`first_name`/`firstname`/`first name`, `last_name`/`lastname`, `email`/`email address`, `company`/`company name`) with instant import or manual column selection fallback.
- [x] **Settings Page (4 Clean Sections)**:
  1. **AI**: API Base URL, API Key (masked & secure), Model selector, collapsed advanced options.
  2. **Email Accounts**: Account list shell ("No email accounts configured"), "Add Account" foundation.
  3. **Prompts**: Editable Domain Sales Master Prompt and Follow-up Master Prompt seeded with strict non-invented factuality rules.
  4. **General**: Default follow-up count (4), default delay timings (3d, 4d, 5d, 7d), Backup/Restore placeholders.
- [x] Complete test suite covering database models, lead service, parser, and settings persistence.

## Known Issues
- None.

## Next Phase (Phase 2)
- Campaign sending engine, AI email generation with domain/price insertion obeying factuality rules, SMTP rotation foundation, and sequence scheduling.
