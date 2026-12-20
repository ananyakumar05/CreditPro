from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.audit.models import AuditAction, AuditEntityType
from app.modules.audit.service import record_audit_event
from app.modules.auth.dependencies import (
    require_active_core_consent,
    require_role,
    verify_csrf,
)
from app.modules.auth.models import RoleName, User
from app.modules.borrowers.models import BorrowerProfile, BorrowerSegment
from app.modules.borrowers.schemas import (
    BorrowerProfileResponse,
    BorrowerProfileUpdateRequest,
    FarmerDetailsSchema,
    FarmerOnboardingRequest,
    StartupDetailsSchema,
    StartupOnboardingRequest,
)

router = APIRouter(prefix="/api/v1/borrowers", tags=["borrowers"])


def _serialize_profile(profile: BorrowerProfile) -> BorrowerProfileResponse:
    return BorrowerProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        segment=profile.segment,
        entity_name=profile.entity_name,
        state=profile.state,
        district=profile.district,
        primary_activity=profile.primary_activity,
        years_active=profile.years_active,
        segment_details=profile.segment_details,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def _create_profile(
    db: Session,
    *,
    user: User,
    segment: BorrowerSegment,
    entity_name: str,
    state: str,
    district: str,
    primary_activity: str,
    years_active: int,
    segment_details: dict[str, object],
) -> BorrowerProfileResponse:
    existing = db.scalars(
        select(BorrowerProfile).where(BorrowerProfile.user_id == user.id)
    ).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Borrower profile already exists for this account.",
        )

    profile = BorrowerProfile(
        id=uuid.uuid4(),
        user_id=user.id,
        segment=segment.value,
        entity_name=entity_name,
        state=state,
        district=district,
        primary_activity=primary_activity,
        years_active=years_active,
        segment_details=dict(segment_details),
    )
    db.add(profile)
    record_audit_event(
        db,
        action=AuditAction.PROFILE_CREATED,
        entity_type=AuditEntityType.BORROWER_PROFILE,
        entity_id=profile.id,
        actor_user_id=user.id,
        actor_role=RoleName.BORROWER.value,
        subject_user_id=user.id,
        details={"segment": segment.value},
    )
    db.commit()
    db.refresh(profile)
    return _serialize_profile(profile)


@router.get("/me", response_model=BorrowerProfileResponse)
def get_my_borrower_profile(
    current_user: User = Depends(require_role(RoleName.BORROWER)),
    db: Session = Depends(get_db),
) -> BorrowerProfileResponse:
    """Return the authenticated borrower's profile."""
    profile = db.scalars(
        select(BorrowerProfile).where(BorrowerProfile.user_id == current_user.id)
    ).first()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Borrower profile has not been completed yet.",
        )
    return _serialize_profile(profile)


@router.post(
    "/onboarding/farmer",
    response_model=BorrowerProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def onboard_farmer(
    payload: FarmerOnboardingRequest,
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(require_active_core_consent),
    db: Session = Depends(get_db),
) -> BorrowerProfileResponse:
    """Create a FARMER borrower profile after active core consent is confirmed."""
    return _create_profile(
        db,
        user=current_user,
        segment=BorrowerSegment.FARMER,
        entity_name=payload.entity_name,
        state=payload.state,
        district=payload.district,
        primary_activity=payload.primary_activity,
        years_active=payload.years_active,
        segment_details=payload.details.model_dump(),
    )


@router.post(
    "/onboarding/startup",
    response_model=BorrowerProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def onboard_startup(
    payload: StartupOnboardingRequest,
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(require_active_core_consent),
    db: Session = Depends(get_db),
) -> BorrowerProfileResponse:
    """Create a STARTUP borrower profile after active core consent is confirmed."""
    return _create_profile(
        db,
        user=current_user,
        segment=BorrowerSegment.STARTUP,
        entity_name=payload.entity_name,
        state=payload.state,
        district=payload.district,
        primary_activity=payload.sector,
        years_active=payload.years_active,
        segment_details=payload.details.model_dump(),
    )


@router.put("/me", response_model=BorrowerProfileResponse)
def update_my_borrower_profile(
    payload: BorrowerProfileUpdateRequest,
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(require_active_core_consent),
    db: Session = Depends(get_db),
) -> BorrowerProfileResponse:
    """Update borrower profile details within the borrower's existing segment.

    Requires active core consent; the segment cannot be changed after onboarding.
    """
    profile = db.scalars(
        select(BorrowerProfile).where(BorrowerProfile.user_id == current_user.id)
    ).first()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Borrower profile not found.",
        )

    details_schema = (
        FarmerDetailsSchema
        if profile.segment == BorrowerSegment.FARMER.value
        else StartupDetailsSchema
    )
    try:
        validated_details = details_schema.model_validate(payload.segment_details)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc

    new_values: dict[str, object] = {
        "entity_name": payload.entity_name,
        "state": payload.state,
        "district": payload.district,
        "primary_activity": payload.primary_activity,
        "years_active": payload.years_active,
        "segment_details": validated_details.model_dump(),
    }
    # Only field *names* are audited, never the values (they may be personal data).
    changed_fields = sorted(
        name for name, value in new_values.items() if getattr(profile, name) != value
    )
    for name, value in new_values.items():
        setattr(profile, name, value)
    if changed_fields:
        record_audit_event(
            db,
            action=AuditAction.PROFILE_UPDATED,
            entity_type=AuditEntityType.BORROWER_PROFILE,
            entity_id=profile.id,
            actor_user_id=current_user.id,
            actor_role=RoleName.BORROWER.value,
            subject_user_id=current_user.id,
            details={"changed_fields": changed_fields},
        )
    db.commit()
    db.refresh(profile)
    return _serialize_profile(profile)
