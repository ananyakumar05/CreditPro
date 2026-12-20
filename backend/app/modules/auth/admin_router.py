from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import hash_password
from app.db.session import get_db
from app.modules.audit.models import AuditAction, AuditEntityType
from app.modules.audit.service import record_audit_event
from app.modules.auth.dependencies import require_role, verify_csrf
from app.modules.auth.models import Role, RoleName, User, normalize_email
from app.modules.auth.router import serialize_user_public
from app.modules.auth.schemas import (
    AdminCreateRequest,
    AdminOverviewResponse,
    UserPublic,
)
from app.modules.auth.seed import seed_roles
from app.modules.borrowers.models import BorrowerProfile, BorrowerSegment
from app.modules.evidence.models import EvidenceRecord, EvidenceStatus

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/overview", response_model=AdminOverviewResponse)
def get_admin_overview(
    _admin_user: User = Depends(require_role(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminOverviewResponse:
    """Return aggregate counts for the Administrator dashboard placeholder."""
    total_users = db.scalar(select(func.count(User.id))) or 0
    active_users = (
        db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0
    )
    borrower_count = (
        db.scalar(
            select(func.count(User.id))
            .join(User.role)
            .where(Role.name == RoleName.BORROWER.value)
        )
        or 0
    )
    admin_count = (
        db.scalar(
            select(func.count(User.id))
            .join(User.role)
            .where(Role.name == RoleName.ADMIN.value)
        )
        or 0
    )
    farmer_profiles = (
        db.scalar(
            select(func.count(BorrowerProfile.id)).where(
                BorrowerProfile.segment == BorrowerSegment.FARMER.value
            )
        )
        or 0
    )
    startup_profiles = (
        db.scalar(
            select(func.count(BorrowerProfile.id)).where(
                BorrowerProfile.segment == BorrowerSegment.STARTUP.value
            )
        )
        or 0
    )

    def _evidence_count(status_value: str) -> int:
        return db.scalar(
            select(func.count(EvidenceRecord.id)).where(EvidenceRecord.status == status_value)
        ) or 0

    borrowers_with_pending = db.scalar(
        select(func.count(func.distinct(EvidenceRecord.borrower_profile_id))).where(
            EvidenceRecord.status == EvidenceStatus.PENDING.value
        )
    ) or 0

    return AdminOverviewResponse(
        pending_reviews=_evidence_count(EvidenceStatus.PENDING.value),
        verified_evidence=_evidence_count(EvidenceStatus.VERIFIED.value),
        rejected_evidence=_evidence_count(EvidenceStatus.REJECTED.value),
        borrowers_with_pending=borrowers_with_pending,
        total_users=total_users,
        active_users=active_users,
        borrower_count=borrower_count,
        admin_count=admin_count,
        farmer_profiles=farmer_profiles,
        startup_profiles=startup_profiles,
    )


@router.get("/users", response_model=list[UserPublic])
def list_users(
    _admin_user: User = Depends(require_role(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> list[UserPublic]:
    """List platform accounts (never exposing password hashes)."""
    users = list(
        db.scalars(
            select(User)
            .options(selectinload(User.role))
            .order_by(User.created_at.desc())
        )
    )
    return [serialize_user_public(user) for user in users]


@router.post(
    "/admins",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
)
def provision_admin(
    payload: AdminCreateRequest,
    _csrf: None = Depends(verify_csrf),
    admin_actor: User = Depends(require_role(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> UserPublic:
    """Allow an existing authorized ADMIN to provision another ADMIN account."""
    normalized_email = normalize_email(str(payload.email))
    existing = db.scalars(select(User).where(User.email == normalized_email)).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    admin_role = db.scalars(
        select(Role).where(Role.name == RoleName.ADMIN.value)
    ).first()
    if admin_role is None:
        seeded = {r.name: r for r in seed_roles(db)}
        admin_role = seeded[RoleName.ADMIN.value]

    admin_user = User(
        id=uuid.uuid4(),
        email=normalized_email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role_id=admin_role.id,
        is_active=True,
    )
    db.add(admin_user)
    record_audit_event(
        db,
        action=AuditAction.ADMIN_CREATED,
        entity_type=AuditEntityType.USER,
        entity_id=admin_user.id,
        actor_user_id=admin_actor.id,
        actor_role=RoleName.ADMIN.value,
        subject_user_id=admin_user.id,
        details={"role": RoleName.ADMIN.value, "via": "admin_api"},
    )
    db.commit()

    created = db.scalars(
        select(User).options(selectinload(User.role)).where(User.id == admin_user.id)
    ).one()
    return serialize_user_public(created)
