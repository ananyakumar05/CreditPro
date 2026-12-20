from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.assessment import service
from app.modules.assessment.schemas import (
    AdminAssessmentView,
    AssessmentResult,
    ProfileProgress,
    SnapshotDetail,
    SnapshotSummary,
)
from app.modules.auth.consent import ConsentType, has_active_consent
from app.modules.auth.dependencies import require_role
from app.modules.auth.models import RoleName, User
from app.modules.borrowers.dependencies import (
    get_consented_borrower_profile,
    get_current_borrower_profile,
)
from app.modules.borrowers.models import BorrowerProfile

router = APIRouter(tags=["assessment"])

NO_NEW_ASSESSMENT_DETAIL = (
    "No new assessment is produced while the borrower's core processing consent is withdrawn. "
    "Earlier snapshots remain available."
)


@router.get("/api/v1/assessment/me", response_model=AssessmentResult)
def get_my_assessment(
    profile: BorrowerProfile = Depends(get_consented_borrower_profile),
    db: Session = Depends(get_db),
) -> AssessmentResult:
    """Live rule-based assessment (requires active core consent). Experimental; not a credit score."""
    return service.compute(db, profile)


@router.get("/api/v1/assessment/me/snapshots", response_model=list[SnapshotSummary])
def get_my_snapshots(
    profile: BorrowerProfile = Depends(get_current_borrower_profile),
    db: Session = Depends(get_db),
) -> list[SnapshotSummary]:
    """Dated snapshots saved when verification decisions changed the result."""
    return service.list_snapshots(db, profile)


@router.get("/api/v1/assessment/me/snapshots/{snapshot_id}", response_model=SnapshotDetail)
def get_my_snapshot(
    snapshot_id: uuid.UUID,
    profile: BorrowerProfile = Depends(get_current_borrower_profile),
    db: Session = Depends(get_db),
) -> SnapshotDetail:
    detail = service.get_snapshot(db, profile, snapshot_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found.")
    return detail


@router.get("/api/v1/borrowers/me/progress", response_model=ProfileProgress)
def get_my_progress(
    profile: BorrowerProfile = Depends(get_current_borrower_profile),
    db: Session = Depends(get_db),
) -> ProfileProgress:
    """Checklist of what is covered, pending and missing, with next steps."""
    consent_active = has_active_consent(
        db, user_id=profile.user_id, consent_type=ConsentType.CORE_PLATFORM_PROCESSING
    )
    return service.progress(db, profile, consent_active=consent_active)


@router.get("/api/v1/admin/borrowers/{profile_id}/assessment", response_model=AdminAssessmentView)
def get_borrower_assessment(
    profile_id: uuid.UUID,
    _admin: User = Depends(require_role(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminAssessmentView:
    profile = db.get(BorrowerProfile, profile_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Borrower not found.")
    consent_active = has_active_consent(
        db, user_id=profile.user_id, consent_type=ConsentType.CORE_PLATFORM_PROCESSING
    )
    return AdminAssessmentView(
        live=service.compute(db, profile) if consent_active else None,
        live_unavailable_reason=None if consent_active else NO_NEW_ASSESSMENT_DETAIL,
        snapshots=service.list_snapshots(db, profile),
    )


@router.get(
    "/api/v1/admin/borrowers/{profile_id}/assessment/snapshots/{snapshot_id}",
    response_model=SnapshotDetail,
)
def get_borrower_snapshot(
    profile_id: uuid.UUID,
    snapshot_id: uuid.UUID,
    _admin: User = Depends(require_role(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> SnapshotDetail:
    profile = db.get(BorrowerProfile, profile_id)
    detail = service.get_snapshot(db, profile, snapshot_id) if profile else None
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found.")
    return detail
