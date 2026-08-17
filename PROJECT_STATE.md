# DomainMailer — Project State

- **Version**: 0.7.1 (Performance Hotfix — Fast Startup, Batch Metrics & Responsive SMTP Workers)
- **Python Version**: 3.14.7 (Windows Desktop x64)
- **Current Phase**: Release 0.7.1 — Performance Hotfix
- **Status**: Production Ready / Release Ready

## Architecture & Tech Stack
- **GUI Framework**: PySide6 (Qt for Python) with custom clean theme & lazy page instantiation
- **Database**: SQLite WAL mode (`busy_timeout=5000ms`, `synchronous=NORMAL`, SQLAlchemy 2.0 ORM, indexed hot paths)
- **Key Storage**: `keyring` for secure AI API token and SMTP password persistence (lazy on-demand retrieval)
- **Layout**: Standard `src`-layout (`src/domain_mailer/`, `tests/`)
- **Background Execution**: Dedicated `QThread` workers (`SMTPTestWorker`, `TestEmailSendWorker`, `CampaignSendWorker`, `FullSequenceWorker`, `SingleStepWorker`, `VariantGeneratorWorker`)
- **AI Service**: OpenAI-compatible chat completion provider (`httpx` + standard library fallback)
- **Windows Packaging**: PyInstaller (`DomainMailer.spec`) + Inno Setup 6 (`installer/DomainMailer.iss`)
- **Web Live Companion**: React 19 + TypeScript + Tailwind CSS (AI Studio Preview)

---

## Phase Summary & Completed Scope

### Phase 1: Foundation & Data Architecture
- [x] SQLite schema initialization, SQLite models (`Lead`, `Campaign`, `CampaignLead`, `EmailMessage`, `EmailAccount`, `AppSetting`).
- [x] `LeadService` and `CampaignService` CRUD and deduplication.
- [x] PySide6 `MainWindow`, sidebar navigation, and global stylesheet.

### Phase 2: Lead Management & Multi-Format Ingestion
- [x] Ingestion parser supporting CSV files, direct text pastes, and single lead modal entries.
- [x] Automatic CSV column header auto-detection (email, first name, last name, company).
- [x] Comprehensive email syntax validation and domain normalization.
- [x] Search, filter, and batch association to campaigns.

### Phase 3: AI Sequence Generation & Strict Factuality
- [x] 5-step outbound email sequence engine (Initial + 4 Follow-ups).
- [x] `AIService` with strict factuality enforcement (never hallucinates CPC, search volume, past sales, or appraisal values).
- [x] `FullSequenceWorker` and `SingleStepWorker` for non-blocking asynchronous generation.
- [x] Collapsible verified metrics accordion and template variable interpolation.

### Phase 4: A/B Testing & Spintax Syntax Engine
- [x] `SpinService`: Resolves and validates spintax nested syntax `{{Option A|Option B}}` with deterministic per-lead seeds.
- [x] `CampaignVariant`: Support for variants A, B, C, D with custom percentage weight distributions totaling 100%.
- [x] Deterministic lead assignment hashing ensuring consistent variants per recipient across sequence follow-ups.
- [x] Variant Generator AI worker and dynamic variation previews.

### Phase 5: Multi-Inbox SMTP & Safety Rate Limits
- [x] `EmailAccountService` managing SMTP credentials via OS `keyring`.
- [x] SMTP presets for Gmail, Outlook, SendGrid, Mailgun, Amazon SES, Zoho, Yahoo, and Custom SMTP.
- [x] Sending rotation strategies: Single Primary Account, Multi-Inbox Round Robin, and Multi-Inbox Weighted Distribution.
- [x] Safety throttles: Daily limit, hourly limit, minimum per-account delay intervals, and usage tracking.

### Phase 6: Campaign Execution Engine & Delivery Controls
- [x] `CampaignExecutionService`: Preflight validation, template rendering, and transactional message dispatch.
- [x] `CampaignSendWorker` background thread for safe non-blocking dispatch with real-time UI signals.
- [x] Global suppression list (`SuppressionService`) and recipient stop conditions (Replied, Bounced, Unsubscribed, Interested, Not Interested).
- [x] Exponential backoff retries (up to 3 attempts) for transient SMTP connection drops.
- [x] `CampaignsPage` with live progress bars, status cards, and `CampaignLeadsStatusModal` for per-lead status overrides.

### Phase 7: Polish, Packaging & Production Hardening
- [x] **Settings Page Polish & Email Accounts Management**:
  - Full SMTP sender account management table with status indicators.
  - `AccountEditDialog` modal with auto-configuring service presets and live connection testing.
  - Prompts tab with "Reset to Defaults" capability.
  - General settings with follow-up timing customization.
- [x] **Backup & Restore Service (`BackupService`)**:
  - `create_backup`: Exports timestamped `DomainMailer_Backup_YYYY-MM-DD_HHMM.zip` containing `metadata.json` (version, schema, counts) and SQLite database. Keyring credentials remain securely outside plaintext files.
  - `validate_backup`: Validates archive structure, metadata, and SQLite database integrity before restoration.
  - `restore_backup`: Creates automatic safety backup (`.bak`) of existing database before swapping, ensuring complete rollback safety on corrupted archives.
- [x] **Safe Paths & Backwards-Compatible Migrations**:
  - Persistent storage in `%LOCALAPPDATA%\DomainMailer\` (Windows) or `~/.local/share/DomainMailer` (Linux/Mac).
  - SQLite auto-migration helper in `session.py` allowing older databases to upgrade seamlessly without data loss.
- [x] **Production Logging & Top-Level Exception Shielding**:
  - `setup_logging`: 5 MB rotating log handler with 3 backups, preventing indefinite file growth.
  - `setup_exception_hook`: Unhandled exception hook logging diagnostics and displaying friendly non-crashing dialogs.
- [x] **Windows Packaging Configurations**:
  - `DomainMailer.spec`: Clean PyInstaller spec configured for windowed GUI execution with bundled dependencies and assets.
  - `installer/DomainMailer.iss`: Modern Inno Setup 6 installer creating Start Menu and Desktop shortcuts while safely preserving user databases upon uninstall/update.

### Performance Hotfix 0.7.1
- [x] **Fast Startup via Lazy Page Instantiation**: `MainWindow` only instantiates the primary dashboard view on initial window show, lazily instantiating subsequent pages (`NewCampaignPage`, `CampaignsPage`, `LeadsPage`, `SettingsPage`) on user navigation. Background sending engine starts with a delayed single-shot timer.
- [x] **Non-Blocking Background SMTP Workers**: Added `SMTPTestWorker` and `TestEmailSendWorker` (`QThread`) with Qt signal communication. SMTP connection checks and test sends in `AccountEditDialog` and `SettingsPage` never freeze or stutter the GUI thread.
- [x] **Database & Query Optimization**: Enabled SQLite WAL mode, `busy_timeout = 5000ms`, `synchronous = NORMAL`, added compound indexes across foreign keys and status columns (`ix_campaigns_status`, `ix_campaign_leads_campaign_id`, `ix_campaign_leads_lead_id`, `ix_email_messages_campaign_id`, `ix_email_messages_status`, `ix_email_account_usages_account_id_date`).
- [x] **Batch Metrics Resolution (N+1 Elimination)**: Added `get_all_card_metrics_batch` to `CampaignExecutionService`, collapsing N per-campaign dashboard queries into 3 indexed batch queries.

---

## Architectural Decisions & Deferrals

1. **IMAP Reply Detection (Deferred)**:
   - *Decision*: Inbound IMAP mailbox syncing is intentionally deferred to avoid requiring users to grant full mailbox read permissions and maintain persistent IMAP polling connections.
   - *Current Implementation*: Leads can be quickly updated in the UI or marked Replied/Unsubscribed/Bounced in one click via `CampaignLeadsStatusModal`, immediately halting sequence follow-ups.

2. **Windows Background Service (Deferred)**:
   - *Decision*: Avoided installing a separate background Windows NT Service / Daemon.
   - *Current Implementation*: Sending runs via `QThread` inside the desktop app. If the application is closed, pending messages remain queued in SQLite and resume automatically on next launch.

3. **Tracking Pixels & Click Redirects (Deferred)**:
   - *Decision*: Plaintext and clean direct HTML emails are prioritized to ensure maximum inbox deliverability for domain name sales outreach.

---

## Verification & Testing
- **Test Suite**: 67 unit and integration tests passing (`PYTHONPATH=src python3 -m unittest discover tests`).
- **App Status**: Release version 0.7.1 verified for Windows packaging and distribution.
