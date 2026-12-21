# CreditPro: Product Backlog

Epics map to modules; stories map to features F1–F11 in the
[functional specification](../functional-specification.md) and to test cases TC01–TC31 in
[test-cases.md](../testing/test-cases.md). Priority: MoSCoW. Status as of 21 Dec 2026.

> The rubric asks for the backlog in **MS Planner**. Copy these items into the team's board; this file is the
> source text, not a replacement for the board.

## Sprint 1 (done)

| ID | Epic | User story | Acceptance criteria (summary) | Priority | Status | Tests |
|---|---|---|---|---|---|---|
| US01 | Accounts | As a borrower, I want to register and sign in securely so only I can see my data | Strong password rule; HttpOnly cookie; generic login errors; throttling (429) | Must | Done | TC01–TC04 |
| US02 | Consent | As a borrower, I want to give, withdraw and restore consent | No profile without core consent; optional sharing declinable; history kept | Must | Done | TC05, TC21 |
| US03 | Profiles | As a farmer, I want to describe my farm, crops and seasons | Segment-specific fields; validation | Must | Done | TC06 |
| US04 | Profiles | As a startup, I want to describe my business | Sector, stage, registration type | Must | Done | TC07 |
| US05 | Profiles | As a borrower, I want to edit my profile | Segment locked; audit records field names only | Should | Done | TC08 |
| US06 | Evidence | As a borrower, I want categories that fit my segment | Farmer and startup lists differ; forms generated from server | Must | Done | TC09 |
| US07 | Evidence | As a borrower, I want to submit structured entries | 422 with field messages; pending status; edit/withdraw while pending | Must | Done | TC10, TC11 |
| US08 | Evidence | As a borrower, I want my entries private to me | Foreign IDs return 404 | Must | Done | TC12 |
| US09 | Documents | As a borrower, I want to attach documents safely | PDF/PNG/JPG by signature; ≤ 5 MB; ≤ 3; encrypted; audited download | Must | Done | TC13–TC15 |
| US10 | Verification | As an admin, I want an oldest-first review queue | Pending only; filters | Must | Done | TC16 |
| US11 | Verification | As an admin, I want to verify or reject with reasons | Reject needs reason + note; final; atomic with audit and snapshot | Must | Done | TC17–TC20 |
| US12 | Verification | As a borrower, I want to correct a rejected entry | One linked resubmission | Should | Done | TC22 |
| US13 | Assessment | As a borrower, I want to see what my verified evidence shows | Separate confidence and financial outputs; explanations; disclaimer | Must | Done | TC23–TC27 |
| US14 | Assessment | As a first-time borrower, I don't want to be penalised for missing history | Unavailable, not negative | Must | Done | TC23 |
| US15 | Progress | As a borrower, I want to know what to add next | Covered areas and suggestions | Should | Done | TC26 |
| US16 | Admin | As an admin, I want borrower search, detail and audit trail | Tabs; admin-only; audit append-only | Must | Done | TC28, TC29 |
| US17 | Demo | As the team, we want labelled synthetic demo data | `[SYNTHETIC]` names; idempotent; no committed passwords | Must | Done | TC30 |

## Sprint 2 and later (proposed, to be prioritised with the guide)

| ID | Epic | User story / task | Priority |
|---|---|---|---|
| US18 | Quality | Frontend component tests and a Playwright smoke test (login → submit → verify) | Must |
| US19 | Assessment | Calibrate thresholds and season boundaries with the guide and domain experts; record decisions | Must |
| US20 | Usability | Usability sessions with representative users (with consent and ethics approval if required) | Must |
| US21 | Accessibility | Mobile-first layouts and regional language support (Kannada, Hindi, Marathi) | Should |
| US22 | Security | Shared rate limiter (Redis), virus scanning, size limit before parsing, non-owner DB role | Should |
| US23 | Security | KMS-backed keys and a re-encryption job for key rotation | Could |
| US24 | Admin | Notifications to borrowers on decisions | Could |
| US25 | Deployment | HTTPS deployment with managed PostgreSQL and object storage | Should |
| US26 | Data sharing | Consent-based sharing of a profile summary with a lender (later phase) | Won't (this term) |
| US27 | ML | Any ML scoring only after real, consented, labelled evaluation data exists | Won't (this term) |
