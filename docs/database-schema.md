# Database Schema & Migration Plan

> **Status:** All MVP tables are implemented via Alembic revisions `46e20a78a24a` → `6c2b04635f48` → `6c8c77d1a52e` (audit) → `3770ff763e4a` (evidence) → `ed9e26cccc29` (documents) → `d6a7074ccf50` (reviews) → `e2c7a4486b9e` (assessment snapshots, head). Each revision was checked with an upgrade → downgrade → upgrade round trip on `creditpro_test`.

## 1. Migration & Seeding Workflow

- Schema changes are managed via **Alembic** (`backend/alembic/`) against **PostgreSQL**, using `Base.metadata` (`backend/app/db/base.py`) and the central model registry (`backend/app/db/models.py`).
- All primary keys are `UUID`; all tables include timezone-aware `created_at` and `updated_at` timestamps via `TimestampMixin`.
- Baseline roles (`BORROWER`, `ADMIN`) are seeded idempotently via `seed_roles` (`backend/app/modules/auth/seed.py` / `python -m app.db.seed`) using `ON CONFLICT (name) DO NOTHING`.

## 2. Implemented Phase 1 Tables

### `roles` (`app/modules/auth/models.py`)
- `id` (`UUID`, PK)
- `name` (`VARCHAR(50)`, `NOT NULL`, `UNIQUE`) — seeded values: `BORROWER`, `ADMIN`
- `description` (`VARCHAR(255)`, nullable)
- `created_at`, `updated_at` (`TIMESTAMPTZ`, `NOT NULL`)

### `users` (`app/modules/auth/models.py`)
- `id` (`UUID`, PK)
- `email` (`VARCHAR(255)`, `NOT NULL`) — normalized to trimmed lowercase in Python (`@validates`) and enforced by DB check constraint (`email = lower(btrim(email)) AND length(btrim(email)) > 0`) plus case-insensitive unique index `uq_users_email_lower` on `lower(email)`
- `full_name` (`VARCHAR(150)`, `NOT NULL`)
- `password_hash` (`VARCHAR(255)`, `NOT NULL`) — Argon2id hash (never returned in API responses)
- `role_id` (`UUID`, FK → `roles.id` `ON DELETE RESTRICT`, `NOT NULL`, indexed)
- `is_active` (`BOOLEAN`, `NOT NULL`, default `true`)
- `last_login_at` (`TIMESTAMPTZ`, nullable)
- `is_synthetic` (`BOOLEAN`, `NOT NULL`, default `false`) — marks clearly labelled demo/test accounts; any future dataset must exclude these rows
- `created_at`, `updated_at` (`TIMESTAMPTZ`, `NOT NULL`)

### `consent_records` (`app/modules/auth/models.py`)
- `id` (`UUID`, PK)
- `user_id` (`UUID`, FK → `users.id` `ON DELETE CASCADE`, `NOT NULL`, indexed)
- `consent_type` (`VARCHAR(100)`, `NOT NULL`)
- `policy_version` (`VARCHAR(50)`, `NOT NULL`)
- `granted` (`BOOLEAN`, `NOT NULL`)
- `purpose` (`TEXT`, `NOT NULL`)
- `granted_at` (`TIMESTAMPTZ`, `NOT NULL`, default `now()`)
- `revoked_at` (`TIMESTAMPTZ`, nullable; `CHECK (revoked_at IS NULL OR revoked_at >= granted_at)`)
- `created_at`, `updated_at` (`TIMESTAMPTZ`, `NOT NULL`)
- **History Semantics:** Revocation updates the targeted active record (`granted = false`, `revoked_at` populated). Subsequent consent grants insert new rows. Partial unique index `uq_consent_active_user_type` (`WHERE granted = true AND revoked_at IS NULL`) prevents duplicate simultaneous active grants for the same `(user_id, consent_type)` while preserving full historical rows.

### `borrower_profiles` (`app/modules/borrowers/models.py`)
- `id` (`UUID`, PK)
- `user_id` (`UUID`, FK → `users.id` `ON DELETE CASCADE`, `NOT NULL`, `UNIQUE`, indexed)
- `segment` (`VARCHAR(50)`, `NOT NULL`, indexed; `CHECK (segment IN ('FARMER', 'STARTUP'))`)
- `entity_name` (`VARCHAR(200)`, `NOT NULL`)
- `state` (`VARCHAR(100)`, nullable — coarse administrative region only)
- `district` (`VARCHAR(100)`, nullable — coarse administrative region only)
- `primary_activity` (`VARCHAR(255)`, nullable)
- `years_active` (`INTEGER`, nullable; `CHECK (years_active IS NULL OR years_active >= 0)`)
- `segment_details` (`JSONB`, `NOT NULL`, default `'{}'::jsonb` — extensible segment-specific attributes)
- `created_at`, `updated_at` (`TIMESTAMPTZ`, `NOT NULL`)

### `audit_logs` (`app/modules/audit/models.py`, revision `6c8c77d1a52e`)
- `id` (`UUID`, PK)
- `occurred_at` (`TIMESTAMPTZ`, `NOT NULL`, default `now()`, indexed)
- `actor_user_id` (`UUID`, nullable, indexed) — `NULL` for system actions (e.g. CLI admin bootstrap)
- `actor_role` (`VARCHAR(20)`, `NOT NULL`) — `BORROWER`, `ADMIN` or `SYSTEM` at the time of the action
- `action` (`VARCHAR(60)`, `NOT NULL`, indexed) — `USER_REGISTERED`, `ADMIN_CREATED`, `CONSENT_GRANTED`, `CONSENT_DECLINED`, `CONSENT_REVOKED`, `PROFILE_CREATED`, `PROFILE_UPDATED` (later modules add evidence, document and review actions)
- `entity_type` (`VARCHAR(40)`), `entity_id` (`UUID`, nullable) — index `ix_audit_logs_entity`
- `subject_user_id` (`UUID`, nullable) — index `ix_audit_logs_subject_occurred (subject_user_id, occurred_at)`
- `details` (`JSONB`, `NOT NULL`, default `{}`) — non-sensitive metadata only; keys containing password/hash/token/secret/csrf/cookie are rejected by the service; profile updates record changed field *names*, never values
- **Append-only:** trigger `audit_logs_append_only` (function `audit_logs_reject_modification()`) raises on any `UPDATE` or `DELETE`.
- Actor and subject IDs are intentionally **not foreign keys**, so audit history survives account deletion and never blocks it.
- Audit rows are added in the **same transaction** as the action they record.
- **Limitation:** `TRUNCATE` and table owners/superusers can still remove rows; production would need a separate, non-owner application database role.

### `evidence_records` (`app/modules/evidence/models.py`, revision `3770ff763e4a`)
- `id` (`UUID`, PK); `borrower_profile_id` (FK → `borrower_profiles.id` `ON DELETE CASCADE`, indexed); `submitted_by_user_id` (FK → `users.id` `ON DELETE CASCADE`)
- `category` (`VARCHAR(60)`) — code from the category registry `app/modules/evidence/categories.py`; deliberately **not** a DB enum so new categories/segments need no migration
- `details_schema_version` (`SMALLINT`) and `flow_role` (`VARCHAR(20)`, `CHECK IN (CASH_INFLOW, CASH_OUTFLOW, OBLIGATION, REPAYMENT, ACTIVITY, SUMMARY)`) — copied from the registry at submission so later registry changes never reinterpret old records
- `title` (`VARCHAR(200)`), `description` (`TEXT`, nullable)
- `period_start`, `period_end` (`DATE`, `CHECK (period_end >= period_start)`)
- `amount` (`NUMERIC(14,2)`, nullable, `CHECK (amount IS NULL OR amount >= 0)`), `currency` (`CHAR(3)` default `INR`)
- `details` (`JSONB`) — category-specific fields, validated by the category's Pydantic model in the application layer
- `status` (`VARCHAR(20)`, `CHECK IN (PENDING, VERIFIED, REJECTED, WITHDRAWN)`, default `PENDING`)
- `resubmission_of_id` (self-FK `ON DELETE SET NULL`, `UNIQUE`, nullable) — links a resubmission to the rejected original (used from M4)
- `submitted_at`, `status_changed_at`, `created_at`, `updated_at` (`TIMESTAMPTZ`)
- Indexes: `(borrower_profile_id, status)`, `(status, submitted_at)` for the review queue, `(borrower_profile_id, category, period_end)`

### `evidence_documents` (`app/modules/evidence/models.py`, revision `ed9e26cccc29`)
- `id` (`UUID`, PK); `evidence_id` (FK → `evidence_records.id` `ON DELETE RESTRICT`, indexed); `uploaded_by_user_id` (FK → `users.id` `ON DELETE CASCADE`)
- `original_filename` (`VARCHAR(255)`) — sanitised display name only, never used as a path
- `content_type` (`VARCHAR(50)`, `CHECK IN ('application/pdf','image/png','image/jpeg')`) — from the detected file signature, not the client header
- `size_bytes` (`INTEGER`, `CHECK (size_bytes > 0 AND size_bytes <= 5242880)`)
- `sha256` (`CHAR(64)` as `VARCHAR(64)`) — plaintext hash; used for duplicate detection and an integrity check on every download
- `storage_key` (`VARCHAR(80)`, `UNIQUE`) — random hex; file at `PRIVATE_UPLOAD_DIR/<storage_key>.enc`
- `encryption_scheme` (`VARCHAR(20)`) — `FERNET_V1`; `uploaded_at` (`TIMESTAMPTZ`)
- At most 3 documents per entry (enforced in the service with a row lock on the evidence entry).
- `ON DELETE RESTRICT` on `evidence_id` means evidence rows with documents cannot be silently deleted; a future account-deletion feature must remove files explicitly.

### `evidence_reviews` (`app/modules/verification/models.py`, revision `d6a7074ccf50`)
- `id` (`UUID`, PK); `evidence_id` (FK → `evidence_records.id`, **`UNIQUE`**: one final decision per entry); `reviewer_user_id` (FK → `users.id`, nullable)
- `decision` (`CHECK IN ('VERIFIED','REJECTED')`)
- `reason_code` (`VARCHAR(40)`), `note` (`TEXT`) — **`CHECK`: a rejection needs a reason code and a non-blank note**
- `evidence_basis` (`CHECK IN ('DOCUMENT_SUPPORTED','SELF_DECLARED')`) and `document_count_at_review` — what the reviewer saw at decision time
- `decided_at` (`TIMESTAMPTZ`)
- The decision, the entry's status change, the audit row and the assessment snapshot are written in one transaction, with a row lock on the evidence entry.

### `assessment_snapshots` (`app/modules/assessment/models.py`, revision `e2c7a4486b9e`)
- `id` (`UUID`, PK); `borrower_profile_id` (FK, index with `created_at`)
- `calculation_version` (e.g. `rules-v1.0`), `rules_config_hash` (SHA-256 of the rule constants)
- `window_start`, `window_end` (`DATE`)
- **Profile Confidence:** `profile_confidence_band` (`CHECK IN (LOW, MEDIUM, HIGH)`), `profile_confidence_points`, `profile_confidence_breakdown` (`JSONB`)
- **Financial Activity (separate columns):** `financial_activity_status`, `financial_activity` (`JSONB`)
- **Repayment:** `repayment_status` (`CHECK IN (UNAVAILABLE, OBSERVED)`), `repayment` (`JSONB`)
- `explanations`, `evidence_refs` (`JSONB`), `result_hash` (de-duplication), `trigger`, `trigger_review_id`, `created_at`
- Snapshots are never updated; a new one is written only when the result hash changes.

## 3. Not implemented

- Lender/third-party sharing tables, notification tables, ML feature stores. None are needed for the MVP.
