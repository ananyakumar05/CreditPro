from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.consent import (
    CONSENT_POLICIES,
    get_user_consent_history,
    record_consent_decision,
    revoke_consent,
)
from app.modules.auth.dependencies import get_current_user, verify_csrf
from app.modules.auth.models import ConsentRecord, User
from app.modules.auth.schemas import (
    ConsentDecisionRequest,
    ConsentPolicyItem,
    ConsentRecordResponse,
)

router = APIRouter(prefix="/api/v1/consent", tags=["consent"])


def _serialize_consent(record: ConsentRecord) -> ConsentRecordResponse:
    return ConsentRecordResponse(
        id=record.id,
        user_id=record.user_id,
        consent_type=record.consent_type,
        policy_version=record.policy_version,
        granted=record.granted,
        is_active=record.is_active,
        purpose=record.purpose,
        granted_at=record.granted_at,
        revoked_at=record.revoked_at,
        created_at=record.created_at,
    )


@router.get("/policy", response_model=list[ConsentPolicyItem])
def get_consent_policies() -> list[ConsentPolicyItem]:
    """Return current platform consent policies and required vs. optional metadata."""
    return [ConsentPolicyItem(**policy) for policy in CONSENT_POLICIES.values()]


@router.get("/me", response_model=list[ConsentRecordResponse])
def list_my_consents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConsentRecordResponse]:
    """Return chronological consent history for the current user."""
    records = get_user_consent_history(db, user_id=current_user.id)
    return [_serialize_consent(record) for record in records]


@router.post(
    "",
    response_model=ConsentRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_consent_decision(
    payload: ConsentDecisionRequest,
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConsentRecordResponse:
    """Record explicit consent grant or optional decline while preserving history."""
    try:
        record = record_consent_decision(
            db,
            user_id=current_user.id,
            consent_type=payload.consent_type,
            policy_version=payload.policy_version,
            granted=payload.granted,
            actor_role=current_user.role.name,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return _serialize_consent(record)


@router.post("/{consent_id}/revoke", response_model=ConsentRecordResponse)
def withdraw_consent(
    consent_id: uuid.UUID,
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConsentRecordResponse:
    """Withdraw an active consent belonging to the authenticated user."""
    try:
        record = revoke_consent(
            db,
            consent_record_id=consent_id,
            user_id=current_user.id,
            actor_role=current_user.role.name,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return _serialize_consent(record)
