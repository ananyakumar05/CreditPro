"""Administrator verification: review queue, borrower oversight and decisions.

A decision is final: the entry becomes VERIFIED or REJECTED and is locked. The
decision, the entry's status change and the audit row are saved in one
transaction. Decisions are refused while the borrower's core consent is
withdrawn (review is paused).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditAction, AuditEntityType
from app.modules.audit.service import record_audit_event
from app.modules.auth.consent import ConsentType, get_user_consent_history, has_active_consent
from app.modules.auth.consent_router import _serialize_consent
from app.modules.auth.models import RoleName, User
from app.modules.borrowers.models import BorrowerProfile
from app.modules.borrowers.router import _serialize_profile
from app.modules.evidence import service as evidence_service
from app.modules.evidence.categories import get_category
from app.modules.evidence.models import EvidenceRecord, EvidenceStatus
from app.modules.verification.models import EvidenceReview, ReviewDecision
from app.modules.verification.schemas import (
    AdminEvidenceResponse,
    AdminReviewInfo,
    BorrowerDetail,
    BorrowerListItem,
    BorrowerListPage,
    BorrowerSummary,
    QueueItem,
    QueuePage,
    StatusCounts,
)

REVIEW_PAUSED_DETAIL = (
    "Review paused: this borrower has withdrawn core processing consent. "
    "Decisions are blocked until consent is restored."
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _consent_active(db: Session, user_id: uuid.UUID) -> bool:
    return has_active_consent(db, user_id=user_id, consent_type=ConsentType.CORE_PLATFORM_PROCESSING)


def borrower_summary(db: Session, profile: BorrowerProfile, user: User) -> BorrowerSummary:
    return BorrowerSummary(
        profile_id=profile.id,
        user_id=user.id,
        entity_name=profile.entity_name,
        segment=profile.segment,
        state=profile.state,
        district=profile.district,
        full_name=user.full_name,
        email=user.email,
        is_synthetic=user.is_synthetic,
        consent_active=_consent_active(db, user.id),
    )


def _status_counts(db: Session, profile_ids: list[uuid.UUID]) -> dict[uuid.UUID, StatusCounts]:
    counts: dict[uuid.UUID, StatusCounts] = {pid: StatusCounts() for pid in profile_ids}
    if not profile_ids:
        return counts
    rows = db.execute(
        select(EvidenceRecord.borrower_profile_id, EvidenceRecord.status, func.count(EvidenceRecord.id))
        .where(EvidenceRecord.borrower_profile_id.in_(profile_ids))
        .group_by(EvidenceRecord.borrower_profile_id, EvidenceRecord.status)
    )
    for profile_id, status_value, count in rows:
        setattr(counts[profile_id], status_value, count)
    return counts


def _load_profile(db: Session, profile_id: uuid.UUID) -> tuple[BorrowerProfile, User]:
    profile = db.get(BorrowerProfile, profile_id)
    user = db.get(User, profile.user_id) if profile else None
    if profile is None or user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Borrower not found.")
    return profile, user


def _load_entry(db: Session, evidence_id: uuid.UUID) -> tuple[EvidenceRecord, BorrowerProfile, User]:
    record = db.get(EvidenceRecord, evidence_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence entry not found.")
    profile, user = _load_profile(db, record.borrower_profile_id)
    return record, profile, user


def _admin_review_info(db: Session, review: EvidenceReview) -> AdminReviewInfo:
    outcome = evidence_service.review_outcome(review)
    reviewer_email = (
        db.scalar(select(User.email).where(User.id == review.reviewer_user_id))
        if review.reviewer_user_id
        else None
    )
    return AdminReviewInfo(**outcome.model_dump(), reviewer_email=reviewer_email)


# ---------------------------------------------------------------------------
# Queries
# ---------------------------------------------------------------------------


def review_queue(
    db: Session,
    *,
    segment: str | None,
    category: str | None,
    limit: int,
    offset: int,
) -> QueuePage:
    base: Select = (
        select(EvidenceRecord, BorrowerProfile, User)
        .join(BorrowerProfile, BorrowerProfile.id == EvidenceRecord.borrower_profile_id)
        .join(User, User.id == BorrowerProfile.user_id)
        .where(EvidenceRecord.status == EvidenceStatus.PENDING.value)
    )
    if segment:
        base = base.where(BorrowerProfile.segment == segment)
    if category:
        base = base.where(EvidenceRecord.category == category)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.execute(
        base.order_by(EvidenceRecord.submitted_at.asc(), EvidenceRecord.id.asc()).limit(limit).offset(offset)
    ).all()
    doc_counts = evidence_service.document_counts(db, [r.id for r, _, _ in rows])
    items = []
    for record, profile, user in rows:
        summary = borrower_summary(db, profile, user)
        definition = get_category(record.category)
        count = doc_counts.get(record.id, 0)
        items.append(
            QueueItem(
                evidence_id=record.id,
                title=record.title,
                category=record.category,
                category_label=definition.label if definition else record.category,
                flow_role=record.flow_role,
                amount=record.amount,
                period_start=record.period_start,
                period_end=record.period_end,
                submitted_at=record.submitted_at,
                document_count=count,
                evidence_basis="DOCUMENT_SUPPORTED" if count else "SELF_DECLARED",
                is_resubmission=record.resubmission_of_id is not None,
                borrower=summary,
                review_paused=not summary.consent_active,
            )
        )
    return QueuePage(items=items, total=total, limit=limit, offset=offset)


def list_borrowers(
    db: Session,
    *,
    search: str | None,
    segment: str | None,
    has_pending: bool | None,
    limit: int,
    offset: int,
) -> BorrowerListPage:
    base: Select = select(BorrowerProfile, User).join(User, User.id == BorrowerProfile.user_id)
    if search:
        pattern = f"%{search.strip()}%"
        base = base.where(
            or_(
                BorrowerProfile.entity_name.ilike(pattern),
                User.full_name.ilike(pattern),
                User.email.ilike(pattern),
                BorrowerProfile.district.ilike(pattern),
            )
        )
    if segment:
        base = base.where(BorrowerProfile.segment == segment)
    if has_pending is not None:
        pending_exists = (
            select(EvidenceRecord.id)
            .where(
                EvidenceRecord.borrower_profile_id == BorrowerProfile.id,
                EvidenceRecord.status == EvidenceStatus.PENDING.value,
            )
            .exists()
        )
        base = base.where(pending_exists if has_pending else ~pending_exists)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.execute(
        base.order_by(BorrowerProfile.created_at.desc(), BorrowerProfile.id).limit(limit).offset(offset)
    ).all()
    profile_ids = [p.id for p, _ in rows]
    counts = _status_counts(db, profile_ids)
    last_submitted = {
        profile_id: latest
        for profile_id, latest in db.execute(
            select(EvidenceRecord.borrower_profile_id, func.max(EvidenceRecord.submitted_at))
            .where(EvidenceRecord.borrower_profile_id.in_(profile_ids))
            .group_by(EvidenceRecord.borrower_profile_id)
        )
    } if profile_ids else {}
    return BorrowerListPage(
        items=[
            BorrowerListItem(
                borrower=borrower_summary(db, profile, user),
                counts=counts[profile.id],
                last_submitted_at=last_submitted.get(profile.id),
            )
            for profile, user in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


def borrower_detail(db: Session, profile_id: uuid.UUID) -> BorrowerDetail:
    profile, user = _load_profile(db, profile_id)
    return BorrowerDetail(
        borrower=borrower_summary(db, profile, user),
        profile=_serialize_profile(profile),
        consents=[_serialize_consent(c) for c in get_user_consent_history(db, user_id=user.id)],
        counts=_status_counts(db, [profile.id])[profile.id],
        account_created_at=user.created_at,
    )


def borrower_evidence(db: Session, profile_id: uuid.UUID):
    profile, _ = _load_profile(db, profile_id)
    records = evidence_service.list_evidence(db, profile)
    counts = evidence_service.document_counts(db, [r.id for r in records])
    return [evidence_service.to_response(db, r, document_count=counts.get(r.id, 0)) for r in records]


def admin_evidence_detail(db: Session, evidence_id: uuid.UUID) -> AdminEvidenceResponse:
    record, profile, user = _load_entry(db, evidence_id)
    summary = borrower_summary(db, profile, user)
    evidence = evidence_service.to_response(db, record, include_links=True)
    # Borrower-facing flags do not apply to administrators.
    evidence.can_edit = evidence.can_withdraw = evidence.can_resubmit = False
    review = db.scalar(select(EvidenceReview).where(EvidenceReview.evidence_id == record.id))
    response = AdminEvidenceResponse(
        evidence=evidence,
        borrower=summary,
        review=_admin_review_info(db, review) if review else None,
        review_paused=not summary.consent_active,
    )
    if record.resubmission_of_id:
        original = db.get(EvidenceRecord, record.resubmission_of_id)
        if original is not None:
            response.original_entry = evidence_service._summary(original)
            original_review = db.scalar(
                select(EvidenceReview).where(EvidenceReview.evidence_id == original.id)
            )
            if original_review is not None:
                response.original_review = _admin_review_info(db, original_review)
    return response


# ---------------------------------------------------------------------------
# Decisions
# ---------------------------------------------------------------------------


def decide(
    db: Session,
    *,
    admin: User,
    evidence_id: uuid.UUID,
    decision: ReviewDecision,
    reason_code: str | None,
    note: str | None,
) -> EvidenceReview:
    # Lock the entry so two administrators cannot decide on it at the same time.
    record = db.scalar(
        select(EvidenceRecord).where(EvidenceRecord.id == evidence_id).with_for_update()
    )
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence entry not found.")
    if record.status != EvidenceStatus.PENDING.value:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This entry is already {record.status.lower()}; decisions are final.",
        )
    profile, _ = _load_profile(db, record.borrower_profile_id)
    if not _consent_active(db, profile.user_id):
        db.rollback()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=REVIEW_PAUSED_DETAIL)

    document_count = evidence_service.document_counts(db, [record.id]).get(record.id, 0)
    basis = "DOCUMENT_SUPPORTED" if document_count else "SELF_DECLARED"
    review = EvidenceReview(
        id=uuid.uuid4(),
        evidence_id=record.id,
        reviewer_user_id=admin.id,
        decision=decision.value,
        reason_code=reason_code,
        note=note,
        evidence_basis=basis,
        document_count_at_review=document_count,
    )
    db.add(review)
    record.status = decision.value
    record.status_changed_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        action=AuditAction.EVIDENCE_VERIFIED
        if decision == ReviewDecision.VERIFIED
        else AuditAction.EVIDENCE_REJECTED,
        entity_type=AuditEntityType.EVIDENCE_RECORD,
        entity_id=record.id,
        actor_user_id=admin.id,
        actor_role=RoleName.ADMIN.value,
        subject_user_id=profile.user_id,
        # The free-text note is not copied into the audit trail.
        details={
            "category": record.category,
            "evidence_basis": basis,
            **({"reason_code": reason_code} if reason_code else {}),
        },
    )
    db.flush()
    after_decision(db, profile=profile, review=review)
    db.commit()
    db.refresh(review)
    return review


def after_decision(db: Session, *, profile: BorrowerProfile, review: EvidenceReview) -> None:
    """Runs inside the decision transaction: store an assessment snapshot if the result changed."""
    from app.modules.assessment.service import record_snapshot_if_changed

    record_snapshot_if_changed(
        db, profile, trigger="VERIFICATION_DECISION", trigger_review_id=review.id
    )
