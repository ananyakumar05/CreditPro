"""Supporting documents: upload, download and delete with encryption at rest.

Access rules:
- Borrowers upload and delete only on their own PENDING entries (upload needs
  active core consent; delete does not, because it reduces processing).
- Borrowers download their own documents at any status.
- Administrators download any document for review, except while the borrower's
  core consent is withdrawn (review is paused).
Every upload, delete and download is audited.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from urllib.parse import quote

from fastapi import HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.audit.models import AuditAction, AuditEntityType
from app.modules.audit.service import record_audit_event
from app.modules.auth.consent import ConsentType, has_active_consent
from app.modules.auth.models import User
from app.modules.borrowers.models import BorrowerProfile
from app.modules.evidence.files import UploadRejected, validate_upload
from app.modules.evidence.models import EvidenceDocument, EvidenceRecord, EvidenceStatus
from app.storage import encrypted_store
from app.storage.encrypted_store import (
    ENCRYPTION_SCHEME,
    StorageNotConfiguredError,
    StorageReadError,
)

logger = logging.getLogger(__name__)

STORAGE_UNAVAILABLE_DETAIL = (
    "Document storage is not configured on the server, so files cannot be uploaded "
    "or downloaded right now. Other features keep working."
)
READ_FAILED_DETAIL = "The stored file could not be read. Please ask an administrator to check it."
REVIEW_PAUSED_DETAIL = (
    "Review paused: this borrower has withdrawn core processing consent, so their "
    "documents cannot be opened for review until consent is restored."
)


def _storage_unavailable(exc: Exception) -> HTTPException:
    logger.error("Document storage unavailable: %s", exc)
    return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=STORAGE_UNAVAILABLE_DETAIL)


def _audit(
    db: Session,
    *,
    action: AuditAction,
    document: EvidenceDocument,
    actor: User,
    subject_user_id: uuid.UUID,
    details: dict,
) -> None:
    record_audit_event(
        db,
        action=action,
        entity_type=AuditEntityType.EVIDENCE_DOCUMENT,
        entity_id=document.id,
        actor_user_id=actor.id,
        actor_role=actor.role.name,
        subject_user_id=subject_user_id,
        # File names are not audited: they may contain personal information.
        details={"evidence_id": str(document.evidence_id), **details},
    )


def upload_document(
    db: Session,
    *,
    profile: BorrowerProfile,
    user: User,
    record: EvidenceRecord,
    filename: str | None,
    content: bytes,
) -> tuple[EvidenceDocument, bool]:
    if record.status != EvidenceStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Documents can only be added to pending entries.",
        )
    try:
        encrypted_store.ensure_configured()
    except StorageNotConfiguredError as exc:
        raise _storage_unavailable(exc) from exc

    try:
        file_type, safe_name = validate_upload(
            filename, content, max_bytes=settings.MAX_DOCUMENT_BYTES
        )
    except UploadRejected as exc:
        code = 413 if len(content) > settings.MAX_DOCUMENT_BYTES else 422
        raise HTTPException(status_code=code, detail=str(exc)) from exc

    # Lock the entry row so concurrent uploads cannot exceed the per-entry limit.
    db.execute(
        select(EvidenceRecord.id).where(EvidenceRecord.id == record.id).with_for_update()
    )
    existing_count = db.scalar(
        select(func.count(EvidenceDocument.id)).where(EvidenceDocument.evidence_id == record.id)
    ) or 0
    if existing_count >= settings.MAX_DOCUMENTS_PER_EVIDENCE:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An entry can have at most {settings.MAX_DOCUMENTS_PER_EVIDENCE} documents.",
        )

    digest = hashlib.sha256(content).hexdigest()
    same_entry = db.scalar(
        select(EvidenceDocument.id).where(
            EvidenceDocument.evidence_id == record.id, EvidenceDocument.sha256 == digest
        )
    )
    if same_entry is not None:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This file is already attached to this entry.",
        )
    used_elsewhere = (
        db.scalar(
            select(EvidenceDocument.id)
            .join(EvidenceRecord, EvidenceRecord.id == EvidenceDocument.evidence_id)
            .where(
                EvidenceRecord.borrower_profile_id == profile.id,
                EvidenceDocument.sha256 == digest,
            )
            .limit(1)
        )
        is not None
    )

    try:
        storage_key = encrypted_store.save_encrypted(content)
    except StorageNotConfiguredError as exc:
        db.rollback()
        raise _storage_unavailable(exc) from exc

    document = EvidenceDocument(
        id=uuid.uuid4(),
        evidence_id=record.id,
        uploaded_by_user_id=user.id,
        original_filename=safe_name,
        content_type=file_type.content_type,
        size_bytes=len(content),
        sha256=digest,
        storage_key=storage_key,
        encryption_scheme=ENCRYPTION_SCHEME,
    )
    try:
        db.add(document)
        _audit(
            db,
            action=AuditAction.DOCUMENT_UPLOADED,
            document=document,
            actor=user,
            subject_user_id=user.id,
            details={"content_type": file_type.content_type, "size_bytes": len(content)},
        )
        db.commit()
    except BaseException:
        db.rollback()
        encrypted_store.delete_file(storage_key)  # no orphaned encrypted file
        raise
    db.refresh(document)
    return document, used_elsewhere


def get_document_for_entry(
    db: Session, record: EvidenceRecord, document_id: uuid.UUID
) -> EvidenceDocument:
    document = db.get(EvidenceDocument, document_id)
    if document is None or document.evidence_id != record.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return document


def delete_document(
    db: Session, *, user: User, record: EvidenceRecord, document: EvidenceDocument
) -> None:
    if record.status != EvidenceStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Documents can only be removed from pending entries.",
        )
    storage_key = document.storage_key
    _audit(
        db,
        action=AuditAction.DOCUMENT_DELETED,
        document=document,
        actor=user,
        subject_user_id=user.id,
        details={"content_type": document.content_type},
    )
    db.delete(document)
    db.commit()
    encrypted_store.delete_file(storage_key)


def _content_disposition(filename: str) -> str:
    ascii_name = filename.encode("ascii", "replace").decode().replace("?", "_").replace('"', "")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


def download_document(
    db: Session,
    *,
    actor: User,
    record: EvidenceRecord,
    document: EvidenceDocument,
    subject_user_id: uuid.UUID,
) -> Response:
    try:
        content = encrypted_store.read_decrypted(document.storage_key)
    except StorageNotConfiguredError as exc:
        raise _storage_unavailable(exc) from exc
    except StorageReadError as exc:
        raise HTTPException(status_code=500, detail=READ_FAILED_DETAIL) from exc

    if hashlib.sha256(content).hexdigest() != document.sha256:
        logger.error("Document integrity check failed: %s", document.id)
        raise HTTPException(status_code=500, detail=READ_FAILED_DETAIL)

    _audit(
        db,
        action=AuditAction.DOCUMENT_DOWNLOADED,
        document=document,
        actor=actor,
        subject_user_id=subject_user_id,
        details={"evidence_status": record.status},
    )
    db.commit()
    return Response(
        content=content,
        media_type=document.content_type,
        headers={
            "Content-Disposition": _content_disposition(document.original_filename),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store, private",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


def require_borrower_consent_for_review(db: Session, profile: BorrowerProfile) -> None:
    if not has_active_consent(
        db, user_id=profile.user_id, consent_type=ConsentType.CORE_PLATFORM_PROCESSING
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=REVIEW_PAUSED_DETAIL)

