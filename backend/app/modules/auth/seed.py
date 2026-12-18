from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.modules.auth.models import Role, RoleName

DEFAULT_ROLES: tuple[dict[str, str], ...] = (
    {
        "name": RoleName.BORROWER.value,
        "description": "Borrower building an alternative creditworthiness profile.",
    },
    {
        "name": RoleName.ADMIN.value,
        "description": "Administrator reviewing evidence and verification records.",
    },
)


def seed_roles(db: Session) -> list[Role]:
    """Idempotently seed BORROWER and ADMIN roles without creating duplicates."""
    rows = [
        {
            "id": uuid.uuid4(),
            "name": role_def["name"],
            "description": role_def["description"],
        }
        for role_def in DEFAULT_ROLES
    ]
    stmt = (
        pg_insert(Role)
        .values(rows)
        .on_conflict_do_nothing(index_elements=[Role.name])
    )
    db.execute(stmt)
    db.commit()

    role_names = [role_def["name"] for role_def in DEFAULT_ROLES]
    return list(
        db.scalars(select(Role).where(Role.name.in_(role_names)).order_by(Role.name))
    )
