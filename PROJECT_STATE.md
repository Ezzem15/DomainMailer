# DomainMailer — Project State

- **Version**: 0.2.0 (Phase 2 Complete)
- **Python Version**: 3.14.x
- **Target OS**: Windows Desktop (x64)
- **Current Phase**: Phase 2 — Simple Campaign Workflow + Campaign Editing

## Architecture & Tech Stack
- **GUI Framework**: PySide6 (Qt for Python)
- **Database**: SQLite (SQLAlchemy 2.0 ORM, stored in `%LOCALAPPDATA%\DomainMailer\domainmailer.db`)
- **Key Storage**: `keyring` for secure API token persistence
- **Layout**: `src`-layout (`src/domain_mailer/`, `tests/`)
- **Web Live Companion**: React 19 + TypeScript + Tailwind CSS (Google AI Studio Preview)

## Phase 2 Completed Scope
- [x] **Campaign Database Schema & SQLAlchemy ORM**:
  - `Campaign`: `id`, `domain_name`, `asking_price` (integer USD), `status` (`Draft`, `Ready`, `Running`, `Paused`, `Completed`, `Stopped`), `current_step` (1-4), `created_at`, `updated_at`.
  - `CampaignLead`: Association table linking `campaign_id` to `lead_id` with `created_at` timestamp.
  - Deleting a campaign removes associations while preserving the underlying prospective leads.
- [x] **Campaign Service**:
  - `create_campaign`: Normalizes domain, validates price, sets default `Draft` status.
  - `update_campaign`: Updates domain, price, status, or step progression.
  - `add_lead_to_campaign`: Links existing lead while preventing duplicates.
  - `add_one_lead_to_campaign`: Creates global lead and links to campaign.
  - `paste_leads_to_campaign`: Bulk parses lines, creates/links leads, and returns exact count summaries (`X added, Y skipped`).
  - `import_csv_leads_to_campaign`: Bulk maps and links CSV rows to campaign.
  - `remove_lead_from_campaign`: Unlinks lead from campaign without deleting global lead.
  - `duplicate_campaign`: Duplicates campaign and all lead associations as a new `Draft`.
  - `delete_campaign`: Removes campaign record safely.
- [x] **4-Step Campaign Workflow & Editing UI**:
  - **Step 1: Domain & Pricing**:
    - Domain input with auto-trimming and protocol/www normalization (`https://www.example.com/` -> `example.com`).
    - Asking price input with positive numeric validation and `$499` USD format.
    - Inline error indicators and "Continue to Leads →".
  - **Step 2: Leads Selection & Management**:
    - Action buttons: `[ Paste Leads ]`, `[ + Add One Lead ]`, `[ Import CSV ]`.
    - Real-time campaign leads table with Name, Email, Company, and `Remove` action.
    - Toast feedback: `"24 leads added"`, `"3 rows could not be added"`.
    - Lead count tracker (`X leads`) and `[ ← Back to Domain ]` / `[ Continue to Emails → ]`.
  - **Step 3: Emails (Polished Phase 2 Placeholder)**:
    - Title: "Generate Emails", Subtitle: "Your email sequence will be generated here."
    - Button: "Generate with AI" (disabled with "Available in the next phase").
    - 5 empty sequence cards: Initial Email, Follow-up 1, Follow-up 2, Follow-up 3, Follow-up 4.
    - `[ ← Back to Leads ]` and `[ Continue to Send → ]`.
  - **Step 4: Send Settings (Polished Phase 2 Placeholder)**:
    - Title: "Send Settings", Subtitle: "Configure your delivery schedule and sending limits."
    - Form placeholders: From account, Daily Limit (50 emails/day), Delay between emails (90-150s), Schedule.
    - Primary button: "Start Campaign" (disabled with "Configure email generation and sending in the next phases.").
    - `[ ← Back to Emails ]` and `[ Return to Campaigns ]`.
- [x] **Campaigns Page & Dashboard**:
  - Displays modern campaign cards with Domain, Asking Price, Lead count, and Status badge.
  - Action buttons: `[ Open ]`, `[ Edit ]`, `[ Duplicate ]`, `[ Delete ]`.
  - Delete confirmation dialog: `"Delete this campaign? Your leads will not be deleted."`
  - Clicking `[ Edit ]` loads the campaign directly into the wizard.
  - Duplicate creates a new Draft campaign copy with all lead associations cloned.
- [x] **Draft Auto-save & Validation**:
  - Auto-saves draft state on step navigation and field submission.
- [x] **Comprehensive Test Suite**:
  - 26 tests covering database models, campaign service, lead linking, duplicate prevention, price/domain validations, and parser routines.

## Phase 2 Status
- **Status**: Complete & Verified
- **App Launch**: Successful
- **Tests**: 26/26 Passing
- **Known Issues**: None

## Next Phase (Phase 3)
- AI email generation using configured API key & prompt templates (Strict non-hallucination factuality enforcement), sequence preview, and manual copy editing.
