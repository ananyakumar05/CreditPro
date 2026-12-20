"""Evidence business rules: validation, creation, editing and withdrawal.

Every function that changes data records its audit event before committing,
so the change and its audit row are saved in one transaction.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditAction, AuditEntityType
from app.modules.audit.service import record_audit_event
from app.modules.auth.models import RoleName, User
from app.modules.borrowers.models import BorrowerProfile
from app.modules.evidence.categories import CategoryDefinition, get_category
from app.modules.evidence.models import EvidenceDocument, EvidenceRecord, EvidenceStatus
from app.modules.verification.models import (
    REJECTION_REASON_LABELS,
    EvidenceReview,
    RejectionReason,
)
from app.modules.evidence.schemas import (
    DocumentResponse,
    ReviewOutcome,
    EvidenceCreateRequest,
    EvidenceResponse,
    EvidenceUpdateRequest,
    InvoicePaymentSummary,
    LinkedEvidenceSummary,
)

EARLIEST_PERIOD_START = date(2000, 1, 1)
MAX_PERIOD_DAYS = 366
MAX_FUTURE_DAYS = 366  # only for categories that allow an expected end date (crop cycles)

# Statuses whose entries still count as live evidence (for links and coverage).
LIVE_STATUSES = (EvidenceStatus.PENDING.value, EvidenceStatus.VERIFIED.value)

INVOICE_COVERAGE_NOTE = (
    "Coverage is based on customer payments you linked to this invoice entry, "
    "including payments still pending verification. Invoices are business activity; "
    "only payments received count as income."
)


def _unprocessable(errors: list[dict[str, Any]]) -> HTTPException:
    return HTTPException(status_code=422, detail=errors)


def _error(loc: list[str], msg: str) -> dict[str, Any]:
    return {"loc": ["body", *loc], "msg": msg, "type": "value_error"}


def _today() -> date:
    return datetime.now(timezone.utc).date()


def resolve_category_for_profile(code: str, profile: BorrowerProfile) -> CategoryDefinition:
    definition = get_category(code)
    if definition is None or profile.segment not in {s.value for s in definition.segments}:
        raise _unprocessable(
            [_error(["category"], f"'{code}' is not an evidence category for your segment.")]
        )
    return definition


def _validate_details(
    definition: CategoryDefinition, raw_details: dict[str, Any]
) -> dict[str, Any]:
    try:
        validated = definition.details_model.model_validate(raw_details)
    except ValidationError as exc:
        labels = {
            name: (field.title or name) for name, field in definition.details_model.model_fields.items()
        }
        errors = []
        for err in exc.errors():
            field_name = str(err["loc"][0]) if err["loc"] else "details"
            label = labels.get(field_name, field_name)
            errors.append(_error(["details", field_name], f"{label}: {err['msg']}"))
        raise _unprocessable(errors) from exc
    return validated.model_dump(mode="json")


def _validate_common(
    definition: CategoryDefinition,
    payload: EvidenceCreateRequest | EvidenceUpdateRequest,
) -> None:
    errors: list[dict[str, Any]] = []
    today = _today()
    if payload.period_end < payload.period_start:
        errors.append(_error(["period_end"], "Period end must be on or after period start."))
    if payload.period_start < EARLIEST_PERIOD_START:
        errors.append(_error(["period_start"], "Period start must be in the year 2000 or later."))
    if payload.period_start > today:
        errors.append(_error(["period_start"], "Period start cannot be in the future."))
    latest_end = today + timedelta(days=MAX_FUTURE_DAYS) if definition.allows_future_period_end else today
    if payload.period_end > latest_end:
        errors.append(
            _error(
                ["period_end"],
                "Period end cannot be in the future."
                if not definition.allows_future_period_end
                else "Expected end date can be at most one year ahead.",
            )
        )
    if (payload.period_end - payload.period_start).days > MAX_PERIOD_DAYS:
        errors.append(
            _error(["period_end"], "One entry can cover at most 12 months; split longer periods.")
        )
    if definition.amount_required and (payload.amount is None or payload.amount <= 0):
        errors.append(_error(["amount"], f"{definition.amount_label} is required and must be above 0."))
    if errors:
        raise _unprocessable(errors)


def _validate_invoice_link(
    db: Session, profile: BorrowerProfile, details: dict[str, Any], self_id: uuid.UUID | None
) -> None:
    invoice_id = details.get("invoice_evidence_id")
    if not invoice_id:
        return
    invoice = db.get(EvidenceRecord, uuid.UUID(str(invoice_id)))
    if (
        invoice is None
        or invoice.borrower_profile_id != profile.id
        or invoice.category != "SALES_INVOICE"
        or invoice.id == self_id
    ):
        raise _unprocessable(
            [_error(["details", "invoice_evidence_id"], "Linked invoice entry was not found.")]
        )
    if invoice.status not in LIVE_STATUSES:
        raise _unprocessable(
            [
                _error(
                    ["details", "invoice_evidence_id"],
                    "You can only link a payment to a pending or verified invoice entry.",
                )
            ]
        )


def validate_payload(
    db: Session,
    profile: BorrowerProfile,
    definition: CategoryDefinition,
    payload: EvidenceCreateRequest | EvidenceUpdateRequest,
    *,
    self_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """Validate common fields, then category details; return normalised details."""
    _validate_common(definition, payload)
    details = _validate_details(definition, payload.details)
    _validate_invoice_link(db, profile, details, self_id)
    return details


def get_owned_evidence(
    db: Session, profile: BorrowerProfile, evidence_id: uuid.UUID
) -> EvidenceRecord:
    """Return the borrower's own record, or 404 (never reveal other borrowers' IDs)."""
    record = db.get(EvidenceRecord, evidence_id)
    if record is None or record.borrower_profile_id != profile.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence entry not found.")
    return record


def _require_pending(record: EvidenceRecord, action: str) -> None:
    if record.status != EvidenceStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Only pending entries can be {action}. This entry is "
                f"{record.status.lower()} and is locked."
            ),
        )


def _audit(
    db: Session,
    *,
    action: AuditAction,
    record: EvidenceRecord,
    user: User,
    details: dict[str, Any],
) -> None:
    record_audit_event(
        db,
        action=action,
        entity_type=AuditEntityType.EVIDENCE_RECORD,
        entity_id=record.id,
        actor_user_id=user.id,
        actor_role=RoleName.BORROWER.value,
        subject_user_id=user.id,
        details=details,
    )


def create_evidence(
    db: Session, profile: BorrowerProfile, user: User, payload: EvidenceCreateRequest
) -> EvidenceRecord:
    definition = resolve_category_for_profile(payload.category, profile)
    details = validate_payload(db, profile, definition, payload)
    record = EvidenceRecord(
        id=uuid.uuid4(),
        borrower_profile_id=profile.id,
        submitted_by_user_id=user.id,
        category=definition.code,
        details_schema_version=definition.details_version,
        title=payload.title,
        description=payload.description,
        period_start=payload.period_start,
        period_end=payload.period_end,
        amount=payload.amount,
        flow_role=definition.flow_role.value,
        details=details,
        status=EvidenceStatus.PENDING.value,
    )
    db.add(record)
    _audit(
        db,
        action=AuditAction.EVIDENCE_SUBMITTED,
        record=record,
        user=user,
        details={"category": definition.code, "flow_role": definition.flow_role.value},
    )
    db.commit()
    db.refresh(record)
    return record


def update_evidence(
    db: Session,
    profile: BorrowerProfile,
    user: User,
    record: EvidenceRecord,
    payload: EvidenceUpdateRequest,
) -> EvidenceRecord:
    _require_pending(record, "edited")
    definition = resolve_category_for_profile(record.category, profile)
    details = validate_payload(db, profile, definition, payload, self_id=record.id)
    new_values: dict[str, Any] = {
        "title": payload.title,
        "description": payload.description,
        "period_start": payload.period_start,
        "period_end": payload.period_end,
        "amount": payload.amount,
        "details": details,
    }
    changed = sorted(name for name, value in new_values.items() if getattr(record, name) != value)
    if not changed:
        return record
    for name, value in new_values.items():
        setattr(record, name, value)
    record.details_schema_version = definition.details_version
    # Field names only: values may be personal or financial data.
    _audit(
        db,
        action=AuditAction.EVIDENCE_UPDATED,
        record=record,
        user=user,
        details={"category": record.category, "changed_fields": changed},
    )
    db.commit()
    db.refresh(record)
    return record


def withdraw_evidence(db: Session, user: User, record: EvidenceRecord) -> EvidenceRecord:
    _require_pending(record, "withdrawn")
    record.status = EvidenceStatus.WITHDRAWN.value
    record.status_changed_at = datetime.now(timezone.utc)
    _audit(
        db,
        action=AuditAction.EVIDENCE_WITHDRAWN,
        record=record,
        user=user,
        details={"category": record.category},
    )
    db.commit()
    db.refresh(record)
    return record


def list_evidence(
    db: Session,
    profile: BorrowerProfile,
    *,
    status_filter: str | None = None,
    category: str | None = None,
) -> list[EvidenceRecord]:
    stmt = select(EvidenceRecord).where(EvidenceRecord.borrower_profile_id == profile.id)
    if status_filter:
        stmt = stmt.where(EvidenceRecord.status == status_filter)
    if category:
        stmt = stmt.where(EvidenceRecord.category == category)
    stmt = stmt.order_by(EvidenceRecord.submitted_at.desc(), EvidenceRecord.id.desc())
    return list(db.scalars(stmt))


def _summary(record: EvidenceRecord) -> LinkedEvidenceSummary:
    return LinkedEvidenceSummary(
        id=record.id,
        category=record.category,
        title=record.title,
        amount=record.amount,
        status=record.status,
    )


def _invoice_payments(db: Session, record: EvidenceRecord) -> InvoicePaymentSummary:
    payments = list(
        db.scalars(
            select(EvidenceRecord)
            .where(
                EvidenceRecord.borrower_profile_id == record.borrower_profile_id,
                EvidenceRecord.category == "CUSTOMER_PAYMENT",
                EvidenceRecord.details["invoice_evidence_id"].astext == str(record.id),
            )
            .order_by(EvidenceRecord.period_start)
        )
    )
    live_total = sum(
        (p.amount or Decimal("0") for p in payments if p.status in LIVE_STATUSES), Decimal("0")
    )
    if live_total <= 0:
        coverage = "NO_LINKED_PAYMENTS"
    elif record.amount is not None and live_total >= record.amount:
        coverage = "FULLY_PAID"
    else:
        coverage = "PARTLY_PAID"
    return InvoicePaymentSummary(
        linked_payments=[_summary(p) for p in payments],
        linked_amount=live_total,
        coverage=coverage,
        note=INVOICE_COVERAGE_NOTE,
    )


def review_outcome(review: EvidenceReview) -> ReviewOutcome:
    label = None
    if review.reason_code:
        try:
            label = REJECTION_REASON_LABELS[RejectionReason(review.reason_code)]
        except ValueError:
            label = review.reason_code
    return ReviewOutcome(
        decision=review.decision,
        reason_code=review.reason_code,
        reason_label=label,
        note=review.note,
        evidence_basis=review.evidence_basis,
        decided_at=review.decided_at,
    )


def resubmit_evidence(
    db: Session,
    profile: BorrowerProfile,
    user: User,
    original: EvidenceRecord,
    payload: EvidenceUpdateRequest,
) -> EvidenceRecord:
    """Create a corrected PENDING entry from a REJECTED one, keeping a link to it."""
    if original.status != EvidenceStatus.REJECTED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only rejected entries can be resubmitted.",
        )
    db.execute(
        select(EvidenceRecord.id).where(EvidenceRecord.id == original.id).with_for_update()
    )
    if db.scalar(select(EvidenceRecord.id).where(EvidenceRecord.resubmission_of_id == original.id)):
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This entry has already been resubmitted.",
        )
    definition = resolve_category_for_profile(original.category, profile)
    details = validate_payload(db, profile, definition, payload)
    record = EvidenceRecord(
        id=uuid.uuid4(),
        borrower_profile_id=profile.id,
        submitted_by_user_id=user.id,
        category=definition.code,
        details_schema_version=definition.details_version,
        title=payload.title,
        description=payload.description,
        period_start=payload.period_start,
        period_end=payload.period_end,
        amount=payload.amount,
        flow_role=definition.flow_role.value,
        details=details,
        status=EvidenceStatus.PENDING.value,
        resubmission_of_id=original.id,
    )
    db.add(record)
    _audit(
        db,
        action=AuditAction.EVIDENCE_RESUBMITTED,
        record=record,
        user=user,
        details={"category": definition.code, "resubmission_of": str(original.id)},
    )
    db.commit()
    db.refresh(record)
    return record


def document_counts(db: Session, evidence_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    """Document count per evidence entry, in one query (avoids N+1 in lists)."""
    if not evidence_ids:
        return {}
    rows = db.execute(
        select(EvidenceDocument.evidence_id, func.count(EvidenceDocument.id))
        .where(EvidenceDocument.evidence_id.in_(evidence_ids))
        .group_by(EvidenceDocument.evidence_id)
    )
    return {evidence_id: count for evidence_id, count in rows}


def document_response(document: EvidenceDocument, *, possible_duplicate: bool = False) -> DocumentResponse:
    return DocumentResponse(
        id=document.id,
        evidence_id=document.evidence_id,
        original_filename=document.original_filename,
        content_type=document.content_type,
        size_bytes=document.size_bytes,
        uploaded_at=document.uploaded_at,
        possible_duplicate=possible_duplicate,
    )


def to_response(
    db: Session,
    record: EvidenceRecord,
    *,
    include_links: bool = False,
    document_count: int | None = None,
) -> EvidenceResponse:
    definition = get_category(record.category)
    documents: list[EvidenceDocument] | None = None
    if include_links:
        documents = list(
            db.scalars(
                select(EvidenceDocument)
                .where(EvidenceDocument.evidence_id == record.id)
                .order_by(EvidenceDocument.uploaded_at, EvidenceDocument.id)
            )
        )
        document_count = len(documents)
    elif document_count is None:
        document_count = document_counts(db, [record.id]).get(record.id, 0)
    is_pending = record.status == EvidenceStatus.PENDING.value
    response = EvidenceResponse(
        id=record.id,
        borrower_profile_id=record.borrower_profile_id,
        category=record.category,
        category_label=definition.label if definition else record.category,
        flow_role=record.flow_role,
        title=record.title,
        description=record.description,
        period_start=record.period_start,
        period_end=record.period_end,
        amount=record.amount,
        currency=record.currency,
        details=record.details,
        details_schema_version=record.details_schema_version,
        status=record.status,
        evidence_basis="DOCUMENT_SUPPORTED" if document_count > 0 else "SELF_DECLARED",
        document_count=document_count,
        resubmission_of_id=record.resubmission_of_id,
        submitted_at=record.submitted_at,
        status_changed_at=record.status_changed_at,
        updated_at=record.updated_at,
        can_edit=is_pending,
        can_withdraw=is_pending,
    )
    if record.status == EvidenceStatus.REJECTED.value:
        response.resubmitted_as_id = db.scalar(
            select(EvidenceRecord.id).where(EvidenceRecord.resubmission_of_id == record.id)
        )
        response.can_resubmit = response.resubmitted_as_id is None
    if documents is not None:
        response.documents = [document_response(d) for d in documents]
    if include_links and record.status in (EvidenceStatus.VERIFIED.value, EvidenceStatus.REJECTED.value):
        review = db.scalar(select(EvidenceReview).where(EvidenceReview.evidence_id == record.id))
        if review is not None:
            response.review = review_outcome(review)
    if include_links:
        invoice_id = record.details.get("invoice_evidence_id")
        if record.category == "CUSTOMER_PAYMENT" and invoice_id:
            invoice = db.get(EvidenceRecord, uuid.UUID(str(invoice_id)))
            if invoice is not None and invoice.borrower_profile_id == record.borrower_profile_id:
                response.linked_invoice = _summary(invoice)
        if record.category == "SALES_INVOICE":
            response.invoice_payments = _invoice_payments(db, record)
    return response

