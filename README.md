# CreditPro

CreditPro is a web-based alternative creditworthiness profile-building platform for individuals and businesses with limited conventional credit history, initially focusing on farmers and startups in India.

> **Note:** CreditPro is not a lender. It does not approve loans or guarantee loan approval. See [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md) for the single source of truth on scope, assessment principles, and privacy requirements.

## Project Stage

Pre-ML MVP complete for Review 1 (21 Dec 2026): registration and login, consent, farmer and startup profiles,
structured evidence with encrypted documents, administrator verification, append-only audit log, rule-based
assessment (Profile Confidence and Financial Activity, kept separate) with snapshots, and synthetic demo data.
90 backend tests pass. See [`docs/HANDOFF.md`](./docs/HANDOFF.md) for the current state and limitations, and
[`docs/review-1/`](./docs/review-1/) for the Review 1 packet.

## Architecture & Tech Stack

- **Architecture:** Modular monolith
- **Frontend:** React + TypeScript + Vite + Tailwind CSS + shadcn/ui
- **Backend:** Python + FastAPI + SQLAlchemy + Alembic
- **Database:** PostgreSQL
- **Evidence Storage:** Private local backend directory (`backend/private_uploads/`), encrypted at rest (Fernet), accessible only through authenticated, role-authorized endpoints
- **Initial Assessment:** Transparent rule-based engine (no ML libraries installed in the initial phase)

## Repository Structure

```text
CreditPro/
├── PROJECT_CONTEXT.md   # Single source of truth for project context & scope
├── README.md
├── .gitignore
├── frontend/            # React + TypeScript + Vite + Tailwind + shadcn/ui
├── backend/             # FastAPI modular monolith + SQLAlchemy + Alembic
└── docs/                # Architecture, schema, assessment, API & privacy docs
```

## Local Setup

### Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env              # then set DATABASE_URL, JWT_SECRET_KEY (32+ chars)
python -m app.storage.generate_key  # paste the output into DOCUMENT_ENCRYPTION_KEYS in .env; never commit it
alembic upgrade head
python -m app.db.seed               # roles
python -m app.db.seed_demo          # optional: [SYNTHETIC] demo accounts; passwords go to .demo-credentials
uvicorn app.main:app --reload
```

Run backend tests:
```bash
cd backend
source .venv/bin/activate
pytest
```

### Frontend
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

The frontend calls same-origin `/api/...`; the Vite dev server proxies these requests to the backend
(`VITE_DEV_API_PROXY_TARGET`, default `http://127.0.0.1:8000`). This keeps the HttpOnly auth cookie
first-party whether you open `localhost:5173` or `127.0.0.1:5173`. Leave `VITE_API_BASE_URL` empty locally.

Run frontend typecheck and build:
```bash
cd frontend
npx tsc --noEmit
npm run build
```
