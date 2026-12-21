# CreditPro: Handoff (21 Dec 2026)

## 1. State

The pre-ML MVP planned for Sprint 1 is complete and verified. All work is on `main`.

| Module | What it delivers | Commit |
|---|---|---|
| Foundation | Skeleton, PostgreSQL models, migrations | `8276699`, `29fc3ad` |
| M0 | Auth, consent, onboarding fixes; dev proxy; login throttling; restore consent | `e5ed45c` |
| M1 | Append-only audit log; `is_synthetic` flag | `192bc8f` |
| M2 | 18-category evidence registry, evidence API, borrower evidence screens | `4286cc3` |
| M3 | Encrypted document upload and download | `c0e6827` |
| M4 | Verification workflow, admin screens, resubmission | `530118a` |
| M5 | Rule-based assessment (rules-v1.0), snapshots, progress, profile editing | `a7fcbea` |
| M6 | Synthetic demo seed, end-to-end journey test, screenshots | `2bffead` + M7 commit |
| M7 | Architecture, HLD, LLD, diagrams, functional spec, test cases, Review 1 packet | M7 commit |

## 2. Verification (21 Dec 2026)

- Backend: `pytest` 90 passed, 0 failed (Python 3.13.5, PostgreSQL 15.18, `creditpro_test` only).
- Frontend: `tsc` and `vite build` pass. No automated frontend tests yet.
- Migrations: head `e2c7a4486b9e`; each revision checked with upgrade → downgrade → upgrade.
- Browser: every module checked with synthetic accounts; 29 genuine screenshots in `docs/evidence/`.
- Functional test cases with actual results: `docs/testing/test-cases.md` (31 cases, 4 defects found and fixed).

## 3. Where things are

| Need | Go to |
|---|---|
| Setup and run | `README.md` |
| Architecture, HLD, LLD, diagrams | `docs/architecture.md`, `docs/design/` |
| API and schema | `docs/api-overview.md`, `docs/database-schema.md` |
| Assessment rules | `docs/assessment-spec.md` |
| Security and privacy | `docs/privacy-and-security.md` |
| Functional spec and tests | `docs/functional-specification.md`, `docs/testing/test-cases.md` |
| Review 1 packet (docx, xlsx, pptx) | `docs/review-1/` |
| Build history and decisions | `docs/dev-notes/` |

## 4. Secrets and data

- `backend/.env` holds the JWT secret and the Fernet document keys. It is git-ignored. Losing the Fernet key
  makes existing uploaded files unreadable; back it up somewhere safe outside the repository.
- `backend/.demo-credentials` holds the synthetic account passwords (git-ignored).
- `backend/private_uploads/` holds encrypted files (git-ignored).
- The dev database also contains two accounts created before this work (one borrower, one "Demo Admin")
  and earlier `m0.*` / walkthrough synthetic accounts. Check that the older borrower account holds no real person's data before
  any demo; delete or relabel it if unsure.
- `review 1/` (faculty templates) and `CreditPro_Project_Overview_and_Roadmap.md` are deliberately not committed.

## 5. Known limitations

- Assessment thresholds and season boundaries are uncalibrated assumptions; a thin profile can still reach
  MEDIUM through ratio components. Needs guide and expert review.
- Rate limiting is in-memory (single process). No virus scanning. Upload size is checked after parsing.
- No KMS; key rotation works for new files but old files are not re-encrypted.
- The database owner can `TRUNCATE` the audit table; production needs a non-owner application role.
- The demo seed creates accounts and profiles without audit rows.
- Migration `6c2b04635f48` adds a NOT NULL `password_hash` with no default (fails on a database that already has
  users from before it).
- Local deployment only.

## 6. Open items only the team can do

1. Individual contributions: Git shows all work under one author. Agree and record each member's real Sprint 1
   contribution and Sprint 2 module owners (`docs/review-1/02-sprint-1.md` §2).
2. Fill every `[TO COMPLETE: …]` field: names, register numbers, guide, sprint dates, topic source, five verified
   references, publication plan, signatures.
3. Daily scrum notes and an MS Planner board: start them now; do not back-fill.
4. Agree the retrospective draft in a real meeting.
5. Rehearse the demo (`docs/review-1/05-demo-script.md`).
