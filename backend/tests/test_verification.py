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
from app.modules.evidence.models import EvidenceRecord
from app.modules.verification.models import EvidenceReview
from tests.test_evidence import _borrower, _create, _csrf, _login, _produce_sale

ADMIN_EMAIL = "verify.admin@example.com"
ADMIN_PASSWORD = "AdminPassword!2026"
PDF = b"%PDF-1.4\nSynthetic verification test\n%%EOF\n"


@pytest.fixture(autouse=True)
def storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    monkeypatch.setattr(settings, "DOCUMENT_ENCRYPTION_KEYS", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "PRIVATE_UPLOAD_DIR", tmp_path)
    yield


def _admin(client: TestClient, db: Session) -> None:
    seed_dev_admin(db, email=ADMIN_EMAIL, password=ADMIN_PASSWORD, full_name="Verify Admin")
    client.cookies.clear()
    assert client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}).status_code == 200


def _verify(client: TestClient, evidence_id: str, note: str | None = None):
    return client.post(f"/api/v1/admin/evidence/{evidence_id}/verify", headers=_csrf(client), json={"note": note})


def _reject(client: TestClient, evidence_id: str, reason: str = "AMOUNT_OR_PERIOD_INCONSISTENT", note: str = "Amount does not match the receipt."):
    return client.post(
        f"/api/v1/admin/evidence/{evidence_id}/reject",
        headers=_csrf(client),
        json={"reason_code": reason, "note": note},
    )


def _revoke_core(client: TestClient) -> None:
    core_id = next(
        c["id"] for c in client.get("/api/v1/consent/me").json()
        if c["consent_type"] == "CORE_PLATFORM_PROCESSING" and c["is_active"]
    )
    assert client.post(f"/api/v1/consent/{core_id}/revoke", headers=_csrf(client)).status_code == 200


# ---------------------------------------------------------------------------


def test_queue_is_pending_only_oldest_first_with_filters(client: TestClient, db_session: Session) -> None:
    _borrower(client, "queue.farmer@example.com", "FARMER")
    first = _create(client, _produce_sale(title="Oldest"))
    second = _create(client, _produce_sale(title="Second"))
    withdrawn = _create(client, _produce_sale(title="Withdrawn"))
    client.post(f"/api/v1/evidence/{withdrawn['id']}/withdraw", headers=_csrf(client))
    _borrower(client, "queue.startup@example.com", "STARTUP")
    third = _create(
        client,
        {
            "category": "OPERATING_EXPENSE",
            "title": "Office rent",
            "period_start": "2026-11-01",
            "period_end": "2026-11-30",
            "amount": "15000",
            "details": {"expense_type": "RENT"},
        },
    )

    _admin(client, db_session)
    page = client.get("/api/v1/admin/review-queue").json()
    assert [i["evidence_id"] for i in page["items"]] == [first["id"], second["id"], third["id"]]
    assert page["total"] == 3
    item = page["items"][0]
    assert item["borrower"]["email"] == "queue.farmer@example.com"
    assert item["review_paused"] is False and item["evidence_basis"] == "SELF_DECLARED"

    farmers = client.get("/api/v1/admin/review-queue?segment=FARMER").json()
    assert [i["evidence_id"] for i in farmers["items"]] == [first["id"], second["id"]]
    by_category = client.get("/api/v1/admin/review-queue?category=OPERATING_EXPENSE").json()
    assert [i["evidence_id"] for i in by_category["items"]] == [third["id"]]
    paged = client.get("/api/v1/admin/review-queue?limit=1&offset=1").json()
    assert [i["evidence_id"] for i in paged["items"]] == [second["id"]] and paged["total"] == 3

    overview = client.get("/api/v1/admin/overview").json()
    assert overview["pending_reviews"] == 3 and overview["borrowers_with_pending"] == 2


def test_verify_and_reject_lock_entries_and_record_reviews(client: TestClient, db_session: Session) -> None:
    _borrower(client, "decide.farmer@example.com")
    with_doc = _create(client, _produce_sale(title="With document"))
    upload = client.post(
        f"/api/v1/evidence/{with_doc['id']}/documents",
        headers=_csrf(client),
        files={"file": ("receipt.pdf", PDF, "application/pdf")},
    )
    assert upload.status_code == 201
    to_reject = _create(client, _produce_sale(title="To reject"))
    borrower_id = client.get("/api/v1/auth/me").json()["user"]["id"]

    _admin(client, db_session)
    verified = _verify(client, with_doc["id"], note="Receipt matches.")
    assert verified.status_code == 200
    body = verified.json()
    assert body["evidence"]["status"] == "VERIFIED"
    assert body["review"]["decision"] == "VERIFIED"
    assert body["review"]["evidence_basis"] == "DOCUMENT_SUPPORTED"
    assert body["review"]["reviewer_email"] == ADMIN_EMAIL
    assert body["evidence"]["can_edit"] is False

    rejected = _reject(client, to_reject["id"], "INSUFFICIENT_DETAIL", "Please add the buyer and the quantity.")
    assert rejected.status_code == 200
    assert rejected.json()["review"]["reason_label"] == "Not enough detail to verify"
    assert rejected.json()["review"]["evidence_basis"] == "SELF_DECLARED"

    # Decisions are final
    assert _verify(client, to_reject["id"]).status_code == 409
    assert _reject(client, with_doc["id"]).status_code == 409

    reviews = db_session.scalars(select(EvidenceReview)).all()
    assert len(reviews) == 2
    db_session.expire_all()
    logs = db_session.scalars(
        select(AuditLog).where(AuditLog.action.in_(["EVIDENCE_VERIFIED", "EVIDENCE_REJECTED"])).order_by(AuditLog.occurred_at)
    ).all()
    assert [log.action for log in logs] == ["EVIDENCE_VERIFIED", "EVIDENCE_REJECTED"]
    assert all(str(log.subject_user_id) == borrower_id and log.actor_role == "ADMIN" for log in logs)
    assert logs[1].details["reason_code"] == "INSUFFICIENT_DETAIL"
    assert "buyer" not in str(logs[1].details)  # free-text note not copied into audit

    # Borrower sees the outcome and is locked out of edits and uploads
    _login(client, "decide.farmer@example.com")
    seen = client.get(f"/api/v1/evidence/{to_reject['id']}").json()
    assert seen["status"] == "REJECTED"
    assert seen["review"]["note"] == "Please add the buyer and the quantity."
    assert "reviewer_email" not in seen["review"]
    assert seen["can_edit"] is False and seen["can_resubmit"] is True
    edit = {k: v for k, v in _produce_sale().items() if k != "category"}
    assert client.put(f"/api/v1/evidence/{to_reject['id']}", headers=_csrf(client), json=edit).status_code == 409
    assert client.post(
        f"/api/v1/evidence/{with_doc['id']}/documents",
        headers=_csrf(client),
        files={"file": ("again.pdf", PDF + b"x", "application/pdf")},
    ).status_code == 409


def test_reject_requires_reason_and_note(client: TestClient, db_session: Session) -> None:
    _borrower(client, "reason.farmer@example.com")
    entry = _create(client, _produce_sale())
    _admin(client, db_session)
    url = f"/api/v1/admin/evidence/{entry['id']}/reject"
    assert client.post(url, headers=_csrf(client), json={"note": "Missing reason code"}).status_code == 422
    assert client.post(url, headers=_csrf(client), json={"reason_code": "OTHER"}).status_code == 422
    assert client.post(url, headers=_csrf(client), json={"reason_code": "OTHER", "note": "   "}).status_code == 422
    assert client.post(url, headers=_csrf(client), json={"reason_code": "MADE_UP", "note": "Bad code here"}).status_code == 422
    assert client.post(url, json={"reason_code": "OTHER", "note": "No CSRF header"}).status_code == 403
    assert client.get(f"/api/v1/admin/evidence/{entry['id']}").json()["evidence"]["status"] == "PENDING"
    reasons = client.get("/api/v1/admin/rejection-reasons").json()
    assert {"code": "DOCUMENT_UNREADABLE", "label": "Document is unreadable"} in reasons


def test_decisions_paused_when_borrower_consent_withdrawn(client: TestClient, db_session: Session) -> None:
    _borrower(client, "paused.farmer@example.com")
    entry = _create(client, _produce_sale())
    _revoke_core(client)

    _admin(client, db_session)
    queue_item = client.get("/api/v1/admin/review-queue").json()["items"][0]
    assert queue_item["review_paused"] is True
    detail = client.get(f"/api/v1/admin/evidence/{entry['id']}").json()
    assert detail["review_paused"] is True
    res = _verify(client, entry["id"])
    assert res.status_code == 403 and "Review paused" in res.json()["detail"]
    assert _reject(client, entry["id"]).status_code == 403
    assert db_session.get(EvidenceRecord, uuid.UUID(entry["id"])).status == "PENDING"


def test_resubmission_links_original_once(client: TestClient, db_session: Session) -> None:
    _borrower(client, "resubmit.farmer@example.com")
    entry = _create(client, _produce_sale(title="First attempt"))
    pending = _create(client, _produce_sale(title="Still pending"))
    _admin(client, db_session)
    _reject(client, entry["id"])

    _login(client, "resubmit.farmer@example.com")
    body = {k: v for k, v in _produce_sale(title="Corrected attempt", amount="47000").items() if k != "category"}
    assert client.post(f"/api/v1/evidence/{pending['id']}/resubmit", headers=_csrf(client), json=body).status_code == 409

    res = client.post(f"/api/v1/evidence/{entry['id']}/resubmit", headers=_csrf(client), json=body)
    assert res.status_code == 201, res.text
    new = res.json()
    assert new["status"] == "PENDING" and new["resubmission_of_id"] == entry["id"]
    assert new["category"] == "PRODUCE_SALE" and new["title"] == "Corrected attempt"
    original = client.get(f"/api/v1/evidence/{entry['id']}").json()
    assert original["resubmitted_as_id"] == new["id"] and original["can_resubmit"] is False
    again = client.post(f"/api/v1/evidence/{entry['id']}/resubmit", headers=_csrf(client), json=body)
    assert again.status_code == 409 and "already been resubmitted" in again.json()["detail"]
    assert db_session.scalars(select(AuditLog.action).where(AuditLog.action == "EVIDENCE_RESUBMITTED")).one()

    _admin(client, db_session)
    item = next(i for i in client.get("/api/v1/admin/review-queue").json()["items"] if i["evidence_id"] == new["id"])
    assert item["is_resubmission"] is True
    detail = client.get(f"/api/v1/admin/evidence/{new['id']}").json()
    assert detail["original_entry"]["id"] == entry["id"]
    assert detail["original_review"]["decision"] == "REJECTED"


def test_borrower_list_search_filters_and_detail(client: TestClient, db_session: Session) -> None:
    _borrower(client, "list.farmer@example.com", "FARMER")
    _create(client, _produce_sale())
    _borrower(client, "list.startup@example.com", "STARTUP")

    _admin(client, db_session)
    page = client.get("/api/v1/admin/borrowers").json()
    assert page["total"] == 2
    assert {i["borrower"]["email"] for i in page["items"]} == {"list.farmer@example.com", "list.startup@example.com"}
    assert client.get("/api/v1/admin/borrowers?segment=STARTUP").json()["items"][0]["borrower"]["segment"] == "STARTUP"
    pending = client.get("/api/v1/admin/borrowers?has_pending=true").json()
    assert [i["borrower"]["email"] for i in pending["items"]] == ["list.farmer@example.com"]
    assert pending["items"][0]["counts"]["PENDING"] == 1
    assert client.get("/api/v1/admin/borrowers?has_pending=false").json()["total"] == 1
    assert client.get("/api/v1/admin/borrowers?search=Evidence%20Farm").json()["total"] == 1
    assert client.get("/api/v1/admin/borrowers?search=nobody-matches").json()["total"] == 0

    profile_id = pending["items"][0]["borrower"]["profile_id"]
    detail = client.get(f"/api/v1/admin/borrowers/{profile_id}").json()
    assert detail["profile"]["segment"] == "FARMER"
    assert detail["borrower"]["consent_active"] is True
    assert any(c["consent_type"] == "CORE_PLATFORM_PROCESSING" for c in detail["consents"])
    evidence = client.get(f"/api/v1/admin/borrowers/{profile_id}/evidence").json()
    assert len(evidence) == 1
    assert client.get(f"/api/v1/admin/borrowers/{uuid.uuid4()}").status_code == 404
    categories = client.get("/api/v1/admin/evidence-categories").json()
    assert {"PRODUCE_SALE", "SALES_INVOICE"} <= {c["code"] for c in categories}


def test_admin_routes_reject_borrowers_and_anonymous(client: TestClient) -> None:
    client.cookies.clear()
    assert client.get("/api/v1/admin/review-queue").status_code == 401
    _borrower(client, "nosy.farmer@example.com")
    entry = _create(client, _produce_sale())
    for path in (
        "/api/v1/admin/review-queue",
        "/api/v1/admin/borrowers",
        f"/api/v1/admin/evidence/{entry['id']}",
        "/api/v1/admin/evidence-categories",
    ):
        assert client.get(path).status_code == 403, path
    assert _verify(client, entry["id"]).status_code == 403
    assert _reject(client, entry["id"]).status_code == 403
