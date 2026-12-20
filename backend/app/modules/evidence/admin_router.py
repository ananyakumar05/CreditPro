"""Administrator access to evidence. M3: audited document download.

Review queue, evidence detail and verify/reject decisions are added in M4.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import require_role
from app.modules.auth.models import RoleName, User
from app.modules.borrowers.models import BorrowerProfile
from app.modules.evidence import documents
from app.modules.evidence.models import EvidenceRecord

router = APIRouter(prefix="/api/v1/admin/evidence", tags=["admin-evidence"])


def _load_entry(db: Session, evidence_id: uuid.UUID) -> tuple[EvidenceRecord, BorrowerProfile]:
    record = db.get(EvidenceRecord, evidence_id)
    profile = db.get(BorrowerProfile, record.borrower_profile_id) if record else None
    if record is None or profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence entry not found.")
    return record, profile


@router.get("/{evidence_id}/documents/{document_id}/download")
def admin_download_document(
    evidence_id: uuid.UUID,
    document_id: uuid.UUID,
    admin: User = Depends(require_role(RoleName.ADMIN)),
    db: Session = Depends(get_db),
) -> Response:
    """Decrypt a borrower's document for review (ADMIN; audited; paused without consent)."""
    record, profile = _load_entry(db, evidence_id)
    documents.require_borrower_consent_for_review(db, profile)
    document = documents.get_document_for_entry(db, record, document_id)
    return documents.download_document(
        db, actor=admin, record=record, document=document, subject_user_id=profile.user_id
    )
