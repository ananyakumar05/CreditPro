# CreditPro: Technology Readiness Level Declaration (Review 1)

## Declared level: **TRL 3 – Proof of concept** (product-oriented)

The Review 1 target is TRL 2–3. CreditPro has a formulated concept (TRL 2) and a working, experimentally
tested proof of concept of the critical functions (TRL 3), demonstrated in a laboratory (local) environment
with synthetic data.

| TRL 3 criterion | Evidence | Where |
|---|---|---|
| Critical functions implemented | Auth + consent, profiles, evidence + encrypted documents, verification, rule-based assessment, audit | Repository, commits `e5ed45c` to `306b5e0` |
| Experimentally tested | 90 automated tests, 90 passed on 21 and 22 Dec 2026; 31 functional test cases with actual results | `docs/testing/test-cases.md` |
| Rule behaviour examined | Seeded experiments on 1,000 synthetic profiles; five properties held, one weakness found | `docs/research/results.json` |
| Demonstrated working | Live demo script; 29 genuine screenshots from the running app | `docs/review-1/05-demo-script.md`, `docs/evidence/` |
| Design documented | Architecture, HLD, LLD, diagrams, functional spec, API, schema | `docs/` |

## Why not TRL 4

TRL 4 (validation in the lab) needs the components validated against requirements with representative users or
data. Not done yet: no usability sessions, no calibration of the rules against expert judgement or real
consented data, no frontend tests, no deployment.

## Claims deliberately not made

- No claim that the assessment predicts repayment or creditworthiness. Thresholds are uncalibrated assumptions.
- No ML, no trained model, no model results.
- No real users, real financial data or lender use. All demo data is synthetic and labelled `[SYNTHETIC]`.
- No production security certification.

## Team declaration

We declare the level above based on the listed evidence and understand its limits.

Team members: [TO COMPLETE: names and register numbers] · Guide discussion date: [TO COMPLETE] ·
Guide: [TO COMPLETE] · Signatures: on the official Project Validation Form.
