# Database Schema & Migration Plan

> **Status:** Planning document only. Database models and Alembic migrations have not been generated yet.

## 1. Migration Workflow

Schema changes will be managed exclusively via **Alembic** (`backend/alembic/`) against **PostgreSQL**, using SQLAlchemy's shared `Base.metadata` in `backend/app/db/base.py`.

## 2. Planned Core Entities

1. **`users`**: Account credentials, role (`borrower`, `admin`), active status, timestamps.
2. **`consent_records`**: Explicit user consent version, purpose, grant/revocation timestamps (captured prior to evidence collection).
3. **`borrower_profiles`**: Base borrower details linked to `users`, `segment` (`farmer`, `startup`, extensible), and structured/JSONB segment-specific profile attributes.
4. **`evidence_records`**: Submitted evidence category (e.g., crop records, harvest sales, invoices, operating bills), period covered, declared amounts, verification state (`pending`, `verified`, `rejected`), and submitter reference.
5. **`evidence_documents`**: Metadata and private storage path/checksum for uploaded supporting files stored in `backend/private_uploads/` (never publicly served).
6. **`verification_reviews`**: Administrator reviewer ID, decision, rationale/notes, and timestamp.
7. **`assessments`**: Rule-based assessment snapshots storing separate **profile confidence** and **financial capacity/assessment** components, repayment history status (including `unavailable` for first-time borrowers), rule explanations, and rule engine version.
8. **`audit_logs`**: Immutable records of security-relevant and verification actions.
