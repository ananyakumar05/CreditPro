# CreditPro: Review 1 Live Demo Script (about 8 minutes)

## Before the review (once)

```bash
cd backend && source .venv/bin/activate && alembic upgrade head && python -m app.db.seed_demo
```

Passwords for the synthetic accounts are in `backend/.demo-credentials` (git-ignored; never show it on screen).
Start the servers in two terminals:

```bash
cd backend && source .venv/bin/activate && uvicorn app.main:app --port 8000
```

```bash
cd frontend && npm run dev
```

Open http://localhost:5173. Have the test run ready: `cd backend && pytest -q` (≈ 16 s, 90 passed).

## Script

| # | Account | Show | Say |
|---|---|---|---|
| 1 | – | Login page | Not a lender; consent-first; pre-ML rule-based |
| 2 | new borrower (register live, synthetic name) | Registration → consent → segment → farmer onboarding | Core consent required; optional sharing can be declined |
| 3 | same | Dashboard progress, Assessment | First-time borrower: unavailable, not negative |
| 4 | same | Add evidence → Produce sale; attach a small PDF | Generated form; type checked by signature; encrypted at rest |
| 5 | synthetic.admin | Review queue → the new entry → Reject (reason + note) | Reasons required; decisions final; audit |
| 6 | borrower | Rejected entry → Resubmit corrected copy | One linked resubmission |
| 7 | admin | Verify the resubmission | One transaction: decision + audit + snapshot |
| 8 | synthetic.farmer | Assessment: breakdown, seasonal chart, table view, explanations | Two separate outputs; own crop cycles; verified only |
| 9 | synthetic.startup | Assessment: monthly chart | Invoices are not income; obligations caveat |
| 10 | admin | Borrowers → detail → Activity tab | Append-only audit trail |
| 11 | terminal | `pytest -q` | 90 passed |

**Fallback:** if anything fails live, use the screenshots in `docs/evidence/` (01–29) in order.
