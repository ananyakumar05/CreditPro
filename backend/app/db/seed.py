"""CLI helper to idempotently seed baseline reference data into the configured DB."""

import app.db.models  # noqa: F401
from app.db.session import SessionLocal
from app.modules.auth.seed import seed_roles


def main() -> None:
    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL is not configured.")
    with SessionLocal() as db:
        roles = seed_roles(db)
        print(f"Seeded roles: {[role.name for role in roles]}")


if __name__ == "__main__":
    main()
