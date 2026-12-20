# API Overview

> **Status:** `health`, `auth`, `consent`, `borrowers` onboarding, `admin` baseline and admin audit-log endpoints implemented. Evidence, verification, and assessment endpoints remain planned for later phases.

## 1. Implemented Endpoints

### System
- `GET /health` — Service health and environment status (public)
- `GET /health/db` — PostgreSQL connectivity check (`SELECT 1`, public)

### Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` — Public **Borrower-only** registration; sets `HttpOnly` JWT cookie + `creditpro_csrf_token` cookie
- `POST /api/v1/auth/login` — Authenticates email/password via Argon2id and sets auth + CSRF cookies
- `POST /api/v1/auth/logout` — Clears auth and CSRF cookies (authenticated + CSRF-checked)
- `GET /api/v1/auth/me` — Returns current user summary and derived onboarding state (authenticated)

### Consent (`/api/v1/consent`)
- `GET /api/v1/consent/policy` — Lists current consent policy metadata (`CORE_PLATFORM_PROCESSING` required; `OPTIONAL_DATA_SHARING` optional)
- `GET /api/v1/consent/me` — Lists full consent history for the current user (authenticated)
- `POST /api/v1/consent` — Records explicit consent grant or optional decline (authenticated + CSRF-checked)
- `POST /api/v1/consent/{consent_id}/revoke` — Withdraws an active consent record in place while preserving history (authenticated + CSRF-checked)

### Borrower Onboarding (`/api/v1/borrowers`)
- `GET /api/v1/borrowers/me` — Returns current `BORROWER` profile (`BORROWER` role)
- `POST /api/v1/borrowers/onboarding/farmer` — Creates `FARMER` profile (requires `BORROWER` role + active `CORE_PLATFORM_PROCESSING` consent + CSRF)
- `POST /api/v1/borrowers/onboarding/startup` — Creates `STARTUP` profile (requires `BORROWER` role + active `CORE_PLATFORM_PROCESSING` consent + CSRF)
- `PUT /api/v1/borrowers/me` — Updates borrower profile within existing segment (`BORROWER` role + CSRF)

### Evidence (`/api/v1/evidence`, `BORROWER` role, own records only)
- `GET /api/v1/evidence/categories` — Categories for the borrower's segment with flow role, explanation and generated form-field specs
- `GET /api/v1/evidence?status=&category=` — Own evidence, newest first (readable without active consent)
- `POST /api/v1/evidence` — Submit an entry; starts `PENDING` (active core consent + CSRF); audited `EVIDENCE_SUBMITTED`
- `GET /api/v1/evidence/{id}` — Detail, incl. linked invoice (payments) or linked-payment coverage (invoices)
- `PUT /api/v1/evidence/{id}` — Edit a `PENDING` entry; category is fixed (active core consent + CSRF); audited with changed field names
- `POST /api/v1/evidence/{id}/withdraw` — Withdraw a `PENDING` entry (CSRF; allowed without consent because it reduces processing)
- `POST /api/v1/evidence/{id}/documents` — Multipart upload (`file`): PDF/PNG/JPG by real signature, ≤ 5 MB, ≤ 3 per entry, `PENDING` entries only (active core consent + CSRF); stored encrypted; flags `possible_duplicate` if the same file is on another of the borrower's entries; audited `DOCUMENT_UPLOADED`
- `DELETE /api/v1/evidence/{id}/documents/{doc_id}` — Remove from a `PENDING` entry (CSRF; consent not required); file deleted from storage; audited
- `GET /api/v1/evidence/{id}/documents/{doc_id}/download` — Decrypt and return own document (`attachment`, `nosniff`, `no-store`); audited `DOCUMENT_DOWNLOADED`
- Upload errors: 413 too large, 422 wrong type/signature/empty, 409 limit/duplicate/not pending, 503 storage key not configured.
- Another borrower's entry returns **404**; non-pending edits/withdrawals return **409**; validation errors return **422** with field-level messages; no profile yet returns **409**.

### Administrator (`/api/v1/admin`)
- `GET /api/v1/admin/overview` — Aggregate account/profile counts (`ADMIN` role)
- `GET /api/v1/admin/users` — Lists accounts without exposing password hashes (`ADMIN` role)
- `POST /api/v1/admin/admins` — Provisions another `ADMIN` account (`ADMIN` role + CSRF); audited as `ADMIN_CREATED`
- `GET /api/v1/admin/evidence/{id}/documents/{doc_id}/download` — Decrypt a borrower's document for review (`ADMIN`; audited; **403 "Review paused"** while the borrower's core consent is withdrawn)
- `GET /api/v1/admin/audit-logs?subject_user_id=&action=&limit=&offset=` — Read-only, newest-first audit trail with actor/subject emails (`ADMIN` role; `limit` 1–200, default 50)

User summaries (`/auth/me`, `/admin/users`) include `is_synthetic`.

## 2. Planned Future API Domains

- `/api/v1/verification/*` — Administrator verification queue and review actions
- `/api/v1/assessment/*` — Rule-based profile assessment generation and explanations
