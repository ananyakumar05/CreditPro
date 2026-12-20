# Database Schema & Migration Plan

> **Status:** Phase 1 & Phase 2 core tables (`roles`, `users` with credentials, `consent_records`, `borrower_profiles`) are implemented via Alembic revisions `46e20a78a24a` and `6c2b04635f48`. Later domain tables remain planned.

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

## 3. Planned Future Tables (Not Yet Implemented)

1. **`evidence_records`** — Submitted financial evidence entries and verification state.
2. **`evidence_documents`** — Metadata and private storage paths inside `backend/private_uploads/`.
3. **`verification_reviews`** — Administrator review decisions and notes.
4. **`assessments`** — Rule-based snapshots separating profile confidence from financial assessment.
5. **`audit_logs`** — Immutable audit records for security and verification events.
