# Database Schema & Migration Plan

> **Status:** Core tables (`roles`, `users`, `consent_records`, `borrower_profiles`) and the append-only `audit_logs` table are implemented via Alembic revisions `46e20a78a24a`, `6c2b04635f48` and `6c8c77d1a52e`. Evidence, document, review and assessment tables are planned (see `docs/dev-notes/01-implementation-plan.md`).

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

## 3. Planned Future Tables (Not Yet Implemented)

1. **`evidence_records`** — Submitted financial evidence entries and verification state.
2. **`evidence_documents`** — Metadata and private storage paths inside `backend/private_uploads/`.
3. **`verification_reviews`** — Administrator review decisions and notes.
4. **`assessments`** — Rule-based snapshots separating profile confidence from financial assessment.
