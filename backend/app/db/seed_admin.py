"""Controlled development-only ADMIN account bootstrap from environment variables."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

import app.db.models  # noqa: F401
from app.core.config import settings
from app.core.security import hash_password, validate_password_strength
from app.db.session import SessionLocal
from app.modules.audit.models import AuditAction, AuditEntityType
from app.modules.audit.service import SYSTEM_ACTOR_ROLE, record_audit_event
from app.modules.auth.models import RoleName, User, normalize_email
from app.modules.auth.seed import seed_roles


def seed_dev_admin(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str,
) -> User:
    """Idempotently provision a development ADMIN account when not in production."""
    if settings.APP_ENV.lower() == "production":
        raise RuntimeError(
            "Controlled dev admin seeding is disabled in production environments."
        )

    normalized = normalize_email(email)
    validate_password_strength(password)
    roles = {role.name: role for role in seed_roles(db)}
    admin_role = roles[RoleName.ADMIN.value]

    existing = db.scalars(select(User).where(User.email == normalized)).first()
    if existing is not None:
        if existing.role_id != admin_role.id:
            raise ValueError(
                "An account with this email already exists with a non-ADMIN role."
            )
        return existing

    admin_user = User(
        id=uuid.uuid4(),
        email=normalized,
        full_name=full_name.strip() or "CreditPro Administrator",
        password_hash=hash_password(password),
        role_id=admin_role.id,
        is_active=True,
    )
    db.add(admin_user)
    record_audit_event(
        db,
        action=AuditAction.ADMIN_CREATED,
        entity_type=AuditEntityType.USER,
        entity_id=admin_user.id,
        actor_user_id=None,
        actor_role=SYSTEM_ACTOR_ROLE,
        subject_user_id=admin_user.id,
        details={"role": RoleName.ADMIN.value, "via": "dev_bootstrap_cli"},
    )
    db.commit()
    db.refresh(admin_user)
    return admin_user


def main() -> None:
    if not settings.DEV_ADMIN_EMAIL or not settings.DEV_ADMIN_PASSWORD:
        raise RuntimeError(
            "DEV_ADMIN_EMAIL and DEV_ADMIN_PASSWORD must be set in environment/.env."
        )
    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL is not configured.")

    with SessionLocal() as db:
        admin = seed_dev_admin(
            db,
            email=settings.DEV_ADMIN_EMAIL,
            password=settings.DEV_ADMIN_PASSWORD,
            full_name=settings.DEV_ADMIN_FULL_NAME,
        )
        print(f"Development ADMIN ready: {admin.email}")


if __name__ == "__main__":
    main()
