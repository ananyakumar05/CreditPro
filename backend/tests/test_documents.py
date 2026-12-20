from __future__ import annotations

import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.seed_admin import seed_dev_admin
from app.modules.audit.models import AuditLog
from app.modules.evidence.models import EvidenceDocument, EvidenceRecord
from app.storage import encrypted_store
from tests.test_evidence import _borrower, _create, _csrf, _login, _produce_sale

PDF = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\nSynthetic test document\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"synthetic-png-body" * 4
JPG = b"\xff\xd8\xff\xe0" + b"synthetic-jpeg-body" * 4
ADMIN_EMAIL = "docs.admin@example.com"
ADMIN_PASSWORD = "AdminPassword!2026"


@pytest.fixture(autouse=True)
def storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[Path, None, None]:
    """Each test gets a fresh key and an isolated private upload directory."""
    monkeypatch.setattr(settings, "DOCUMENT_ENCRYPTION_KEYS", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "PRIVATE_UPLOAD_DIR", tmp_path)
    yield tmp_path


def _upload(client: TestClient, evidence_id: str, name: str, content: bytes, *, csrf: bool = True):
    return client.post(
        f"/api/v1/evidence/{evidence_id}/documents",
        headers=_csrf(client) if csrf else {},
        files={"file": (name, content, "application/octet-stream")},
    )


def _entry(client: TestClient, email: str) -> dict:
    _borrower(client, email)
    return _create(client, _produce_sale())


def _enc_files(directory: Path) -> list[Path]:
    return sorted(directory.glob("*.enc"))


def _set_status(db: Session, evidence_id: str, status: str) -> None:
    record = db.get(EvidenceRecord, uuid.UUID(evidence_id))
    assert record is not None
    record.status = status
    db.commit()


def _login_admin(client: TestClient, db: Session) -> None:
    seed_dev_admin(db, email=ADMIN_EMAIL, password=ADMIN_PASSWORD, full_name="Docs Admin")
    client.cookies.clear()
    assert client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}).status_code == 200


# ---------------------------------------------------------------------------


def test_upload_pdf_png_jpg_marks_entry_document_supported(client: TestClient) -> None:
    entry = _entry(client, "docs.upload@example.com")
    assert entry["evidence_basis"] == "SELF_DECLARED"

    for name, content, ctype in (
        ("Sale receipt.pdf", PDF, "application/pdf"),
        ("photo.PNG", PNG, "image/png"),
        ("scan.jpeg", JPG, "image/jpeg"),
    ):
        res = _upload(client, entry["id"], name, content)
        assert res.status_code == 201, res.text
        assert res.json()["content_type"] == ctype
        assert res.json()["size_bytes"] == len(content)
        assert res.json()["possible_duplicate"] is False

    detail = client.get(f"/api/v1/evidence/{entry['id']}").json()
    assert detail["document_count"] == 3
    assert detail["evidence_basis"] == "DOCUMENT_SUPPORTED"
    assert [d["original_filename"] for d in detail["documents"]] == ["Sale receipt.pdf", "photo.PNG", "scan.jpeg"]
    listed = client.get("/api/v1/evidence").json()[0]
    assert listed["document_count"] == 3 and listed["evidence_basis"] == "DOCUMENT_SUPPORTED"
    assert listed["documents"] is None  # documents are listed on the detail endpoint only


def test_files_are_encrypted_at_rest_with_random_names(
    client: TestClient, db_session: Session, storage: Path
) -> None:
    entry = _entry(client, "docs.encrypted@example.com")
    _upload(client, entry["id"], "../../etc/passwd.pdf", PDF)
    document = db_session.scalars(select(EvidenceDocument)).one()

    files = _enc_files(storage)
    assert files == [encrypted_store.stored_path(document.storage_key)]
    assert files[0].name == f"{document.storage_key}.enc"
    raw = files[0].read_bytes()
    assert b"Synthetic test document" not in raw and not raw.startswith(b"%PDF")
    assert raw.startswith(b"gAAAAA")  # Fernet token
    assert encrypted_store.read_decrypted(document.storage_key) == PDF
    assert document.original_filename == "passwd.pdf"  # path parts stripped
    assert document.encryption_scheme == "FERNET_V1"
    assert len(document.sha256) == 64


def test_upload_validation_rules(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    entry = _entry(client, "docs.validation@example.com")
    cases = [
        ("tool.exe", b"MZ\x90\x00binary", 422, "Only PDF, PNG and JPG"),
        ("notes.pdf", b"plain text pretending to be a pdf", 422, "contents do not match"),
        ("image.pdf", PNG, 422, "does not match"),
        ("empty.pdf", b"", 422, "empty"),
        ("noextension", PDF, 422, "Only PDF, PNG and JPG"),
    ]
    for name, content, code, message in cases:
        res = _upload(client, entry["id"], name, content)
        assert res.status_code == code, (name, res.text)
        assert message in res.json()["detail"], (name, res.json())

    monkeypatch.setattr(settings, "MAX_DOCUMENT_BYTES", 1024)
    too_big = _upload(client, entry["id"], "big.pdf", PDF + b"0" * 2048)
    assert too_big.status_code == 413
    monkeypatch.undo()


def test_per_entry_limit_and_duplicates(client: TestClient) -> None:
    entry = _entry(client, "docs.limit@example.com")
    assert _upload(client, entry["id"], "a.pdf", PDF).status_code == 201
    dup = _upload(client, entry["id"], "a-copy.pdf", PDF)
    assert dup.status_code == 409 and "already attached" in dup.json()["detail"]
    assert _upload(client, entry["id"], "b.png", PNG).status_code == 201
    assert _upload(client, entry["id"], "c.jpg", JPG).status_code == 201
    fourth = _upload(client, entry["id"], "d.pdf", PDF + b"different")
    assert fourth.status_code == 409 and "at most 3" in fourth.json()["detail"]

    # The same file on a different entry is allowed but flagged as a possible duplicate
    other = _create(client, _produce_sale(title="Another sale"))
    flagged = _upload(client, other["id"], "a.pdf", PDF)
    assert flagged.status_code == 201 and flagged.json()["possible_duplicate"] is True


def test_upload_access_rules(client: TestClient, db_session: Session) -> None:
    entry = _entry(client, "docs.access@example.com")
    assert _upload(client, entry["id"], "a.pdf", PDF, csrf=False).status_code == 403

    locked = _create(client, _produce_sale(title="Locked"))
    _set_status(db_session, locked["id"], "VERIFIED")
    res = _upload(client, locked["id"], "a.pdf", PDF)
    assert res.status_code == 409 and "pending" in res.json()["detail"]

    _borrower(client, "docs.intruder@example.com")
    assert _upload(client, entry["id"], "a.pdf", PDF).status_code == 404

    _login(client, "docs.access@example.com")
    core_id = next(
        c["id"] for c in client.get("/api/v1/consent/me").json()
        if c["consent_type"] == "CORE_PLATFORM_PROCESSING" and c["is_active"]
    )
    client.post(f"/api/v1/consent/{core_id}/revoke", headers=_csrf(client))
    blocked = _upload(client, entry["id"], "a.pdf", PDF)
    assert blocked.status_code == 403 and "consent" in blocked.json()["detail"].lower()


def test_download_is_owner_or_admin_only_and_audited(client: TestClient, db_session: Session) -> None:
    entry = _entry(client, "docs.download@example.com")
    owner_id = client.get("/api/v1/auth/me").json()["user"]["id"]
    doc = _upload(client, entry["id"], "Receipt Nov.pdf", PDF).json()
    url = f"/api/v1/evidence/{entry['id']}/documents/{doc['id']}/download"

    res = client.get(url)
    assert res.status_code == 200
    assert res.content == PDF
    assert res.headers["content-type"] == "application/pdf"
    assert res.headers["content-disposition"].startswith("attachment;")
    assert "Receipt%20Nov.pdf" in res.headers["content-disposition"]
    assert res.headers["x-content-type-options"] == "nosniff"
    assert "no-store" in res.headers["cache-control"]

    _borrower(client, "docs.other@example.com")
    assert client.get(url).status_code == 404
    admin_url = f"/api/v1/admin/evidence/{entry['id']}/documents/{doc['id']}/download"
    assert client.get(admin_url).status_code == 403  # borrower cannot use the admin route

    _login_admin(client, db_session)
    admin_res = client.get(admin_url)
    assert admin_res.status_code == 200 and admin_res.content == PDF
    assert client.get(url).status_code == 403  # admin cannot use the borrower route
    assert client.get(f"/api/v1/admin/evidence/{entry['id']}/documents/{uuid.uuid4()}/download").status_code == 404

    db_session.expire_all()
    downloads = list(
        db_session.scalars(
            select(AuditLog).where(AuditLog.action == "DOCUMENT_DOWNLOADED").order_by(AuditLog.occurred_at)
        )
    )
    assert [d.actor_role for d in downloads] == ["BORROWER", "ADMIN"]
    assert all(str(d.subject_user_id) == owner_id for d in downloads)
    upload_log = db_session.scalars(select(AuditLog).where(AuditLog.action == "DOCUMENT_UPLOADED")).one()
    assert "Receipt" not in str(upload_log.details)  # file names are not audited
    assert upload_log.details["content_type"] == "application/pdf"


def test_admin_review_download_paused_when_consent_withdrawn(client: TestClient, db_session: Session) -> None:
    entry = _entry(client, "docs.paused@example.com")
    doc = _upload(client, entry["id"], "a.pdf", PDF).json()
    core_id = next(
        c["id"] for c in client.get("/api/v1/consent/me").json()
        if c["consent_type"] == "CORE_PLATFORM_PROCESSING" and c["is_active"]
    )
    client.post(f"/api/v1/consent/{core_id}/revoke", headers=_csrf(client))
    # The borrower can still download their own document
    assert client.get(f"/api/v1/evidence/{entry['id']}/documents/{doc['id']}/download").status_code == 200

    _login_admin(client, db_session)
    res = client.get(f"/api/v1/admin/evidence/{entry['id']}/documents/{doc['id']}/download")
    assert res.status_code == 403 and "Review paused" in res.json()["detail"]


def test_storage_configuration_errors(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    entry = _entry(client, "docs.config@example.com")
    doc = _upload(client, entry["id"], "a.pdf", PDF).json()
    url = f"/api/v1/evidence/{entry['id']}/documents/{doc['id']}/download"

    monkeypatch.setattr(settings, "DOCUMENT_ENCRYPTION_KEYS", "")
    res = _upload(client, entry["id"], "b.png", PNG)
    assert res.status_code == 503 and "not configured" in res.json()["detail"]
    assert client.get(url).status_code == 503
    monkeypatch.setattr(settings, "DOCUMENT_ENCRYPTION_KEYS", "not-a-valid-key")
    assert _upload(client, entry["id"], "b.png", PNG).status_code == 503

    # A different (wrong) key cannot decrypt the stored file
    monkeypatch.setattr(settings, "DOCUMENT_ENCRYPTION_KEYS", Fernet.generate_key().decode())
    wrong = client.get(url)
    assert wrong.status_code == 500 and "could not be read" in wrong.json()["detail"]


def test_key_rotation_keeps_old_files_readable(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    entry = _entry(client, "docs.rotate@example.com")
    old_key = settings.DOCUMENT_ENCRYPTION_KEYS
    doc = _upload(client, entry["id"], "a.pdf", PDF).json()
    monkeypatch.setattr(settings, "DOCUMENT_ENCRYPTION_KEYS", f"{Fernet.generate_key().decode()},{old_key}")
    res = client.get(f"/api/v1/evidence/{entry['id']}/documents/{doc['id']}/download")
    assert res.status_code == 200 and res.content == PDF


def test_delete_only_while_pending_and_removes_file(
    client: TestClient, db_session: Session, storage: Path
) -> None:
    entry = _entry(client, "docs.delete@example.com")
    doc = _upload(client, entry["id"], "a.pdf", PDF).json()
    assert len(_enc_files(storage)) == 1
    url = f"/api/v1/evidence/{entry['id']}/documents/{doc['id']}"

    assert client.delete(url).status_code == 403  # CSRF required
    assert client.delete(url, headers=_csrf(client)).status_code == 204
    assert _enc_files(storage) == []
    assert client.get(f"/api/v1/evidence/{entry['id']}").json()["evidence_basis"] == "SELF_DECLARED"
    assert db_session.scalars(select(AuditLog.action).where(AuditLog.action == "DOCUMENT_DELETED")).one()

    doc2 = _upload(client, entry["id"], "b.png", PNG).json()
    _set_status(db_session, entry["id"], "VERIFIED")
    locked = client.delete(f"/api/v1/evidence/{entry['id']}/documents/{doc2['id']}", headers=_csrf(client))
    assert locked.status_code == 409


def test_failed_database_write_leaves_no_orphan_file(
    client: TestClient, db_session: Session, storage: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = _entry(client, "docs.atomic@example.com")

    def _boom(*_a: object, **_k: object) -> None:
        raise RuntimeError("simulated audit failure")

    monkeypatch.setattr("app.modules.evidence.documents.record_audit_event", _boom)
    with pytest.raises(RuntimeError, match="simulated"):
        _upload(client, entry["id"], "a.pdf", PDF)
    db_session.rollback()
    assert _enc_files(storage) == []
    assert db_session.scalars(select(EvidenceDocument)).all() == []
