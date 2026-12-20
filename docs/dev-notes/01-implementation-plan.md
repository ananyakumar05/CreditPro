# CreditPro MVP: Implementation Plan (pre-ML)

**Status:** Approved by the team on 20 December 2026, with the clarifications in section 0.
**Date:** 20 December 2026. **Target:** working, demonstrable MVP for Review 1 on 9 January 2027.
**Basis:** the audit in `00-audit-2026-12-20.md` and the decisions the team approved on 20 December 2026 (see `DEVELOPMENT_LOG.md`).

---

## 0. Clarifications approved with the plan (20 Dec 2026)

1. **Invoices vs payments.** An invoice is business activity; only actual customer payments are income. `CUSTOMER_PAYMENT` details include an optional `invoice_evidence_id` that links the payment to the borrower's own `SALES_INVOICE` entry. The link is validated on the server (same borrower, invoice category). The UI shows invoices as paid, part-paid or unpaid where links exist. Bank statement and GST summaries are never added to income or expense totals.
2. **Farmer season precedence.** Kharif, Rabi and Zaid month ranges are only the *default* assumption. When a farmer's verified `CROP_CYCLE` entries (or the season and period on seasonal entries) give actual crop-cycle dates, those dates define the farmer's seasons for freshness and regularity. The calendar default applies only where no such information exists. Regional variation (state-level sowing and harvest windows, perennial crops) is documented as a limitation.
3. **Login rate limiting.** Assessed as small and added in M0: in-memory throttling, 5 failures per IP + email and 20 per IP per 15 minutes, giving HTTP 429 + `Retry-After`. The in-memory, single-process limitation is recorded in `docs/privacy-and-security.md`. A shared store (e.g. Redis) is on the post-MVP backlog.
4. Profile Confidence and Financial Activity stay separate in every model, API, calculation and UI (section 1, rule 1).
5. Strictly pre-ML: no training, predictive models or fabricated model results.
6. Preserve Phase 1 and 2 behaviour; Alembic for every schema change.
7. Each developer owns complete modules (backend, frontend, tests); see section 12.

## 1. Scope and boundaries

**In scope:** the pre-ML data foundation. This covers:
- structured profiles and evidence
- private encrypted documents
- administrator verification
- an append-only audit log
- a transparent rule-based assessment (Profile Confidence kept separate from Financial Activity)
- reproducible assessment snapshots
- progress and explanations

**Out of scope for this phase:**
- Any ML: no training, Scikit-learn, XGBoost, Random Forest or SHAP.
- A single credit-score number.
- A "Needs more info" status.
- User deactivation.
- Account or data deletion requests.
- Virus scanning.
- A lender portal.
- Production deployment.

**Rules that apply in every layer** (database, API and UI):
1. Profile Confidence and Financial Activity have separate columns, separate response objects and separate UI cards. They are never combined into one value.
2. Missing evidence lowers *confidence* only. It is never shown as negative financial behaviour.
3. With no verified repayment evidence, repayment behaviour is `UNAVAILABLE`, not zero or negative.
4. Bill and insurance payment consistency is shown as "obligations observed", always with an affordability caveat.
5. Farmer income is measured by season, not by month. Income that arrives in lumps at harvest is expected, not penalised.
6. Every borrower-scoped query is filtered by the authenticated user's profile on the server. Another borrower's record returns **404** (not 403), so that IDs cannot be enumerated.

## 2. Process

- One feature branch per module (`feat/m1-audit`, `feat/m2-evidence`, …). A branch is merged into `main` only after:
  - backend tests pass
  - the frontend typecheck and build pass
  - the module's browser journey has been checked
- One Alembic migration per module. Each has a working `downgrade`, and an upgrade → downgrade → upgrade round trip is run on `creditpro_test`.
- Update `DEVELOPMENT_LOG.md` at the end of each module: decisions, results and open issues.
- Individual-contribution records must name whoever actually built and can explain each module.

---

## 3. Module order and dependencies

```
M0 Fixes + Phase 2 verify/commit
 └─ M1 Audit log + synthetic flag
     └─ M2 Evidence records (registry, CRUD, borrower UI)
         ├─ M3 Documents (encrypted private storage)
         │   └─ M4 Verification + admin review screens
         │       └─ M5 Assessment, progress, snapshots
         │           └─ M6 Demo seed, end-to-end verification, screenshots
         │               └─ M7 Documentation (after the app is stable)
         └─ (M5 rules engine can start as pure functions once the M2 model is fixed)
```

| # | Module | Dates (planned) | Owner (suggested) |
|---|---|---|---|
| M0 | Fixes, Phase 2 browser check, commit | 20–21 Dec | A |
| M1 | Audit log | 22 Dec | A |
| M2 | Evidence records + borrower evidence UI | 22–25 Dec | A |
| M3 | Document upload/download + encryption | 24–27 Dec | A (reassigned 20 Dec; built in A's session) |
| M4 | Verification workflow + admin screens | 27–30 Dec | A (reassigned 20 Dec; built in A's session) |
| M5 | Assessment engine, progress, snapshots + UI | 28 Dec–2 Jan | A (engine), B (progress/profile edit) |
| M6 | Demo seed, full end-to-end run, screenshots | 3–4 Jan | B, both verify |
| M7 | Documentation and Review 1 pack | 5–7 Jan | Both |
| — | Rehearsal and buffer | 8 Jan | Both |

**If we fall behind, cut these first** (marked *Should* below): the audit-log viewer UI, document delete, admin filters beyond segment and status, and the snapshot history UI. Snapshot *storage* stays.

---

## 4. M0: Fixes and Phase 2 closeout

| Item | Change |
|---|---|
| API origin | Add a Vite dev proxy (`/api` → `http://localhost:8000`). The API client defaults to a relative base URL, so the browser sees one origin and cookies work whether the app is opened on `localhost` or `127.0.0.1`. `VITE_API_BASE_URL` stays as an override. |
| Consent restriction | `PUT /borrowers/me` requires active core consent. The 403 detail explains why and how to restore consent. |
| Expired session | The API client emits an `unauthorized` event on any 401 (except the initial `/me` probe). `AuthContext` clears the session and redirects to `/login?expired=1`, and the login page shows "Your session expired; please sign in again." |
| Verify | Browser run of register → consent → both onboarding flows → dashboard → logout → admin login → admin dashboard → borrower denied admin route. |
| Commit | Review the diff, then commit `feat: implement authentication and borrower onboarding`. |

**Tests:** consent-withdrawn profile update returns 403; the existing 19 still pass.

---

## 5. Database changes (Alembic)

### M1: `audit_logs` (+ `users.is_synthetic`)

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| occurred_at | timestamptz, default now() | indexed |
| actor_user_id | UUID FK users ON DELETE SET NULL, nullable | null for system actions |
| actor_role | varchar(20) | role at the time of the action |
| action | varchar(60) | e.g. `CONSENT_GRANTED`, `EVIDENCE_SUBMITTED`, `EVIDENCE_VERIFIED`, `DOCUMENT_DOWNLOADED`, `ADMIN_CREATED` |
| entity_type | varchar(40) | `consent_record`, `evidence_record`, `evidence_document`, `user`, `borrower_profile` |
| entity_id | UUID nullable | |
| subject_user_id | UUID FK users ON DELETE SET NULL, nullable, indexed | the borrower affected |
| details | JSONB | non-sensitive metadata only: no passwords, document contents or full amounts lists |

- **Append-only:** a PostgreSQL trigger rejects `UPDATE` and `DELETE` on `audit_logs`, and the app exposes only `record_audit_event(...)`.
- Audit rows are written in the **same transaction** as the action they record.
- **`users.is_synthetic`** (boolean, default false) marks demo accounts. Any future ML dataset must exclude these rows.

**Actions logged:**
- consent granted, declined and revoked
- profile created and updated
- evidence submitted, edited, withdrawn and resubmitted
- document uploaded, deleted and downloaded (by owner or admin)
- evidence verified and rejected
- admin created
- assessment snapshot created

### M2: `evidence_records`

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| borrower_profile_id | UUID FK borrower_profiles ON DELETE CASCADE | indexed |
| submitted_by_user_id | UUID FK users | |
| category | varchar(60) | code from the category registry; **no DB enum**, so new categories need no migration |
| details_schema_version | smallint | version of that category's details schema (for reproducibility and future ML) |
| title | varchar(200) | |
| description | text, nullable | |
| period_start / period_end | date | `CHECK (period_end >= period_start)` |
| amount | numeric(14,2), nullable | `CHECK (amount IS NULL OR amount >= 0)` |
| currency | char(3) default `'INR'` | |
| flow_role | varchar(20) | copied from the registry at submission: `CASH_INFLOW`, `CASH_OUTFLOW`, `OBLIGATION`, `REPAYMENT`, `ACTIVITY`, `SUMMARY` |
| details | JSONB, default `{}` | category-specific; validated by Pydantic in the application layer |
| status | varchar(20) | `CHECK IN ('PENDING','VERIFIED','REJECTED','WITHDRAWN')`, default PENDING |
| resubmission_of_id | UUID FK evidence_records, nullable | links a resubmission to the rejected original; unique (one resubmission per rejected entry) |
| submitted_at, status_changed_at | timestamptz | |
| created_at, updated_at | timestamptz | |

Indexes: `(borrower_profile_id, status)`, `(status, submitted_at)` (for the review queue), and `(borrower_profile_id, category, period_end)`.

### M3: `evidence_documents`

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| evidence_id | UUID FK evidence_records ON DELETE RESTRICT | indexed |
| uploaded_by_user_id | UUID FK users | |
| original_filename | varchar(255) | sanitised; display only, never used as a path |
| content_type | varchar(50) | taken from the detected signature, not the client header |
| size_bytes | integer | `CHECK (size_bytes > 0 AND size_bytes <= 5242880)` |
| sha256 | char(64) | of the plaintext; used for duplicate warnings and integrity checks |
| storage_key | varchar(80) UNIQUE | random UUID; the file is stored at `PRIVATE_UPLOAD_DIR/<storage_key>.enc` |
| encryption_scheme | varchar(20) | `FERNET_V1` |
| uploaded_at | timestamptz | |

### M4: `evidence_reviews`

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| evidence_id | UUID FK evidence_records, **UNIQUE** | one final decision per entry, because decided entries are locked |
| reviewer_user_id | UUID FK users | |
| decision | varchar(20) | `CHECK IN ('VERIFIED','REJECTED')` |
| reason_code | varchar(40), nullable | required when REJECTED (`CHECK`) |
| note | text, nullable | required and non-empty when REJECTED (`CHECK`) |
| evidence_basis | varchar(20) | `DOCUMENT_SUPPORTED` or `SELF_DECLARED`, frozen at decision time |
| decided_at | timestamptz | |

**Rejection reason codes:**
- `DOCUMENT_UNREADABLE`
- `DOCUMENT_DOES_NOT_MATCH_ENTRY`
- `AMOUNT_OR_PERIOD_INCONSISTENT`
- `NOT_RELEVANT_TO_SEGMENT`
- `DUPLICATE_SUBMISSION`
- `INSUFFICIENT_DETAIL`
- `OTHER`

### M5: `assessment_snapshots`

| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| borrower_profile_id | UUID FK, indexed | |
| calculation_version | varchar(20) | e.g. `rules-v1.0` |
| rules_config_hash | char(64) | hash of the freshness/threshold configuration used |
| window_start / window_end | date | |
| profile_confidence_band | varchar(10) | `CHECK IN ('LOW','MEDIUM','HIGH')` |
| profile_confidence_points | smallint | 0–100, *internal breakdown total for confidence only*; never shown as a credit score |
| profile_confidence_breakdown | JSONB | components, points, reasons |
| financial_activity_status | varchar(20) | `AVAILABLE` or `INSUFFICIENT_VERIFIED_EVIDENCE` |
| financial_activity | JSONB | inflows, outflows, surplus, regularity, period series, obligations |
| repayment_status | varchar(20) | `UNAVAILABLE` or `OBSERVED` |
| explanations | JSONB | plain-language list, each tied to a component |
| evidence_refs | JSONB | `[{id, category, status, basis}]` used in the calculation |
| result_hash | char(64) | hash of the canonical result; **a new row is written only if it differs from the latest snapshot's hash** |
| trigger | varchar(30) | `VERIFICATION_DECISION` |
| trigger_review_id | UUID FK evidence_reviews, nullable | |
| created_at | timestamptz | |

**Future-ML readiness (no ML built now):**
- The schema keeps the evidence that was used, the details schema version, the calculation version, the review labels and consent history, plus the `is_synthetic` exclusion flag.
- A future ML module would read from these tables through its own module and need its own consent type. It would not change the rules engine.
- Admin verification decisions are *evidence-quality labels*, not credit-outcome labels. A real target variable must be defined in the future ML phase.

---

## 6. Evidence category registry (code, not DB)

`app/modules/evidence/categories.py` holds one entry per category:
- code, label and help text
- applicable segments
- `flow_role`
- confidence group
- a Pydantic details model and its version
- whether `amount` is required
- a freshness rule key

New categories or segments are added in this one file. The API serves a field spec generated from the registry, so the frontend renders forms from it instead of hardcoding 21 forms.

**Freshness rules** live in a separate file, `app/modules/assessment/rules_config.py`. They are versioned and hashed into each snapshot.

Abbreviations in the tables below: Act = activity, Rep = repayment, Recur = recurring obligation, Obl = obligation, Sum = summary.

**Farmer**

| Code | Flow role | Group | Key details | Freshness |
|---|---|---|---|---|
| CROP_CYCLE | ACTIVITY | Activity | crop, season (Kharif/Rabi/Zaid), area band, outcome | SEASONAL |
| INPUT_PURCHASE | CASH_OUTFLOW | Costs | input type (seed/fertiliser/pesticide/feed/other), season | SEASONAL |
| EQUIPMENT_EXPENSE | CASH_OUTFLOW | Costs | purchase/maintenance/rental, item | 365 days |
| FARM_OPERATING_EXPENSE | CASH_OUTFLOW | Costs | labour/transport/storage/other, season | SEASONAL |
| PRODUCE_SALE | CASH_INFLOW | Income | crop, quantity + unit, buyer channel, season | SEASONAL |
| OTHER_FARM_INCOME | CASH_INFLOW | Income | source (dairy/poultry/scheme/other) | 180 days |

**Startup**

| Code | Flow role | Group | Key details | Freshness |
|---|---|---|---|---|
| SALES_INVOICE | ACTIVITY | Activity | invoice count, customer type | 90 days |
| CUSTOMER_PAYMENT | CASH_INFLOW | Income | payment mode, customer type, optional `invoice_evidence_id` | 90 days |
| OTHER_BUSINESS_INCOME | CASH_INFLOW | Income | source | 180 days |
| OPERATING_EXPENSE | CASH_OUTFLOW | Costs | type (rent/inventory/marketing/other) | 90 days |
| PAYROLL_SUMMARY | CASH_OUTFLOW | Costs | headcount band | 90 days |
| RECURRING_BILL | OBLIGATION | Recurring | bill type, frequency | 90 days |
| GST_FILING_SUMMARY | SUMMARY | Activity | return type, filing period, declared turnover | 120 days |

**Both segments**

| Code | Flow role | Group | Key details | Freshness |
|---|---|---|---|---|
| UTILITY_BILL | OBLIGATION | Recurring | utility type, billing period | 90 days |
| INSURANCE_PAYMENT | OBLIGATION | Recurring | insurance type (crop/health/asset/business), frequency | 365 days |
| OTHER_RECURRING_EXPENSE | OBLIGATION | Recurring | description, frequency | 90 days |
| LOAN_REPAYMENT | REPAYMENT | Recurring | lender type, due date, paid date, amount due | 90 days (startup) / SEASONAL (farmer) |
| BANK_STATEMENT_SUMMARY | SUMMARY | Corroboration | total credits, total debits, months covered | 90 days (startup) / 180 days (farmer) |

**Avoiding double counting:**
- Invoices (`ACTIVITY`) show business activity, but only `CUSTOMER_PAYMENT` counts as cash inflow.
- Bank statement and GST summaries (`SUMMARY`) corroborate the profile and raise confidence. They are never added to the inflow or outflow totals.

**The SEASONAL rule:** a record is fresh if its period overlaps the current or the previous agricultural season. The farmer's own verified crop-cycle dates define the seasons where available (clarification 2). Otherwise the configurable defaults apply: Kharif Jun–Oct, Rabi Nov–Mar, Zaid Mar–Jun, an approximation that varies by state. This is documented as an assumption.

---

## 7. Assessment rules v1 (to be approved before M5)

Assessment window: the last 12 months, ending today.

### Profile Confidence (LOW < 40 ≤ MEDIUM < 70 ≤ HIGH)

| Component | Max | Rule |
|---|---|---|
| Profile completeness | 10 | required profile fields present |
| Evidence coverage | 30 | 4 segment groups (Income, Costs, Activity, Recurring), 7.5 points each for ≥1 verified record in the window |
| Verification quality | 20 | verified ÷ (verified + rejected + pending) in the window; withdrawn entries are ignored |
| Document support | 15 | document-supported verified ÷ all verified; self-declared verified entries count half |
| Freshness | 15 | share of covered groups whose latest verified record meets its category's freshness rule |
| Continuity | 10 | Farmers: distinct seasons with verified evidence ÷ 3. Startups: distinct months with verified evidence ÷ 12. |

A component with no data scores 0 for *confidence* and explains what to add. It never affects Financial Activity.

### Financial Activity (VERIFIED only; no band, no score)

- **Total cash inflows and outflows:** the sum of `CASH_INFLOW` and `CASH_OUTFLOW` amounts. An entry that spans several months is spread evenly across them for the period series.
- **Net surplus** = inflows − outflows, shown with its caveat.
- **No verified inflows:** the status is `INSUFFICIENT_VERIFIED_EVIDENCE` and the totals show "not enough verified evidence", not ₹0 or a deficit.
- **Regularity (descriptive label):**
  - Startups: months with inflow ÷ 12, plus the spread (coefficient of variation) of monthly inflows. Labels are `REGULAR`, `VARIABLE`, `IRREGULAR` or `INSUFFICIENT_DATA`.
  - Farmers: seasons with verified sales out of seasons with a recorded crop cycle. The explanation says that harvest-concentrated income is expected.
- **Obligations observed:** the count of months with verified bill or insurance payments, with the caveat that payment consistency does not by itself show affordability.
- **Repayment:**
  - No verified `LOAN_REPAYMENT`: `UNAVAILABLE`, with the explanation "no repayment history; this is not treated as negative".
  - Otherwise `OBSERVED`, with a descriptive count of payments made on or before the due date. There is no penalty score.

All outputs carry this fixed label: *"Experimental rule-based assessment (rules-v1.0). Not statistically validated. CreditPro is not a lender."*

### Snapshots

- After every verify or reject decision, the server recomputes and writes a snapshot only if `result_hash` changed.
- `GET /assessment/me` always computes live. The UI shows the live result plus a dated snapshot history, and explains that time passing can change freshness between snapshots.

### Withdrawn core consent

- The borrower cannot create, edit or resubmit evidence, upload documents or run a live assessment. The UI shows a banner explaining why and how to restore consent.
- Existing records and history are kept.
- Admins see "Review paused: borrower consent withdrawn" in the queue and cannot decide on that borrower's entries. This stops processing without consent.

---

## 8. API endpoints

All mutations require CSRF. "Consent" means active core consent is required.

### Borrower (`BORROWER` role, owner-scoped)

| Method | Path | Purpose | Module |
|---|---|---|---|
| PUT | `/api/v1/borrowers/me` | edit profile (segment immutable), consent | M0 |
| GET | `/api/v1/evidence/categories` | categories and field specs for my segment | M2 |
| GET | `/api/v1/evidence?status=&category=` | my evidence list | M2 |
| POST | `/api/v1/evidence` | create entry, consent | M2 |
| GET | `/api/v1/evidence/{id}` | detail: documents, review outcome, resubmission links | M2 |
| PUT | `/api/v1/evidence/{id}` | edit (PENDING only), consent | M2 |
| POST | `/api/v1/evidence/{id}/withdraw` | withdraw (PENDING only) | M2 |
| POST | `/api/v1/evidence/{id}/resubmit` | new PENDING entry from a REJECTED one, consent | M4 |
| POST | `/api/v1/evidence/{id}/documents` | multipart upload (PENDING only, ≤3), consent | M3 |
| DELETE | `/api/v1/evidence/{id}/documents/{doc_id}` | remove (PENDING only), *Should* | M3 |
| GET | `/api/v1/evidence/{id}/documents/{doc_id}/download` | decrypt and stream, audited | M3 |
| GET | `/api/v1/borrowers/me/progress` | checklist, group coverage, pending counts, next steps | M5 |
| GET | `/api/v1/assessment/me` | live assessment, consent | M5 |
| GET | `/api/v1/assessment/me/snapshots` and `/{id}` | snapshot history | M5 |

### Admin (`ADMIN` role)

| Method | Path | Purpose | Module |
|---|---|---|---|
| GET | `/api/v1/admin/overview` | extended with pending/verified/rejected counts | M4 |
| GET | `/api/v1/admin/review-queue?segment=&category=&page=` | PENDING, oldest first | M4 |
| GET | `/api/v1/admin/borrowers?search=&segment=&has_pending=&page=` | searchable list | M4 |
| GET | `/api/v1/admin/borrowers/{profile_id}` | profile, consent state, evidence counts | M4 |
| GET | `/api/v1/admin/borrowers/{profile_id}/evidence` | that borrower's evidence | M4 |
| GET | `/api/v1/admin/evidence/{id}` | detail for review | M4 |
| GET | `/api/v1/admin/evidence/{id}/documents/{doc_id}/download` | audited download | M3 |
| POST | `/api/v1/admin/evidence/{id}/verify` | `{note?}` | M4 |
| POST | `/api/v1/admin/evidence/{id}/reject` | `{reason_code, note}` | M4 |
| GET | `/api/v1/admin/borrowers/{profile_id}/assessment` | live result + snapshots | M5 |
| GET | `/api/v1/admin/audit-logs?subject_user_id=&action=&page=` | read-only, *Should* | M1 |

### Document handling (M3)

- The upload is read in chunks and aborted past 5 MB.
- The file signature is checked: `%PDF-`, `\x89PNG\r\n\x1a\n` or `\xFF\xD8\xFF`. The detected type must match the extension.
- The filename is sanitised. The file is encrypted with `MultiFernet` using `DOCUMENT_ENCRYPTION_KEYS` from `.env` (comma-separated; the first key encrypts, all keys decrypt, which allows rotating to a new key).
- The encrypted file is written atomically (temp file + rename), then the DB row is committed. If the DB step fails, the file is cleaned up.
- **Missing or invalid key:** uploads and downloads return 503 "Document storage is not configured" and the error is logged. The app still starts, and other features keep working.
- **Downloads:** `Content-Disposition: attachment`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`.
- **Documented limitations:** no automatic re-encryption on key rotation, no HSM or KMS, and keys live in a local `.env`.

---

## 9. Frontend screens

The shared layer gets:
- AppShell navigation (borrower: Dashboard, Evidence, Assessment, Profile; admin: Overview, Review Queue, Borrowers)
- status badges (Pending/Verified/Rejected/Withdrawn)
- basis badges (Self-declared/Document-supported)
- a consent-restriction banner
- a dynamic evidence form renderer driven by the category field spec

| ID | Route | Screen | Module |
|---|---|---|---|
| B1 | `/dashboard` | reworked: profile summary, progress card, assessment summary (two cards), recent evidence, consent banner | M5 |
| B2 | `/profile` | view and edit profile; segment shown read-only | M0/M5 |
| B3 | `/evidence` | list with status/category filters and badges | M2 |
| B4 | `/evidence/new` | pick a category → dynamic form → save → attach up to 3 documents | M2/M3 |
| B5 | `/evidence/:id` | detail; edit/withdraw if pending; rejection reason + resubmit if rejected; documents; resubmission chain | M2–M4 |
| B6 | `/assessment` | Profile Confidence card and Financial Activity card side by side, breakdowns, explanations, experimental label, snapshot history | M5 |
| A1 | `/admin` | extended overview + queue preview; existing user list and admin provisioning kept | M4 |
| A2 | `/admin/reviews` | review queue, oldest first, segment/category filters | M4 |
| A3 | `/admin/borrowers` | search + segment and pending filters | M4 |
| A4 | `/admin/borrowers/:id` | tabs: Profile, Evidence, Assessment, Activity (audit, *Should*) | M4/M5 |
| A5 | `/admin/evidence/:id` | entry details, document downloads, verify form / reject form (reason code + note) | M4 |

---

## 10. Test requirements (backend pytest; frontend typecheck and build; browser journey per module)

| Module | Required automated tests |
|---|---|
| M0 | profile update blocked without consent; existing suite green |
| M1 | an audit row is written for each listed action in the same transaction; DB trigger rejects UPDATE/DELETE; no sensitive values in `details`; migration round trip |
| M2 | create/list/get/edit/withdraw happy paths; a category from the other segment is rejected; invalid details rejected (per-category schema); `period_end < period_start` rejected; edits blocked once not PENDING; **borrower B gets 404 on borrower A's evidence**; admin calling borrower routes gets 403; blocked without consent; CSRF required |
| M3 | PDF/PNG/JPG accepted; a renamed `.exe`/`.txt` or a signature/extension mismatch rejected; >5 MB rejected; 4th file rejected; file on disk is encrypted (not plaintext) and decrypts to the original sha256; owner and admin can download, another borrower gets 404; download writes an audit row; missing key gives 503 with a clear message; upload blocked on a non-PENDING entry |
| M4 | queue is oldest first and only PENDING; verify and reject transitions; reject without reason code or note gives 422; second decision gives 409; resubmit only from REJECTED, links the original and only once; decision blocked when borrower consent is withdrawn; borrower cannot call admin routes; review freezes `evidence_basis` |
| M5 | **rules engine unit tests (pure functions):** first-time borrower gives repayment `UNAVAILABLE` and Financial Activity `INSUFFICIENT_VERIFIED_EVIDENCE`, not negative; missing groups lower only confidence; pending and rejected entries never change financial totals; invoices and summaries not added to inflows; farmer harvest-only income is not "irregular" when it matches the crop-cycle seasons; startup monthly regularity labels; self-declared verified entries count half for document support; band thresholds at 39/40/69/70. **Snapshots:** created on a decision that changes the result, not duplicated when unchanged, store version, config hash and evidence refs. **API:** live assessment blocked without consent; admin can read any borrower's assessment, a borrower only their own |
| M6 | seed script is idempotent and marks `is_synthetic`; a full scripted API journey (register → … → verify → assessment) passes |

---

## 11. Demo data (M6)

- `python -m app.db.seed_demo` creates one admin, one farmer and one startup with `is_synthetic=true` and names prefixed `[SYNTHETIC]`. It adds evidence in mixed states plus generated sample PDFs/PNGs that are clearly watermarked "SYNTHETIC SAMPLE".
- Passwords come from `DEMO_*_PASSWORD` env vars, or are randomly generated and written to the git-ignored `backend/.demo-credentials`. They are never committed.
- Demo data is never described as real or as training data.

## 12. Suggested division of work

> **Ownership change (20 Dec 2026):** at the team's request, M3, M4 and the remaining modules (M5–M7) were
> reassigned to Developer A and built in Developer A's session under A's name.
> Developer B's remaining share (M4 or replacement modules) is still to be agreed and recorded here; the
> contribution records must reflect who actually built and can explain each module.

Each developer owns complete vertical slices (backend + UI + tests), so each can explain and defend their own work individually at review.

| Developer A (you) | Developer B (Pronoy) |
|---|---|
| M0 fixes and Phase 2 commit | M3 documents: storage, encryption, signature checks, download auditing |
| M1 audit log | M4 verification workflow + all admin screens (A1–A5) |
| M2 evidence registry, API, borrower evidence UI (B3–B5) | M5 progress endpoint, profile edit (B2), dashboard rework (B1) |
| M5 rules engine, snapshots, assessment UI (B6) | M6 demo seed |
| Shared: code review of each other's branch before merge; end-to-end run; screenshots; M7 docs (A: architecture/HLD/LLD/diagrams; B: functional spec/test cases/sprint docs) | |

Handoffs:
- M2's model and category registry must be merged before M3 and M4 start (target: end of 24 Dec).
- The rules-engine input contract is fixed alongside M2, so that the M5 engine work can run in parallel with M3 and M4.
