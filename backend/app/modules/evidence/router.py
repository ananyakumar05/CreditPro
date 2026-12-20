from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import require_role, verify_csrf
from app.modules.auth.models import RoleName, User
from app.modules.borrowers.dependencies import (
    get_consented_borrower_profile,
    get_current_borrower_profile,
)
from app.modules.borrowers.models import BorrowerProfile
from app.core.config import settings
from app.modules.evidence import documents, service
from app.modules.evidence.categories import (
    FLOW_ROLE_EXPLANATIONS,
    build_field_specs,
    categories_for_segment,
)
from app.modules.evidence.models import EvidenceStatus
from app.modules.evidence.schemas import (
    CategorySpec,
    DocumentResponse,
    EvidenceCreateRequest,
    EvidenceResponse,
    EvidenceUpdateRequest,
    FieldSpec,
)

router = APIRouter(prefix="/api/v1/evidence", tags=["evidence"])


@router.get("/categories", response_model=list[CategorySpec])
def list_categories(
    profile: BorrowerProfile = Depends(get_current_borrower_profile),
) -> list[CategorySpec]:
    """Evidence categories available to the borrower's segment, with form field specs."""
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
        for d in categories_for_segment(profile.segment)
    ]


@router.get("", response_model=list[EvidenceResponse])
def list_my_evidence(
    status_filter: EvidenceStatus | None = Query(default=None, alias="status"),
    category: str | None = None,
    profile: BorrowerProfile = Depends(get_current_borrower_profile),
    db: Session = Depends(get_db),
) -> list[EvidenceResponse]:
    """The borrower's own evidence, newest first. Readable even if consent is withdrawn."""
    records = service.list_evidence(
        db,
        profile,
        status_filter=status_filter.value if status_filter else None,
        category=category,
    )
    counts = service.document_counts(db, [r.id for r in records])
    return [service.to_response(db, r, document_count=counts.get(r.id, 0)) for r in records]


@router.post("", response_model=EvidenceResponse, status_code=status.HTTP_201_CREATED)
def submit_evidence(
    payload: EvidenceCreateRequest,
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(require_role(RoleName.BORROWER)),
    profile: BorrowerProfile = Depends(get_consented_borrower_profile),
    db: Session = Depends(get_db),
) -> EvidenceResponse:
    """Submit a new evidence entry (requires active core consent). Starts as PENDING."""
    record = service.create_evidence(db, profile, current_user, payload)
    return service.to_response(db, record, include_links=True)


@router.get("/{evidence_id}", response_model=EvidenceResponse)
def get_my_evidence(
    evidence_id: uuid.UUID,
    profile: BorrowerProfile = Depends(get_current_borrower_profile),
    db: Session = Depends(get_db),
) -> EvidenceResponse:
    record = service.get_owned_evidence(db, profile, evidence_id)
    return service.to_response(db, record, include_links=True)


@router.put("/{evidence_id}", response_model=EvidenceResponse)
def edit_evidence(
    evidence_id: uuid.UUID,
    payload: EvidenceUpdateRequest,
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(require_role(RoleName.BORROWER)),
    profile: BorrowerProfile = Depends(get_consented_borrower_profile),
    db: Session = Depends(get_db),
) -> EvidenceResponse:
    """Edit a PENDING entry (requires active core consent). Category cannot change."""
    record = service.get_owned_evidence(db, profile, evidence_id)
    record = service.update_evidence(db, profile, current_user, record, payload)
    return service.to_response(db, record, include_links=True)


@router.post(
    "/{evidence_id}/resubmit",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
)
def resubmit_evidence(
    evidence_id: uuid.UUID,
    payload: EvidenceUpdateRequest,
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(require_role(RoleName.BORROWER)),
    profile: BorrowerProfile = Depends(get_consented_borrower_profile),
    db: Session = Depends(get_db),
) -> EvidenceResponse:
    """Resubmit a corrected version of a REJECTED entry (same category; new PENDING entry).

    Documents are not copied; attach supporting documents to the new entry.
    """
    original = service.get_owned_evidence(db, profile, evidence_id)
    record = service.resubmit_evidence(db, profile, current_user, original, payload)
    return service.to_response(db, record, include_links=True)


@router.post("/{evidence_id}/withdraw", response_model=EvidenceResponse)
def withdraw_evidence(
    evidence_id: uuid.UUID,
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(require_role(RoleName.BORROWER)),
    profile: BorrowerProfile = Depends(get_current_borrower_profile),
    db: Session = Depends(get_db),
) -> EvidenceResponse:
    """Withdraw a PENDING entry. Allowed without consent: it reduces processing."""
    record = service.get_owned_evidence(db, profile, evidence_id)
    record = service.withdraw_evidence(db, current_user, record)
    return service.to_response(db, record, include_links=True)


# Multipart overhead allowance on top of the file size limit.
_MULTIPART_OVERHEAD_BYTES = 64 * 1024


def _reject_oversized_request(request: Request) -> None:
    """Refuse uploads whose declared size is clearly over the limit."""
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > settings.MAX_DOCUMENT_BYTES + _MULTIPART_OVERHEAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"The file is larger than {settings.MAX_DOCUMENT_BYTES // (1024 * 1024)} MB.",
        )


@router.post(
    "/{evidence_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_evidence_document(
    evidence_id: uuid.UUID,
    file: UploadFile = File(...),
    _size: None = Depends(_reject_oversized_request),
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(require_role(RoleName.BORROWER)),
    profile: BorrowerProfile = Depends(get_consented_borrower_profile),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    """Attach a PDF/PNG/JPG (max 5 MB, 3 per entry) to a PENDING entry; stored encrypted."""
    record = service.get_owned_evidence(db, profile, evidence_id)
    content = file.file.read(settings.MAX_DOCUMENT_BYTES + 1)
    document, used_elsewhere = documents.upload_document(
        db,
        profile=profile,
        user=current_user,
        record=record,
        filename=file.filename,
        content=content,
    )
    return service.document_response(document, possible_duplicate=used_elsewhere)


@router.delete(
    "/{evidence_id}/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_evidence_document(
    evidence_id: uuid.UUID,
    document_id: uuid.UUID,
    _csrf: None = Depends(verify_csrf),
    current_user: User = Depends(require_role(RoleName.BORROWER)),
    profile: BorrowerProfile = Depends(get_current_borrower_profile),
    db: Session = Depends(get_db),
) -> Response:
    """Remove a document from a PENDING entry (allowed without consent)."""
    record = service.get_owned_evidence(db, profile, evidence_id)
    document = documents.get_document_for_entry(db, record, document_id)
    documents.delete_document(db, user=current_user, record=record, document=document)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{evidence_id}/documents/{document_id}/download")
def download_evidence_document(
    evidence_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: User = Depends(require_role(RoleName.BORROWER)),
    profile: BorrowerProfile = Depends(get_current_borrower_profile),
    db: Session = Depends(get_db),
) -> Response:
    """Decrypt and return one of the borrower's own documents (audited)."""
    record = service.get_owned_evidence(db, profile, evidence_id)
    document = documents.get_document_for_entry(db, record, document_id)
    return documents.download_document(
        db, actor=current_user, record=record, document=document, subject_user_id=profile.user_id
    )
