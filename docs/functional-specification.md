# CreditPro: Functional Specification (Sprint 1 MVP)

Follows the SRM Functional Document structure. Every feature listed here is implemented and was exercised in
the browser on 20–21 Dec 2026 with synthetic accounts (screenshots in [`docs/evidence/`](evidence/)).

## 1. Introduction

Many Indian farmers and early-stage startups have little or no formal credit history, even though they
generate regular economic activity: crop cycles, input purchases, produce sales, customer payments, bills.
CreditPro lets them record this activity as structured evidence, have it verified, and see a transparent,
rule-based explanation of what the verified evidence shows. CreditPro is **not a lender**, does not approve
loans and does not issue a credit score.

## 2. Product goal

Give borrowers with thin credit files a consent-first, explainable financial profile built from verified,
recurring evidence, while treating missing information as *unavailable* rather than negative.

Sprint 1 goal: deliver a working end-to-end MVP: accounts and consent → profile → evidence with documents →
admin verification → rule-based assessment with history.

## 3. Demography

| Users | Characteristics |
|---|---|
| Farmers (smallholder and marginal) | Seasonal income, cash-heavy, limited formal records, mixed digital literacy, often shared phones |
| Early-stage startups and MSMEs | Monthly revenue and expenses, invoices, GST filings, short operating history |
| Administrators | Trained reviewers checking evidence against documents |

**Location:** India. Demo data uses Karnataka (Mandya, Mysuru) and Maharashtra (Pune) as synthetic examples.
Currency INR; dates in Indian format; seasons Kharif, Rabi, Zaid.

## 4. Business processes

1. **Onboarding:** register → give core processing consent (optional sharing can be declined without penalty) →
   choose segment → complete farmer or startup profile.
2. **Evidence collection:** choose a category → fill the category form → attach up to 3 documents (PDF/PNG/JPG,
   ≤ 5 MB) → entry is *pending*. Pending entries can be edited or withdrawn.
3. **Verification:** admin works the review queue oldest-first → opens the entry and documents → verifies
   (optional note) or rejects (reason + note required). Decisions are final.
4. **Correction:** a rejected entry can be resubmitted once as a new entry linked to the original.
5. **Assessment:** the borrower sees Profile Confidence and Financial Activity with explanations; a snapshot is
   kept after every decision that changes the result.
6. **Consent withdrawal:** stops new submissions, assessment and admin decisions; existing records remain
   visible; consent can be restored.
7. **Oversight:** admins search borrowers and read the append-only audit trail.

## 5. Features

Each feature lists its description, user story and acceptance criteria. IDs match the
[product backlog](review-1/01-product-backlog.md) and the [test cases](testing/test-cases.md).

### F1 Secure registration and login
- **Description:** email + password registration (borrowers only), Argon2id hashing, HttpOnly session cookie,
  CSRF protection, login throttling, session-expiry notice.
- **User story:** *As a borrower, I want to create an account and sign in securely so that only I can see my
  financial evidence.*
- **Acceptance:** weak passwords rejected; wrong password gives a generic error; 6th failed attempt within
  15 minutes returns 429; cookie is HttpOnly; admins cannot self-register.

### F2 Consent capture and withdrawal
- **Description:** core processing consent required before a profile or evidence; optional data sharing can be
  declined; withdrawal keeps history and can be reversed.
- **User story:** *As a borrower, I want to understand and control how my data is processed so that I can
  trust the platform.*
- **Acceptance:** no profile without core consent; declining optional sharing changes nothing else; after
  withdrawal, submissions and assessment return 403 with an explanation and history remains readable.

### F3 Farmer and startup profiles
- **Description:** segment-specific onboarding (crops, seasons, landholding, irrigation / sector, stage,
  registration type), profile editing with the segment locked.
- **User story:** *As a farmer, I want to describe my farm and seasons so that my evidence is judged against my
  real crop cycles.*
- **Acceptance:** required fields validated; segment cannot change after creation; edits are audited by field
  name only.

### F4 Structured evidence entries
- **Description:** 18 categories with category-specific forms generated from the server; flow role decides how
  an entry is counted; invoices can be linked to customer payments.
- **User story:** *As a startup founder, I want to record customer payments and bills in a structured way so
  that an administrator can verify them.*
- **Acceptance:** invalid details return field-level 422 errors; period end ≥ start; amounts ≥ 0; only pending
  entries can be edited or withdrawn; another borrower's entry returns 404.

### F5 Encrypted supporting documents
- **Description:** up to 3 files per entry, type checked by file signature, encrypted at rest, possible-duplicate
  flag, audited download.
- **User story:** *As a borrower, I want to attach receipts and statements safely so that my evidence can be
  verified without exposing my documents.*
- **Acceptance:** > 5 MB → 413; fake extension → 422; 4th file → 409; files on disk are not readable without the
  key; every download is audited.

### F6 Evidence history and status
- **Description:** list with status filters, detail page showing documents, decision outcome and resubmission
  link.
- **User story:** *As a borrower, I want to see which entries are pending, verified or rejected and why.*
- **Acceptance:** rejected entries show the reason and note; a resubmitted entry links back to its original.

### F7 Admin review queue and decisions
- **Description:** oldest-first queue with segment/category filters; entry review with decrypted documents;
  verify or reject; consent-withdrawn borrowers paused.
- **User story:** *As an administrator, I want a clear queue and a safe decision form so that I review
  consistently and cannot decide the same entry twice.*
- **Acceptance:** reject requires reason + note (DB-enforced); second decision → 409; decision on a borrower
  whose consent is withdrawn → 403; decision, audit row and snapshot are atomic.

### F8 Admin borrower overview and audit trail
- **Description:** overview KPIs, borrower search, borrower detail tabs (profile & consent, evidence,
  assessment, activity), audit log reader.
- **User story:** *As an administrator, I want to see a borrower's full history so that I can answer questions
  about any decision.*
- **Acceptance:** borrower routes reject non-admins (403) and anonymous users (401); audit entries cannot be
  edited or deleted.

### F9 Rule-based assessment (pre-ML)
- **Description:** Profile Confidence (LOW/MEDIUM/HIGH with a 6-part breakdown) and Financial Activity (money in,
  money out, net surplus, monthly or seasonal chart, regularity) shown separately; repayment *unavailable* or
  *observed*; explanations; snapshot history.
- **User story:** *As a first-time borrower, I want to see what my verified evidence shows, and what I can add,
  without being penalised for history I do not have.*
- **Acceptance:** only verified entries change finances; missing areas lower confidence only; no repayment
  history → "unavailable"; invoices and summaries never counted as income; farmer regularity uses own crop
  cycles; disclaimer always shown.

### F10 Progress and next steps
- **Description:** dashboard card showing covered areas, pending/verified counts and suggestions.
- **User story:** *As a borrower, I want to know what to add next to strengthen my profile.*
- **Acceptance:** suggestions reflect uncovered areas; pending entries are shown as pending, not counted.

### F11 Synthetic demo data
- **Description:** idempotent seed creating labelled synthetic admin, farmer and startup accounts.
- **User story:** *As the team, we want realistic demo data that cannot be mistaken for real people.*
- **Acceptance:** every name carries `[SYNTHETIC]`; users flagged `is_synthetic`; passwords never committed.

## 6. Authorization matrix

| Capability | Anonymous | Borrower (no consent) | Borrower (core consent) | Administrator |
|---|---|---|---|---|
| Register / log in | ✔ | – | – | log in only |
| Grant / withdraw / restore consent | – | ✔ | ✔ | – |
| Create or edit own profile | – | ✖ (403) | ✔ | – |
| Read own evidence and documents | – | ✔ | ✔ | – |
| Submit, edit, upload, resubmit evidence | – | ✖ (403) | ✔ | – |
| Withdraw pending entry, delete pending document | – | ✔ | ✔ | – |
| View own assessment | – | ✖ (403) | ✔ | – |
| Any other borrower's data | ✖ | ✖ (404) | ✖ (404) | ✔ |
| Review queue, verify, reject | ✖ (401) | ✖ (403) | ✖ (403) | ✔ (paused if borrower consent withdrawn) |
| Borrower search and detail, admin assessment view | ✖ | ✖ | ✖ | ✔ |
| Audit trail | ✖ | ✖ | ✖ | ✔ (read-only) |
| Provision another admin | ✖ | ✖ | ✖ | ✔ |

## 7. Assumptions

- Borrowers (or an assisting field agent) can use a web browser; mobile-first UI and regional languages are
  later work.
- Administrators are trained and act in good faith; there is one final decision per entry.
- Evidence is self-reported and documents are checked by a person; there is no automated document
  verification or third-party data source (bank, GST, land records) in the MVP.
- Assessment thresholds and season boundaries are design assumptions, not calibrated values; they need guide
  and domain-expert review and real (consented) data before any validation.
- All demo data is synthetic. No real personal or financial data is stored.
- The MVP runs locally; production hosting, KMS and malware scanning are out of scope for Sprint 1.
