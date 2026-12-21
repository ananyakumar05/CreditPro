# CreditPro Architecture Overview

> **Status (21 Dec 2026):** describes the implemented MVP (Alembic head `e2c7a4486b9e`, 90 backend tests
> passing). Detailed design: [HLD](design/high-level-design.md), [LLD](design/low-level-design.md),
> [diagrams](design/diagrams.md). Scope and principles: [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md).

CreditPro is not a lender. It helps farmers and early-stage startups in India build a transparent,
evidence-backed financial profile. The assessment is rule-based (pre-ML) and is not a credit score.

## 1. Architectural style: modular monolith

One FastAPI process and one PostgreSQL database, split into domain modules with clear boundaries.

### Alternatives considered

| Option | Strengths | Why not chosen for the MVP |
|---|---|---|
| **Modular monolith (chosen)** | One deployable, one transaction boundary, simple local setup, module boundaries still enforced in code | Scales as one unit; modules must stay disciplined |
| Microservices | Independent scaling and deployment per domain | A verification decision must update evidence, write an audit row and an assessment snapshot **atomically**; across services this needs sagas/outbox. Too much operational cost for a 2–3 person team |
| Event-driven | Loose coupling, natural audit stream | Needs a broker (Kafka/RabbitMQ) and eventual consistency; the audit trail must be in the same transaction as the action it records |
| Serverless | No servers to run, pay per call | Private encrypted file storage, DB connection pooling and long-lived keys are awkward; cold starts; vendor lock-in |

**Criteria used:** transactional integrity of decisions and audit, data isolation, team size, cost,
ease of demonstrating locally. The monolith keeps the option to extract modules later (each owns its tables
and exposes a service layer).

## 2. Layers

| Layer | Technology | Responsibility |
|---|---|---|
| Presentation | React 19 + TypeScript 5.7 + Vite 6 + Tailwind 4 + shadcn/ui, React Router 7 | Borrower and admin SPAs, forms generated from the category registry |
| API | FastAPI (Python 3.13), Pydantic v2 | Routing, validation, auth dependencies, CSRF, RBAC |
| Domain services | Python modules under `app/modules/*` | Business rules, status transitions, assessment engine |
| Persistence | SQLAlchemy 2.x, Alembic, PostgreSQL 15 | Tables, constraints, append-only audit trigger |
| Private storage | Local directory, Fernet (AES-128-CBC + HMAC) | Encrypted evidence documents, never served statically |

## 3. Backend modules

| Module | Responsibility | Main tables |
|---|---|---|
| `auth` | Registration, login (Argon2id), JWT cookie, CSRF, rate limit, RBAC, consent, admin provisioning | `roles`, `users`, `consent_records` |
| `borrowers` | Farmer/startup profiles, onboarding, profile edit | `borrower_profiles` |
| `evidence` | Category registry, evidence entries, encrypted documents, resubmission | `evidence_records`, `evidence_documents` |
| `verification` | Review queue, verify/reject, borrower search and detail for admins | `evidence_reviews` |
| `assessment` | Pure rules engine (`rules-v1.0`), snapshots, progress | `assessment_snapshots` |
| `audit` | Append-only audit log and admin reader | `audit_logs` |

Cross-module calls go through service functions, never through another module's tables directly
(exception: read-only joins in admin list queries).

## 4. Security architecture (summary)

- Argon2id password hashing; JWT in an `HttpOnly`, `SameSite=Lax` cookie; double-submit CSRF token on every
  state-changing request; login throttling (in-memory).
- Role-based access (`BORROWER`, `ADMIN`); borrower data is scoped by the authenticated user in every query
  (another borrower's entry returns 404).
- Core processing consent is required to submit; when withdrawn, submissions, assessment and admin decisions
  are paused but history is kept.
- Documents: signature-checked type, size limit, Fernet encryption at rest with keys from the local
  environment, random storage keys, audited downloads with SHA-256 integrity check.
- Append-only audit log enforced by a PostgreSQL trigger.
- Details and limits: [privacy-and-security.md](privacy-and-security.md).

## 5. Assessment architecture

- `engine.py` is a pure function: (profile, evidence, reviews, crop cycles, date) → result. No I/O, which makes
  it deterministic and unit-testable (24 tests).
- Two separate outputs: **Profile Confidence** (how complete, verified, supported and recent the evidence is)
  and **Financial Activity** (what verified money in/out shows). Repayment is `UNAVAILABLE` or a descriptive
  `OBSERVED`. There is no combined score.
- Snapshots are stored after each verification decision, de-duplicated by a hash of the result.
- No ML libraries are installed. Any future ML work needs real or clearly labelled evaluation data first.

## 6. Deployment (current)

Local development only: Vite dev server (port 5173) proxies `/api` to Uvicorn (port 8000); PostgreSQL 15
local; encryption keys and secrets in `backend/.env` (git-ignored). No production deployment exists yet; see
the deployment diagram for the intended target.
