# CreditPro

CreditPro is a web-based alternative creditworthiness profile-building platform for individuals and businesses with limited conventional credit history, initially focusing on farmers and startups in India.

> **Note:** CreditPro is not a lender. It does not approve loans or guarantee loan approval. See [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md) for the single source of truth on scope, assessment principles, and privacy requirements.

## Project Stage

Repository and workspace initialization only. Application features (authentication, database models, evidence submission, verification, rule-based assessment, and dashboards) are not yet implemented.

## Architecture & Tech Stack

- **Architecture:** Modular monolith
- **Frontend:** React + TypeScript + Vite + Tailwind CSS + shadcn/ui
- **Backend:** Python + FastAPI + SQLAlchemy + Alembic
- **Database:** PostgreSQL
- **Evidence Storage:** Private local backend directory (`backend/private_uploads/`), accessible only through authenticated, role-authorized endpoints (not yet implemented)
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

Run frontend typecheck and build:
```bash
cd frontend
npx tsc --noEmit
npm run build
```
