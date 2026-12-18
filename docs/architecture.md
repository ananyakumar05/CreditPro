# CreditPro Architecture Overview

> **Status:** Initial design skeleton. Application features described below are planned and not yet implemented. See [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md).

## 1. Architectural Style

CreditPro uses a **modular monolith** architecture to keep development focused, testable, and free of premature distributed-system complexity during the MVP.

- **Frontend (`frontend/`):** React + TypeScript + Vite SPA styled with Tailwind CSS and shadcn/ui, communicating with the backend over REST JSON APIs.
- **Backend (`backend/`):** Python + FastAPI modular monolith organized into domain modules under `app/modules/`.
- **Database:** PostgreSQL accessed via SQLAlchemy 2.x, with schema versioning managed through Alembic migrations (`backend/alembic/`).
- **Private Evidence Storage:** Uploaded files are stored in a non-public local backend directory (`backend/private_uploads/`) and must only be accessed through authenticated, role-authorized API endpoints.

## 2. Backend Module Boundaries (Planned)

| Module | Responsibility |
| --- | --- |
| `auth` | User registration/login, JWT/session handling, RBAC (`Borrower`, `Administrator`), explicit consent capture |
| `borrowers` | Borrower profile management with extensible segment metadata (`Farmer`, `Startup`, future segments) |
| `evidence` | Structured financial evidence records, file metadata, and validation |
| `verification` | Administrator review queue, verification status transitions, and review notes |
| `assessment` | Transparent rule-based assessment engine separating profile confidence from financial assessment |
| `audit` | Append-only audit trail for consent, verification decisions, and sensitive actions |

## 3. Assessment & ML Roadmap

- **Initial MVP:** Transparent, deterministic rule-based engine only. No ML libraries are installed or used in Phase 1.
- **Future Experimental Phase:** Scikit-learn / XGBoost and SHAP explainability may be explored only when appropriate real or clearly labeled evaluation datasets exist, without representing unvalidated formulas as scientifically validated.
