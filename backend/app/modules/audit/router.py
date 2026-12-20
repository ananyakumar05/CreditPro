from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.audit.models import AuditAction, AuditLog
from app.modules.audit.schemas import AuditLogEntry, AuditLogPage
from app.modules.auth.dependencies import require_role
from app.modules.auth.models import RoleName, User

router = APIRouter(prefix="/api/v1/admin/audit-logs", tags=["audit"])


@router.get("", response_model=AuditLogPage)
def list_audit_logs(
    subject_user_id: uuid.UUID | None = None,
    action: AuditAction | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _admin: User = Depends(require_role(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> AuditLogPage:
    """Read-only, newest-first view of the append-only audit trail (ADMIN only)."""
    filters = []
    if subject_user_id is not None:
        filters.append(AuditLog.subject_user_id == subject_user_id)
    if action is not None:
        filters.append(AuditLog.action == action.value)

    total = db.scalar(select(func.count(AuditLog.id)).where(*filters)) or 0
    rows = list(
        db.scalars(
            select(AuditLog)
            .where(*filters)
            .order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc())
            .limit(limit)
            .offset(offset)
        )
    )

    user_ids = {
        uid for row in rows for uid in (row.actor_user_id, row.subject_user_id) if uid
    }
    emails: dict[uuid.UUID, str] = {}
    if user_ids:
        emails = {
            user_id: email
            for user_id, email in db.execute(
                select(User.id, User.email).where(User.id.in_(user_ids))
            )
        }

    return AuditLogPage(
        items=[
            AuditLogEntry(
                id=row.id,
                occurred_at=row.occurred_at,
                action=row.action,
                entity_type=row.entity_type,
                entity_id=row.entity_id,
                actor_user_id=row.actor_user_id,
                actor_role=row.actor_role,
                actor_email=emails.get(row.actor_user_id) if row.actor_user_id else None,
                subject_user_id=row.subject_user_id,
                subject_email=(
                    emails.get(row.subject_user_id) if row.subject_user_id else None
                ),
                details=row.details,
            )
            for row in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )
