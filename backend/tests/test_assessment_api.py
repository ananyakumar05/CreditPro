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
from app.modules.assessment import service as assessment_service
from app.modules.assessment.models import AssessmentSnapshot
from app.modules.audit.models import AuditLog
from app.modules.borrowers.models import BorrowerProfile
from tests.test_evidence import _borrower, _create, _csrf, _login, _produce_sale

ADMIN_EMAIL = "assess.admin@example.com"
ADMIN_PASSWORD = "AdminPassword!2026"


@pytest.fixture(autouse=True)
def storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    monkeypatch.setattr(settings, "DOCUMENT_ENCRYPTION_KEYS", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "PRIVATE_UPLOAD_DIR", tmp_path)
    yield


def _admin(client: TestClient, db: Session) -> None:
    seed_dev_admin(db, email=ADMIN_EMAIL, password=ADMIN_PASSWORD, full_name="Assess Admin")
    client.cookies.clear()
    assert client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}).status_code == 200


def _revoke_core(client: TestClient) -> None:
    core_id = next(
        c["id"] for c in client.get("/api/v1/consent/me").json()
        if c["consent_type"] == "CORE_PLATFORM_PROCESSING" and c["is_active"]
    )
    client.post(f"/api/v1/consent/{core_id}/revoke", headers=_csrf(client))


def _profile_id(client: TestClient) -> str:
    return client.get("/api/v1/borrowers/me").json()["id"]


def test_live_assessment_for_new_borrower_is_honest(client: TestClient) -> None:
    _borrower(client, "assess.new@example.com")
    res = client.get("/api/v1/assessment/me")
    assert res.status_code == 200
    body = res.json()
    assert body["profile_confidence"]["band"] == "LOW"
    assert body["financial_activity"]["status"] == "INSUFFICIENT_VERIFIED_EVIDENCE"
    assert body["financial_activity"]["total_inflows"] is None
    assert body["repayment"]["status"] == "UNAVAILABLE"
    assert body["calculation_version"] == "rules-v1.0"
    assert "not a credit score" in body["disclaimer"].lower() or "not statistically validated" in body["disclaimer"]


def test_pending_evidence_shows_in_progress_but_not_in_finances(client: TestClient) -> None:
    _borrower(client, "assess.pending@example.com")
    _create(client, _produce_sale(amount="50000"))
    body = client.get("/api/v1/assessment/me").json()
    assert body["financial_activity"]["status"] == "INSUFFICIENT_VERIFIED_EVIDENCE"
    progress = client.get("/api/v1/borrowers/me/progress").json()
    income = next(g for g in progress["groups"] if g["group"] == "INCOME")
    assert income["pending"] == 1 and income["covered"] is False
    assert progress["counts"]["PENDING"] == 1
    assert any("waiting for administrator review" in step for step in progress["next_steps"])


def test_verification_decisions_create_deduplicated_snapshots(client: TestClient, db_session: Session) -> None:
    _borrower(client, "assess.snap@example.com")
    first = _create(client, _produce_sale(amount="50000"))
    second = _create(client, _produce_sale(title="Second sale", amount="20000"))
    profile_id = _profile_id(client)

    _admin(client, db_session)
    assert client.post(f"/api/v1/admin/evidence/{first['id']}/verify", headers=_csrf(client), json={}).status_code == 200
    db_session.expire_all()
    snaps = db_session.scalars(select(AssessmentSnapshot)).all()
    assert len(snaps) == 1
    snap = snaps[0]
    assert snap.trigger == "VERIFICATION_DECISION" and snap.trigger_review_id is not None
    assert snap.financial_activity_status == "AVAILABLE"
    assert snap.financial_activity["total_inflows"] == "50000.00"
    assert snap.calculation_version == "rules-v1.0" and len(snap.rules_config_hash) == 64
    assert {ref["id"] for ref in snap.evidence_refs} == {first["id"], second["id"]}

    client.post(
        f"/api/v1/admin/evidence/{second['id']}/reject",
        headers=_csrf(client),
        json={"reason_code": "DUPLICATE_SUBMISSION", "note": "Same sale as the first entry."},
    )
    db_session.expire_all()
    assert len(db_session.scalars(select(AssessmentSnapshot)).all()) == 2  # result changed

    # Recomputing with no evidence change does not store a duplicate
    profile = db_session.get(BorrowerProfile, uuid.UUID(profile_id))
    assert assessment_service.record_snapshot_if_changed(db_session, profile, trigger="TEST") is None
    db_session.rollback()

    logs = db_session.scalars(select(AuditLog).where(AuditLog.action == "ASSESSMENT_SNAPSHOT_CREATED")).all()
    assert len(logs) == 2 and all(log.actor_role == "SYSTEM" for log in logs)

    admin_view = client.get(f"/api/v1/admin/borrowers/{profile_id}/assessment").json()
    assert admin_view["live"]["financial_activity"]["total_inflows"] == "50000.00"
    assert len(admin_view["snapshots"]) == 2

    _login(client, "assess.snap@example.com")
    history = client.get("/api/v1/assessment/me/snapshots").json()
    assert len(history) == 2
    detail = client.get(f"/api/v1/assessment/me/snapshots/{history[-1]['id']}").json()
    assert detail["result"]["financial_activity"]["total_inflows"] == "50000.00"
    assert detail["result"]["profile_confidence"]["band"] == history[-1]["profile_confidence_band"]


def test_withdrawn_consent_blocks_new_assessment_but_keeps_history(client: TestClient, db_session: Session) -> None:
    _borrower(client, "assess.consent@example.com")
    entry = _create(client, _produce_sale())
    profile_id = _profile_id(client)
    _admin(client, db_session)
    client.post(f"/api/v1/admin/evidence/{entry['id']}/verify", headers=_csrf(client), json={})

    _login(client, "assess.consent@example.com")
    _revoke_core(client)
    blocked = client.get("/api/v1/assessment/me")
    assert blocked.status_code == 403 and "consent" in blocked.json()["detail"].lower()
    assert len(client.get("/api/v1/assessment/me/snapshots").json()) == 1
    progress = client.get("/api/v1/borrowers/me/progress").json()
    assert progress["consent_active"] is False and progress["profile_confidence_band"] is None
    assert progress["next_steps"][0].startswith("Restore core processing consent")

    _admin(client, db_session)
    view = client.get(f"/api/v1/admin/borrowers/{profile_id}/assessment").json()
    assert view["live"] is None and "withdrawn" in view["live_unavailable_reason"]
    assert len(view["snapshots"]) == 1


def test_assessment_access_control(client: TestClient, db_session: Session) -> None:
    client.cookies.clear()
    assert client.get("/api/v1/assessment/me").status_code == 401
    _borrower(client, "assess.owner@example.com")
    entry = _create(client, _produce_sale())
    owner_profile = _profile_id(client)
    _admin(client, db_session)
    client.post(f"/api/v1/admin/evidence/{entry['id']}/verify", headers=_csrf(client), json={})
    snapshot_id = client.get(f"/api/v1/admin/borrowers/{owner_profile}/assessment").json()["snapshots"][0]["id"]
    assert client.get(f"/api/v1/admin/borrowers/{owner_profile}/assessment/snapshots/{snapshot_id}").status_code == 200
    assert client.get("/api/v1/assessment/me").status_code == 403  # admins have no borrower assessment
    assert client.get(f"/api/v1/admin/borrowers/{uuid.uuid4()}/assessment").status_code == 404

    _borrower(client, "assess.other@example.com")
    assert client.get(f"/api/v1/assessment/me/snapshots/{snapshot_id}").status_code == 404
    assert client.get(f"/api/v1/admin/borrowers/{owner_profile}/assessment").status_code == 403
