# CreditPro: Low-Level Design (LLD)

Version: MVP, 21 Dec 2026. Paths are relative to `backend/` and `frontend/src/`. Class view: see
[diagrams.md §3](diagrams.md#3-class-diagram-domain-model).

## 1. Backend package layout

```text
app/
├── main.py                 # FastAPI app, CORS, router registration, /health, /health/db
├── core/config.py          # Settings from env (.env): DB URL, JWT secret, cookie flags, upload dir, keys
├── core/security.py        # Argon2id hash/verify, password policy, JWT create/decode, CSRF token, cookies
├── core/rate_limit.py      # In-memory sliding window: 5 failures per IP+email, 20 per IP, 900 s → 429
├── db/                     # Base, session, model registry, seed (roles), seed_admin, seed_demo
├── storage/encrypted_store.py  # MultiFernet save/read/delete, atomic write, 0600, random keys
└── modules/
    ├── auth/               # models (Role, User, ConsentRecord), router, consent_router, admin_router, dependencies
    ├── borrowers/          # BorrowerProfile, onboarding + profile edit, dependencies (get_current_profile)
    ├── evidence/           # categories (registry), models, schemas, service, documents, files, router, admin_router
    ├── verification/       # EvidenceReview, RejectionReason, service.decide/after_decision, router
    ├── assessment/         # rules_config, engine (pure), schemas, models, service, router
    └── audit/              # AuditLog, AuditAction, record_audit_event, admin reader
```

## 2. Request pipeline

1. **Cookie auth** – `get_current_user` decodes the JWT from the `creditpro_access_token` HttpOnly cookie;
   expired or invalid → 401 (the client's global listener shows "session expired").
2. **CSRF** – state-changing routes compare the `X-CSRF-Token` header with the `creditpro_csrf_token` cookie
   (`secrets.compare_digest`); mismatch → 403.
3. **RBAC** – `require_role(RoleName.ADMIN | BORROWER)`.
4. **Consent gate** – `require_active_core_consent` for submissions, edits, uploads, resubmissions, assessment.
5. **Ownership** – borrower routes resolve `get_current_profile` and always filter by
   `borrower_profile_id`; a foreign ID returns 404 (no existence leak).
6. **Service call** in one SQLAlchemy session; the service adds audit rows before the router commits.

## 3. Evidence category registry (`evidence/categories.py`)

Each `CategoryDef` has: `code`, `label`, `short_label`, `segments`, `flow_role`, `confidence_group`,
`details_model` (Pydantic, versioned), `amount_required`, `freshness` rule. Field specs for the UI are generated
from the Pydantic model (type, label, options, min/max), so adding a category needs no migration and no new form.

| Flow role | Farmer categories | Startup categories |
|---|---|---|
| CASH_INFLOW | Produce sale, Other farm income | Customer payment, Other business income |
| CASH_OUTFLOW | Input purchase, Equipment, Farm operating expense | Operating expense, Payroll summary |
| OBLIGATION | Utility bill, Insurance, Other recurring expense | Recurring bill, Utility bill, Insurance, Other recurring expense |
| REPAYMENT | Loan repayment | Loan repayment |
| ACTIVITY | Crop cycle | Sales invoice |
| SUMMARY | Bank statement summary | Bank statement summary, GST filing summary |

`ACTIVITY` and `SUMMARY` are never added to money totals (prevents double counting). A customer payment may
reference an invoice (`invoice_evidence_id`); the invoice shows the linked payment coverage.

## 4. State machine: evidence entry

```text
PENDING --admin verify--> VERIFIED   (final)
PENDING --admin reject--> REJECTED   (final; reason code + note required)
PENDING --borrower withdraw--> WITHDRAWN (final)
REJECTED --borrower resubmit--> new PENDING entry (resubmission_of_id = original; at most once, UNIQUE)
```

Edits and document changes are allowed only while `PENDING` (409 otherwise).

## 5. Verification decision (`verification/service.decide`)

1. `SELECT … FOR UPDATE` on the evidence row (prevents two admins deciding at once).
2. Reject if not `PENDING` (409) or the borrower's core consent is withdrawn (403 "Review paused").
3. Count documents → `evidence_basis` = `DOCUMENT_SUPPORTED` or `SELF_DECLARED` (frozen at review).
4. Insert `EvidenceReview`; set status and `status_changed_at`.
5. `record_audit_event(EVIDENCE_VERIFIED | EVIDENCE_REJECTED)` with category, basis, reason code; the free-text
   note is **not** copied to the audit log.
6. `after_decision` → `assessment.service.record_snapshot_if_changed` (same transaction).
7. Commit once. Any failure rolls back all of it.

Rejection reasons: `DOCUMENT_UNREADABLE`, `DOCUMENT_DOES_NOT_MATCH_ENTRY`, `AMOUNT_OR_PERIOD_INCONSISTENT`,
`NOT_RELEVANT_TO_SEGMENT`, `DUPLICATE_SUBMISSION`, `INSUFFICIENT_DETAIL`, `OTHER`.

## 6. Document upload (`evidence/documents.upload_document`)

1. Entry must be own and `PENDING`; lock the entry row; ≤ 3 documents.
2. `files.validate_upload`: read bytes, reject empty, > 5 MB (413), type by **magic bytes** (`%PDF-`, PNG
   signature, JPEG `FF D8 FF`) not the client header (422); sanitise the display filename.
3. SHA-256 of plaintext; same hash on the same entry → 409; on another entry → `possible_duplicate` flag.
4. `encrypted_store.save_encrypted`: random UUID4 hex storage key, Fernet encrypt with the primary key, write to a
   temp file, `fsync`, rename, chmod 0600.
5. Insert `EvidenceDocument`, audit `DOCUMENT_UPLOADED`, commit; on DB failure the file is deleted.

Download: decrypt with MultiFernet (any configured key), verify SHA-256, stream with
`Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`,
`Content-Security-Policy: sandbox`; audit `DOCUMENT_DOWNLOADED`.

## 7. Assessment engine (`assessment/engine.py`, rules-v1.0)

Inputs are plain dataclasses (`ProfileInput`, `EvidenceInput`), so the engine has no DB access.

```text
assess(profile, evidence, as_of):
    window = [as_of - 365 days, as_of]
    in_window = non-withdrawn entries overlapping window
    verified  = in_window with status VERIFIED
    seasonal_from = from the farmer's own crop cycles if present, else calendar seasons
    confidence = _profile_confidence(...)      # 6 components → points 0..100 → LOW/MEDIUM/HIGH
    financial  = _financial_activity(verified) # money in/out by flow role, monthly or seasonal series
    repayment  = _repayment(verified)          # UNAVAILABLE or OBSERVED (descriptive)
    return AssessmentResult(confidence, financial, repayment, explanations, evidence_refs)
```

| Profile Confidence component | Max | Rule |
|---|---|---|
| Completeness | 10 | share of 6 profile fields present |
| Coverage | 30 | 7.5 per area (Income, Costs, Activity, Obligations & repayments) with ≥ 1 verified entry |
| Verification | 20 | verified ÷ (verified + pending + rejected) |
| Document support | 15 | document-supported = 1, self-declared = 0.5, over verified entries |
| Freshness | 15 | share of all 4 areas whose latest verified entry meets its freshness rule |
| Continuity | 10 | farmers: seasons ÷ 3; startups: months ÷ 12 |

Bands: LOW < 40 ≤ MEDIUM < 70 ≤ HIGH. Amounts spanning months are allocated by days. Regularity is monthly for
startups and crop-cycle based for farmers (income within a cycle or up to 120 days after). Full spec:
[assessment-spec.md](../assessment-spec.md).

**Snapshot** (`service.record_snapshot_if_changed`): compute → canonical JSON → SHA-256 `result_hash`; insert only if
it differs from the latest snapshot; audit `ASSESSMENT_SNAPSHOT_CREATED` (actor `SYSTEM`).

## 8. Audit (`audit/service.record_audit_event`)

Rejects detail keys containing `password`, `hash`, `token`, `secret`, `csrf`, `cookie`; adds the row to the
caller's session (atomic with the action). Trigger `audit_logs_append_only` raises on `UPDATE`/`DELETE`.
Actions: USER_REGISTERED, ADMIN_CREATED, CONSENT_GRANTED/DECLINED/REVOKED, PROFILE_CREATED/UPDATED,
EVIDENCE_SUBMITTED/UPDATED/WITHDRAWN/RESUBMITTED/VERIFIED/REJECTED, DOCUMENT_UPLOADED/DELETED/DOWNLOADED,
ASSESSMENT_SNAPSHOT_CREATED.

## 9. Frontend structure

```text
api/client.ts            # fetch wrapper: same-origin /api, credentials, CSRF header, 401 → onUnauthorized
context/AuthContext.tsx  # current user, onboarding state, sessionExpired
App.tsx                  # routes guarded by role and onboarding step
features/auth/           # Login, Register, ConsentCapture
features/profile/        # SegmentSelection, Farmer/Startup onboarding, BorrowerDashboard, ProfileEdit
features/evidence/       # EvidenceList, EvidenceForm (generated fields), EvidenceDetail
features/assessment/     # AssessmentPage (cards, breakdown, MonthlyFlowChart with table view, snapshots)
features/admin/          # Dashboard, ReviewQueue, EvidenceReview, Borrowers, BorrowerDetail (tabs)
components/              # evidence/*, assessment/*, layout (AppShell), ui (shadcn)
```

## 10. Configuration

| Variable | Purpose |
|---|---|
| `DATABASE_URL` / `TEST_DATABASE_URL` | PostgreSQL; tests refuse any DB not named `creditpro_test` |
| `JWT_SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES` | Session tokens |
| `COOKIE_SECURE` | `true` behind HTTPS |
| `PRIVATE_UPLOAD_DIR` | Encrypted file directory (outside any static path) |
| `DOCUMENT_ENCRYPTION_KEYS` | Comma-separated Fernet keys; first encrypts, all decrypt (generate with `python -m app.storage.generate_key`) |
| `DEMO_*_PASSWORD` | Optional fixed passwords for the synthetic seed |
| `VITE_DEV_API_PROXY_TARGET` | Frontend dev proxy target |
