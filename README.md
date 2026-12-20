# CreditPro

CreditPro is a web-based alternative creditworthiness profile-building platform for individuals and businesses with limited conventional credit history, initially focusing on farmers and startups in India.

> **Note:** CreditPro is not a lender. It does not approve loans or guarantee loan approval. See [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md) for the single source of truth on scope, assessment principles, and privacy requirements.

## Project Stage

Pre-ML MVP in progress. Implemented and browser-verified (20 Dec 2026): borrower registration and login,
consent capture and withdrawal, farmer and startup onboarding, borrower dashboard, administrator console
and admin provisioning. Evidence submission, verification, audit log and rule-based assessment are being
built module by module; see [`docs/dev-notes/`](./docs/dev-notes/) for the plan and development log.

## Architecture & Tech Stack

- **Architecture:** Modular monolith
- **Frontend:** React + TypeScript + Vite + Tailwind CSS + shadcn/ui
- **Backend:** Python + FastAPI + SQLAlchemy + Alembic
- **Database:** PostgreSQL
- **Evidence Storage:** Private local backend directory (`backend/private_uploads/`), accessible only through authenticated, role-authorized endpoints (planned, module M3)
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

## Local Setup (Skeleton)

### Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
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
