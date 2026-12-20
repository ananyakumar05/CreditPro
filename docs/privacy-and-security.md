# Privacy and Security Guidelines

> **Status:** Phase 2 authentication, consent, and RBAC protections implemented. Document storage/audit enforcement will be added in upcoming evidence/verification phases.

## 1. Authentication, Tokens & CSRF

- Passwords are validated for strength (10–128 characters, mixed case, digit, special character) and hashed with **Argon2id** (`argon2-cffi`). Plaintext passwords and hashes are never returned in API responses or logs.
- JWT access tokens are signed with `JWT_SECRET_KEY` (loaded from environment/`.env`, never hardcoded) and stored in an **`HttpOnly`, `SameSite=Lax` cookie** rather than browser `localStorage`.
- Repeated failed sign-ins are throttled (HTTP 429 with `Retry-After`): by default 5 failures per IP + email and 20 per IP within 15 minutes. A successful sign-in clears the IP + email counter. **Limitation:** counters are held in process memory, so they reset on restart and are not shared across multiple worker processes.
- When an authenticated request returns 401 (expired or invalid session), the frontend clears its session state and returns the user to sign-in with an explanatory notice.
- In development the SPA calls same-origin `/api` through the Vite proxy so the `SameSite=Lax` cookies stay first-party.
- State-changing authenticated endpoints (`POST`, `PUT`, `PATCH`, `DELETE`) enforce double-submit CSRF protection via the `creditpro_csrf_token` cookie and `X-CSRF-Token` request header.

## 2. Role-Based Access Control & Admin Provisioning

- Public registration (`/api/v1/auth/register`) strictly creates `BORROWER` accounts and rejects extra fields such as `role`.
- `ADMIN` accounts can only be provisioned by an existing authorized `ADMIN` (`POST /api/v1/admin/admins`) or via the non-production CLI bootstrap (`python -m app.db.seed_admin`).
- Endpoints enforce role guards (`BORROWER` vs. `ADMIN`) via `require_role(...)`.

## 3. Data Collection & Consent

- Explicit `CORE_PLATFORM_PROCESSING` consent is captured and verified before borrower profile onboarding.
- `OPTIONAL_DATA_SHARING` consent is strictly optional; declining or withdrawing it never blocks onboarding or causes a negative assessment.
- Withdrawing core consent blocks profile edits (and, in later modules, new evidence and assessments) with an explanatory 403; existing records are kept and the borrower can restore consent from the dashboard.
- Consent history is preserved: withdrawal updates the active record (`granted = false`, `revoked_at` set), and subsequent grants create new records.
- Only coarse regional fields (`state`, `district`) are collected; no continuous location tracking is implemented.

## 4. Audit Trail

- Registration, admin creation, consent grant/decline/revocation and profile creation/updates are recorded in the append-only `audit_logs` table, in the same database transaction as the action.
- A database trigger rejects `UPDATE` and `DELETE` on audit rows. Audit details hold non-sensitive metadata only (no passwords, tokens or profile values).
- Only administrators can read the audit trail (`GET /api/v1/admin/audit-logs`).
- Limitation: a database owner can still `TRUNCATE`; a separate least-privilege DB role is required for production.

## 5. Document Protection & Secrets Hygiene (Upcoming + Ongoing)

- Uploaded evidence documents will be stored in `backend/private_uploads/`, outside public web roots, and served only via authenticated, role-authorized endpoints.
- Secrets, `.env` files, credentials, and uploaded user documents remain excluded from Git via `.gitignore`.
