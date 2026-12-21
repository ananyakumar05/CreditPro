# CreditPro Development Log

Running record of decisions and progress. Newest entries at the bottom.

## 2026-12-20: Audit and requirements decisions

**Audit:** see `00-audit-2026-12-20.md`. 19 backend tests pass; typecheck and build pass; dev DB at head;
browser journeys not yet verified; Phase 2 uncommitted.

**Approved decisions (team, 20 Dec):**
- Process:
  - Fix the API origin cookie issue, add the consent restriction on profile edits, and handle expired sessions.
  - Browser-verify and commit Phase 2.
  - One branch per module; merge to `main` only after tests and verification pass.
- Synthetic demo accounts (farmer, startup, admin): clearly labelled; credentials never committed.
- Evidence:
  - One shared table with common fields plus JSONB details, validated in the app.
  - The category set is extensible, with the additions for equipment, farm operating costs, customer payments, other business income, insurance and other recurring expenses.
  - Documents are optional; self-declared and document-supported entries are distinguished.
  - Pending entries are editable and withdrawable; decided entries are locked; resubmissions link to the original.
- Documents:
  - PDF, JPG or PNG, at most 5 MB, 3 per entry.
  - The real file signature is checked; files are stored under random names; only the owner and admins can access them; downloads are audited.
  - Fernet encryption at rest, with the key kept only in a local `.env`.
- Verification:
  - Statuses are Pending, Verified, Rejected and Withdrawn ("Needs more info" deferred).
  - A rejection needs a reason code and an explanation.
  - Any single admin may review.
  - Append-only audit log.
- Admin: review queue (oldest first), searchable borrower list, borrower detail page. No user deactivation.
- Assessment:
  - Profile Confidence (Low/Medium/High) is kept separate from Financial Activity (inflows, outflows, surplus, regularity).
  - Only verified evidence counts financially.
  - 12-month window; freshness configurable per category and segment; seasonal rules for farmers; 90 days for startup recurring evidence.
  - Snapshots on verification decisions, de-duplicated.
  - No credit-score number.
- Borrower: profile editing; segment cannot change. Withdrawn core consent blocks new evidence and assessments but keeps history.
- **Pre-ML phase:** no ML training, models or SHAP. Design the data so a future, separately consented ML phase can use it without a rewrite.

**Plan:** `01-implementation-plan.md` drafted for team review. Implementation not started.

## 2026-12-20: Plan approved; M0 (fixes + Phase 2 closeout)

**Plan approved** with clarifications (invoice–payment linking, farmer crop-cycle precedence over default
seasons, login rate limiting assessed as small). See section 0 of `01-implementation-plan.md`.

**Changes (branch `feat/m0-phase2-closeout`):**
- API origin: Vite dev/preview proxy for `/api`; the API client now defaults to same-origin. Cookies work on both
  `localhost:5173` and `127.0.0.1:5173`.
- Consent: `PUT /borrowers/me` requires active core consent (shared message). The dashboard now has a
  "Restore Core Consent" button (this was missing: after withdrawal there was no way back), a confirmation
  before withdrawing, and a notice explaining the restrictions.
- Expired session: the API client emits an event on 401 (except login/register/logout). `AuthContext` clears
  the session, the route guards redirect to `/login`, and the login page shows "Your session has expired".
- Login throttling: `app/core/rate_limit.py`, 5 failures per IP + email and 20 per IP per 15 minutes, giving
  429 + Retry-After.
- New tests: profile update blocked after withdrawal (and allowed after regrant); throttling; counter reset.

**Verification:**
- pytest: 22 passed (1 harmless httpx deprecation warning).
- tsc and build: pass.
- Alembic downgrade base → upgrade head → downgrade -1 → upgrade head on `creditpro_test`: OK.
- Browser (in-app browser, real servers, synthetic accounts `m0.*@example.com`):
  - Registration: client-side password rules; the server rejects a reserved `.test` email domain with a message.
  - Consent: the submit button is disabled until core consent is ticked; optional sharing can be declined or granted.
  - Farmer onboarding (on 127.0.0.1) and startup onboarding (on localhost) reach the dashboard with persisted data.
  - Session persists across reload.
  - Withdraw core consent: warning shown; real PUT returns 403; restore works; history shows 3 events.
  - Borrower opening `/admin` is redirected; admin API returns 403.
  - Expired session (simulated by restarting the backend with a different signing key): redirect to login with
    the notice.
  - Logout clears cookies (`/me` returns 401).
  - Wrong password gives "Invalid email or password"; the 6th attempt gives the 429 message.
  - Admin login reaches the console with real counts; provisioning another admin works.
  - Admin opening `/dashboard` is redirected; borrower API returns 403 for admin; an admin POST without CSRF
    returns 403.
  - Signed-out visit to `/admin` goes to `/login` with no false "expired" notice.

**Observed but not fixed in M0 (cosmetic, for the B1 dashboard rework):** profile attribute values are shown with
a generic formatter, e.g. "Fpo Cooperative", "Small 1 2 Ha", "3 10", "B2b". Use the onboarding form labels instead.

**Notes and limitations:**
- Migration `6c2b04635f48` adds a NOT NULL `password_hash` with no default; it only applies cleanly to a DB with no
  pre-existing users (fine for fresh setups).
- The desktop preview launcher cannot read `~/Downloads` (macOS privacy permission), so dev servers were run from
  the shell.
- Synthetic local test credentials are kept in the git-ignored `backend/.demo-credentials`.

**M0 commit:** `e5ed45c` (fast-forwarded into `main`).

## 2026-12-20: M1 (audit log + synthetic flag)

**Changes (branch `feat/m1-audit`, migration `6c8c77d1a52e`):**
- `audit_logs` table with an append-only trigger (UPDATE/DELETE raise). Actor and subject IDs are not FKs, so
  audit history survives account deletion and never blocks it.
- `users.is_synthetic` (default false). It is exposed in user summaries and shown as a "Synthetic" badge in the
  admin accounts table. The four `m0.*@example.com` dev test accounts were flagged in `creditpro_dev`.
- `app/modules/audit/service.py: record_audit_event` adds a row to the caller's session without committing.
  It is called before each action's own commit, so the action and its audit row are atomic. Sensitive detail
  keys are rejected.
- Wired into: registration (`USER_REGISTERED`), admin API and CLI bootstrap (`ADMIN_CREATED`; the CLI is
  recorded as `SYSTEM`), consent grant, decline and revoke, and profile create and update. Updates record
  changed field *names* only; no-op updates and repeated grants of an already active consent are not audited.
- `GET /api/v1/admin/audit-logs` (admin only): filters, pagination, newest first, actor and subject emails.
  The audit viewer UI is deferred to the M4 borrower-detail "Activity" tab (Should).

**Decision:** audit actions are a code enum. New modules (evidence, documents, reviews, snapshots) add theirs.

**Verification:**
- pytest: 30 passed. The 8 new tests cover each audited action, details without sensitive values, the trigger
  rejecting UPDATE/DELETE, atomicity (a failing audit write rolls back the consent change), sensitive-key
  rejection, endpoint RBAC, filters, pagination and validation, and the synthetic default.
- Migration round trip on `creditpro_test` OK; `creditpro_dev` upgraded to `6c8c77d1a52e`.
- tsc and build pass.
- Browser: a synthetic startup borrower withdrew optional sharing in the UI. The borrower gets 403 on the audit
  endpoint. The admin sees a `CONSENT_REVOKED` row with correct actor and subject, role BORROWER, and details
  limited to consent type and version. The admin accounts table shows Synthetic badges on the four test accounts.

**Limitation:** a DB owner or superuser can still TRUNCATE or drop the table. Production needs a separate
non-owner application role.

**M1 commit:** `192bc8f` (fast-forwarded into `main`).

## 2026-12-20: M2 (evidence records and borrower evidence screens)

**Changes (branch `feat/m2-evidence`, migration `3770ff763e4a`):**
- Category registry `app/modules/evidence/categories.py` with 18 categories: farmer 6, startup 7, both 5. Each has
  a versioned Pydantic details model, a flow role, a confidence group and an amount rule. Field specs for the
  frontend forms are generated from the models.
- `evidence_records` table. The category is plain text (no enum); the flow role and details version are frozen
  at submission.
- Service and API: categories, list (with filters), create, detail, edit (pending only), withdraw (pending
  only). Each change is audited in the same transaction (`EVIDENCE_SUBMITTED`, `EVIDENCE_UPDATED` with field
  names only, `EVIDENCE_WITHDRAWN`).
- Invoice–payment linking (clarification 1): `CUSTOMER_PAYMENT.details.invoice_evidence_id` is validated on the
  server (own `SALES_INVOICE`, pending or verified). The invoice detail shows linked payments and coverage
  (none, part or full).
- Frontend:
  - Header navigation (Dashboard, Evidence).
  - `/evidence` list with status and category filters.
  - `/evidence/new`: grouped category picker, then a dynamic form.
  - `/evidence/:id` detail with status and basis explanations.
  - `/evidence/:id/edit`.
  - Withdraw with confirmation.
  - Consent-restriction banner.
  - The dashboard Evidence card is now live, linking to the list and the form.
  - The footer now says "Pre-ML MVP · Rule-based, not a validated credit score".

**Decisions made while building:**
- The category is fixed on edit; to change it, withdraw the entry and add a new one.
- Withdraw is allowed without consent, because it reduces processing. Reading is allowed without consent.
  Create and edit require consent.
- Period rules:
  - The start may not be in the future, and the start year must be 2000 or later.
  - The end may not be in the future. The exception is crop cycles: an expected harvest date up to one year
    ahead is allowed.
  - One entry covers at most 12 months.
- Amount: required and above 0 for most categories. It is optional for crop cycles and for GST and bank
  statement summaries (these are never summed).
- Invoice coverage counts linked pending and verified payments. It is display only, and is labelled as such.
- In the list response, `linked_invoice` and `invoice_payments` are filled only on the detail endpoint, to avoid
  N+1 queries.
- `evidence_basis` is computed from the document count, which is 0 until M3, so every entry is currently
  self-declared.

**Verification:**
- pytest: 41 passed. The 11 new tests cover:
  - categories by segment, including the field specs
  - create with its audit row
  - details, category and amount validation
  - period rules, including a crop cycle with a future end
  - list filters and ordering
  - edit and withdraw only while pending, with VERIFIED and REJECTED locked
  - another borrower's entries return 404
  - role, profile, CSRF and authentication requirements
  - consent restrictions
  - invoice linking and coverage, plus rejected links
  - summary categories with no amount
- Migration round trip on `creditpro_test` OK; `creditpro_dev` upgraded. tsc and build pass.
- Browser (synthetic accounts):
  - Farmer: added a produce sale through the dynamic form; the detail page shows option labels and ₹ formatting.
  - Edit: the browser blocks an end date before the start; the server's "at most 12 months" message is shown in
    the form; a valid edit saved.
  - A crop cycle with a future expected harvest saved, then was withdrawn (with confirmation). It is locked
    afterwards with no edit button.
  - The list shows both entries; the status filter works.
  - Startup: an invoice of ₹1,00,000, then a ₹40,000 payment linked through the dropdown. The invoice shows
    "Partly paid", and the payment shows the linked invoice.
  - With core consent withdrawn, the banner is shown and "Add evidence" is disabled. Consent was then restored.
- Fixed during the browser check: long flow-role badges squashed the category card titles (short labels now),
  and badges wrapped in narrow table cells (`whitespace-nowrap`).

**M2 commit:** `4286cc3` (fast-forwarded into `main`; `main` pushed to GitHub on 20 Dec).

## 2026-12-20: M3 (encrypted document upload and download)

**Ownership:** M3 was reassigned from Developer B (Pronoy) to Developer A on 20 Dec at the team's request and
built in Developer A's session under Developer A's name. Developer B's remaining modules are to be agreed and
recorded in plan section 12.

**Changes (branch `feat/m3-documents`, migration `ed9e26cccc29`, new dependency `cryptography`):**
- `app/storage/encrypted_store.py`:
  - Fernet/`MultiFernet` encryption (first key encrypts, all keys decrypt).
  - Atomic temp-file-and-rename writes, 0600 file permissions, random names.
  - Storage keys are validated so they can't be used to reach other paths.
  - `python -m app.storage.generate_key` prints a new key.
- `app/modules/evidence/files.py`: signature detection (`%PDF-`, PNG and JPEG magic bytes), the extension must
  match the detected type, filenames are sanitised (path parts stripped), and empty or oversized files are
  rejected.
- `evidence_documents` table and the upload, delete and download service:
  - Upload works only on pending entries and needs consent.
  - Limit of 3 per entry, enforced under a row lock.
  - Refused if the same file is already on this entry; flagged as a possible duplicate if it is on another of
    the borrower's entries.
  - If the database write fails, the encrypted file is removed.
  - Downloads are checked against the stored SHA-256 and sent as attachments with `nosniff`, `no-store` and a
    sandbox CSP.
  - Every upload, delete and download is audited, without file names.
- Admin download route `/api/v1/admin/evidence/{id}/documents/{doc}/download`. It returns "Review paused" (403)
  while the borrower's core consent is withdrawn. The review queue and decisions are still M4.
- Evidence responses now carry the real `document_count` and `evidence_basis` (document-supported or
  self-declared), plus `documents[]` on the detail endpoint. The list counts documents in one batch query.
- Frontend: a supporting-documents card on the evidence detail page (attach, download, remove while pending,
  client-side type and size checks, duplicate notice, consent-aware).
- A local key was generated into the git-ignored `backend/.env` (it was not printed or committed).
  `.env.example` documents the setting.

**Verification:**
- pytest: 52 passed. The 11 new tests cover:
  - PDF, PNG and JPG accepted; the entry becomes document-supported
  - the stored file is a Fernet token with no plaintext, and decrypts to the original
  - path parts are stripped from file names
  - rejected: an `.exe`, a fake PDF, a PNG named `.pdf`, an empty file, no extension, an oversized file (413)
  - the 3-file limit; duplicates on the same entry and on other entries
  - CSRF, consent, locked-entry and other-borrower rules
  - downloads by owner and admin are audited, with no file names in the audit
  - admin download is paused without consent
  - 503 without a key or with an invalid key; 500 with the wrong key
  - key rotation still reads old files
  - delete only while pending, and the file is removed
  - no orphaned file when the database write fails
- Migration round trip on `creditpro_test` OK; `creditpro_dev` upgraded. tsc and build pass.
- Browser (synthetic startup account, synthetic sample files):
  - A text file named `.pdf` was rejected with a message.
  - A synthetic PDF and PNG uploaded (2/3); the badge became document-supported.
  - Download returned the original 616 bytes with attachment, nosniff and no-store headers.
  - On disk: two `.enc` files starting `gAAAAA`, no plaintext, permissions 600, not tracked by git.
  - The farmer account got 404 (borrower route) and 403 (admin route).
  - The admin downloaded successfully; the audit shows uploads and downloads by role, with no file names.
  - Removing the PNG through the UI (with confirmation) deleted its file from disk.

**Limitations:**
- No virus scanning.
- No automatic re-encryption on key rotation.
- Keys live in the local `.env` (no KMS).
- The upload size is enforced after the multipart body is parsed (a declared Content-Length is also checked).
  Very large uploads are still received before being rejected.

**M3 commit:** `c0e6827` (pushed to GitHub).

## 2026-12-20: M4 (verification workflow and admin screens)

**Ownership:** at the team's request ("finish all the work"), M4 and the remaining modules (M5–M7) are built in
Developer A's session under Developer A's name. The plan's ownership table and its section 12 note record this.

**Changes (branch `feat/m4-verification`, migration `d6a7074ccf50`):**
- `evidence_reviews` table: one final decision per entry. Database checks enforce that a rejection has a reason
  code and a non-blank note. The evidence basis and document count are frozen at decision time.
- `verification` module:
  - Review queue: pending only, oldest first, segment and category filters, paging. Entries are marked "review
    paused" when the borrower has withdrawn consent.
  - Borrower list (search, segment, pending filter), borrower detail (profile, consent history, status counts)
    and the borrower's evidence.
  - Admin evidence detail, including the original entry and its review for resubmissions.
  - Verify (optional note) and reject (reason code plus explanation). The entry row is locked so two admins
    can't decide at once. Decisions are final (409 afterwards) and refused while consent is withdrawn (403).
  - The decision is audited without the free-text note.
  - An `after_decision` hook runs inside the decision transaction (assessment snapshots attach to it in M5).
- Admin overview: pending, verified and rejected counts, and how many borrowers are waiting.
- Borrower side:
  - The review outcome (reason label, explanation, date, basis) is shown without the reviewer's identity.
  - `POST /evidence/{id}/resubmit` creates a new pending entry from a rejected one: same category, linked to
    the original, allowed once, documents not copied. It is audited as `EVIDENCE_RESUBMITTED`.
- Frontend:
  - Admin navigation (Overview, Review queue, Borrowers) and pages `/admin/reviews`, `/admin/evidence/:id`
    (details, document "Open", decision forms) and `/admin/borrowers`.
  - `/admin/borrowers/:id` with tabs for profile and consent, evidence, and activity (audit trail).
  - Borrower decision card and "Resubmit corrected entry"; `/evidence/:id/resubmit` prefilled, showing the
    rejection reason.
  - Shared detail components.
  - Profile values now use the onboarding labels on the dashboard and the admin pages. This fixes the M0
    cosmetic issue ("Fpo Cooperative" is now "FPO / Cooperative").

**Verification:**
- pytest: 59 passed. The 7 new tests cover:
  - the queue: pending only, oldest first, filters, paging, overview counts
  - verify and reject: reviews, final decisions, audit without the note, borrower outcome without the
    reviewer, entries locked for edits and uploads
  - reject requires a reason code and a note, and CSRF
  - decisions paused when consent is withdrawn
  - resubmission only from rejected, only once, linked both ways, shown to admins
  - borrower list search, filters and detail; the all-categories endpoint
  - admin routes refuse borrowers and anonymous users
- Migration round trip on `creditpro_test` OK; `creditpro_dev` upgraded. tsc and build pass.
- Browser (synthetic accounts):
  - Admin overview counts; queue oldest first with basis badges.
  - Verified the document-supported startup payment with a note; the decision card shows the basis and
    the reviewer.
  - Rejected the farmer's produce sale (Not enough detail to verify, plus an explanation).
  - The farmer sees the reason and explanation and resubmits through the prefilled form. The new entry links
    to the original; a synthetic receipt was attached.
  - The queue shows the resubmission badge. The borrower list shows counts and the Synthetic badge.
  - Borrower detail shows profile labels, consent history and the audit activity, including the admin
    rejection.

**M4 commit:** `530118a`.

## 2026-12-20: M5 (rule-based assessment, snapshots, progress, profile editing)

**Changes (branch `feat/m5-assessment`, migration `e2c7a4486b9e`):** the as-built rules are in
`docs/assessment-spec.md`.
- `assessment/rules_config.py`: versioned configuration (rules-v1.0). The window, bands, weights, default
  seasons and per-category or per-segment freshness rules are hashed into every result.
- `assessment/engine.py` (pure functions): Profile Confidence (6 components and a band), Financial Activity
  (verified money in and out, surplus, regularity, monthly and seasonal series, obligations with the caveat)
  and Repayment (`UNAVAILABLE` or descriptive).
- `assessment_snapshots` table. A snapshot is written inside the verification-decision transaction (the M4
  hook) only when the substantive result hash changes, and is audited as `ASSESSMENT_SNAPSHOT_CREATED` (actor
  SYSTEM).
- API:
  - `GET /assessment/me` (requires consent)
  - `/assessment/me/snapshots[/id]`
  - `GET /borrowers/me/progress`
  - admin `/admin/borrowers/{id}/assessment[/snapshots/{id}]` (returns live null with a reason while consent
    is withdrawn)
- Frontend:
  - `/assessment`: disclaimer, separate Profile Confidence and Financial Activity cards, a component
    breakdown, and a monthly or seasonal money in/out chart (validated default palette slots 1–2, hover
    tooltip, legend, table view).
  - Repayment and explanations cards; snapshot history.
  - Dashboard progress card (areas, next steps) replacing the placeholder.
  - `/profile` edit page (segment locked).
  - Admin borrower "Assessment" tab.
  - Navigation adds Assessment and Profile.

**Decisions and calibration during the build:**
- **Money out includes obligations and repayments** (each also reported separately), so the surplus is not
  overstated. The plan counted only `CASH_OUTFLOW`.
- **Freshness is scored over all 4 areas, not only covered ones.** During the browser check, a startup with a
  single verified payment scored 58 (MEDIUM) because freshness gave full points; this rewarded sparse evidence.
  After the change it scores 47. A regression test was added.
- **Remaining calibration limitation (documented):** quality ratios can still lift a very thin profile into
  MEDIUM. The thresholds are uncalibrated design assumptions and are flagged for guide feedback.
- **Farmer regularity** matches verified farm income to completed crop cycles (within the cycle or 120 days
  after). Crop failures are not counted against regularity.

**Verification:**
- pytest: 88 passed. 24 engine unit tests cover:
  - a first-time borrower is unavailable or insufficient, not negative
  - missing areas affect confidence only
  - pending, rejected and withdrawn entries never change finances
  - invoices and summaries are excluded from income
  - harvest income counts as regular when it follows crop cycles, while the same pattern judged monthly is
    irregular
  - crop failure is excluded
  - startup regularity labels, the half weight for self-declared entries, and band thresholds at 39/40/69/70
  - repayment is descriptive; window proration; obligations and the caveat
  - crop-cycle precedence over calendar seasons
  - the two outputs stay separate; completeness; the freshness denominator

  The 5 API tests cover snapshots (created on decisions, de-duplicated, stored and reproduced), consent
  blocking with history kept, pending shown in progress but not in finances, and access control.
- Migration round trip on `creditpro_test` OK; `creditpro_dev` upgraded. tsc and build pass.
- Browser (synthetic accounts):
  - Startup `/assessment`: the disclaimer, both cards, the breakdown and the December bar in the chart.
  - Admin verified the startup's invoice: a snapshot was created and money in stayed ₹40,000 (the invoice was
    not counted as income).
  - The admin Assessment tab renders.
  - Dashboard progress shows covered areas and next steps.
  - Profile edit saved (years active 1 → 2, segment locked).
  - Selecting a snapshot shows the saved result.

**M5 commit:** `a7fcbea`.

## 2026-12-20 / 21: M6 (synthetic demo data, end-to-end journey, screenshots)

**Built:**
- `python -m app.db.seed_demo`: creates `synthetic.admin@`, `synthetic.farmer@` and `synthetic.startup@example.com`
  through the service layer (so status rules, reviews and snapshots behave as in real use). All names carry
  `[SYNTHETIC]`, every entry note says "Synthetic demonstration entry. Not real financial data.", and the users are
  flagged `is_synthetic`. Idempotent: a second run creates nothing. Passwords come from `DEMO_*_PASSWORD` or are
  generated and written only to the git-ignored `backend/.demo-credentials`.
- `tests/test_seed_and_journey.py`: seed idempotency, and a full API journey (register → consent → onboard →
  submit → upload → admin reject → resubmit → verify → snapshot → assessment).
- `docs/evidence/`: 29 screenshots captured from the running app with synthetic accounts (README lists them).

**Fixed during the run:**
- Reject → Cancel → Verify carried the reject note into the verify form. `openDecision` now resets note and
  reason. Retested in the browser: the verify note is empty. One synthetic entry ("Harvest labour") was verified
  with the carried-over note before the fix; it is left as-is and disclosed in `docs/evidence/README.md`.
- Removed stale "later phases" copy from onboarding; the header name now shows only at `xl` widths.

**Verification:** pytest 90 passed; `tsc` and `vite build` pass; Alembic head `e2c7a4486b9e`.

**M6 commits:** `2bffead` (seed, journey test, screenshots 01–24) and the M7 commit (screenshots 25–29, docs).

## 2026-12-21: M7 (documentation and Review 1 packet)

- Updated `api-overview.md` and `database-schema.md` for verification and assessment; rewrote `architecture.md`.
- Added `docs/design/` (HLD, LLD, diagrams in Mermaid), `docs/functional-specification.md`,
  `docs/testing/test-cases.md` (with actual results from the 21 Dec run), and the Review 1 packet in
  `docs/review-1/` (backlog, sprint, retrospective, TRL, checklist, and filled SRM templates plus the PPT).
- Fields that need people (names, registration numbers, guide, signatures, daily scrum attendance, the guide
  meeting) are left as marked blanks. Nothing was filled in on anyone's behalf.
