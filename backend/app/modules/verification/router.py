from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import require_role, verify_csrf
from app.modules.auth.models import RoleName, User
from app.modules.borrowers.models import BorrowerSegment
from app.modules.evidence.categories import (
    CATEGORIES,
    FLOW_ROLE_EXPLANATIONS,
    build_field_specs,
)
from app.modules.evidence.schemas import CategorySpec, EvidenceResponse, FieldSpec
from app.modules.verification import service
from app.modules.verification.models import (
    REJECTION_REASON_LABELS,
    ReviewDecision,
)
from app.modules.verification.schemas import (
    AdminEvidenceResponse,
    BorrowerDetail,
    BorrowerListPage,
    QueuePage,
    RejectionReasonOption,
    RejectRequest,
    VerifyRequest,
)

router = APIRouter(prefix="/api/v1/admin", tags=["verification"])
require_admin = require_role(RoleName.ADMIN)


@router.get("/review-queue", response_model=QueuePage)
def get_review_queue(
    segment: BorrowerSegment | None = None,
    category: str | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> QueuePage:
    """PENDING entries, oldest first. Entries of borrowers without consent are marked paused."""
    return service.review_queue(
        db, segment=segment.value if segment else None, category=category, limit=limit, offset=offset
    )


@router.get("/borrowers", response_model=BorrowerListPage)
def get_borrowers(
    search: str | None = Query(default=None, max_length=100),
    segment: BorrowerSegment | None = None,
    has_pending: bool | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BorrowerListPage:
    return service.list_borrowers(
        db,
        search=search,
        segment=segment.value if segment else None,
        has_pending=has_pending,
        limit=limit,
        offset=offset,
    )


@router.get("/borrowers/{profile_id}", response_model=BorrowerDetail)
def get_borrower(
    profile_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BorrowerDetail:
    return service.borrower_detail(db, profile_id)


@router.get("/borrowers/{profile_id}/evidence", response_model=list[EvidenceResponse])
def get_borrower_evidence(
    profile_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[EvidenceResponse]:
    return service.borrower_evidence(db, profile_id)


@router.get("/evidence-categories", response_model=list[CategorySpec])
def get_all_categories(_admin: User = Depends(require_admin)) -> list[CategorySpec]:
    """All categories across segments (labels and field specs for review screens)."""
    return [
        CategorySpec(
            code=d.code,
            label=d.label,
            description=d.description,
            flow_role=d.flow_role.value,
            flow_role_explanation=FLOW_ROLE_EXPLANATIONS[d.flow_role],
            group=d.group.value,
            amount_required=d.amount_required,
            amount_label=d.amount_label,
            period_hint=d.period_hint,
            allows_future_period_end=d.allows_future_period_end,
            details_version=d.details_version,
            fields=[FieldSpec(**spec) for spec in build_field_specs(d.details_model)],
        )
        for d in CATEGORIES.values()
    ]


@router.get("/rejection-reasons", response_model=list[RejectionReasonOption])
def get_rejection_reasons(_admin: User = Depends(require_admin)) -> list[RejectionReasonOption]:
    return [RejectionReasonOption(code=code.value, label=label) for code, label in REJECTION_REASON_LABELS.items()]


@router.get("/evidence/{evidence_id}", response_model=AdminEvidenceResponse)
def get_evidence_for_review(
    evidence_id: uuid.UUID,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminEvidenceResponse:
    return service.admin_evidence_detail(db, evidence_id)


@router.post("/evidence/{evidence_id}/verify", response_model=AdminEvidenceResponse)
def verify_evidence(
    evidence_id: uuid.UUID,
    payload: VerifyRequest,
    _csrf: None = Depends(verify_csrf),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminEvidenceResponse:
    """Mark a PENDING entry VERIFIED (final). Optional note."""
    service.decide(
        db,
        admin=admin,
        evidence_id=evidence_id,
        decision=ReviewDecision.VERIFIED,
        reason_code=None,
        note=payload.note,
    )
    return service.admin_evidence_detail(db, evidence_id)


@router.post("/evidence/{evidence_id}/reject", response_model=AdminEvidenceResponse)
def reject_evidence(
    evidence_id: uuid.UUID,
    payload: RejectRequest,
    _csrf: None = Depends(verify_csrf),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminEvidenceResponse:
    """Mark a PENDING entry REJECTED (final). A reason code and an explanation are required."""
    service.decide(
        db,
        admin=admin,
        evidence_id=evidence_id,
        decision=ReviewDecision.REJECTED,
        reason_code=payload.reason_code.value,
        note=payload.note,
    )
    return service.admin_evidence_detail(db, evidence_id)
