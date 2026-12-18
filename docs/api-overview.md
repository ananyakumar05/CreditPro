# API Overview (Planned)

> **Status:** Phase 1 skeleton. Currently `GET /health` and `GET /health/db` are implemented.

## 1. Implemented Endpoints

| Method | Path | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Basic service health and environment check |
| `GET` | `/health/db` | Public | PostgreSQL connectivity check (`SELECT 1`) |

## 2. Planned MVP API Domains

- `/api/v1/auth/*` — Registration, login, token refresh/current user, consent recording
- `/api/v1/borrowers/*` — Borrower profile creation, retrieval, and segment updates
- `/api/v1/evidence/*` — Evidence submission, listing, and authenticated/authorized private file download endpoints
- `/api/v1/verification/*` — Administrator-only verification queue and review actions
- `/api/v1/assessment/*` — Profile assessment generation, progress tracking, and rule explanations

## 3. Role-Based Access Control (RBAC)

- **Borrower:** Can manage only their own profile, consent, evidence submissions, private evidence downloads, and assessment views.
- **Administrator:** Can review submitted evidence, access borrower evidence files for verification, record verification decisions, and view audit logs.
