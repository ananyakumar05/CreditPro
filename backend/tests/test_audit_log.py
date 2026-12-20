from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.seed_admin import seed_dev_admin
from app.modules.audit.models import AuditAction, AuditEntityType, AuditLog
from app.modules.audit.service import record_audit_event
from app.modules.auth.consent import ConsentType
from app.modules.auth.models import ConsentRecord

BORROWER_PASSWORD = "BorrowerPass!2026"
ADMIN_PASSWORD = "AdminPassword!2026"

FARMER_PAYLOAD = {
    "entity_name": "Synthetic Audit Farm",
    "state": "Karnataka",
    "district": "Mandya",
    "primary_activity": "Paddy cultivation",
    "years_active": 4,
    "details": {
        "primary_crops": ["paddy"],
        "cropping_seasons": ["kharif"],
        "landholding_band": "small_1_2_ha",
        "irrigation_source": "canal",
        "selling_channel": "fpo_cooperative",
    },
}


def _csrf(client: TestClient) -> dict[str, str]:
    token = client.cookies.get(settings.CSRF_COOKIE_NAME)
    assert token is not None
    return {"X-CSRF-Token": token}


def _register(client: TestClient, email: str) -> str:
    res = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Audit Borrower", "email": email, "password": BORROWER_PASSWORD},
    )
    assert res.status_code == 201
    return res.json()["user"]["id"]


def _grant_core(client: TestClient) -> dict:
    res = client.post(
        "/api/v1/consent",
        headers=_csrf(client),
        json={
            "consent_type": ConsentType.CORE_PLATFORM_PROCESSING.value,
            "policy_version": "v1.0",
            "granted": True,
        },
    )
    assert res.status_code == 201
    return res.json()


def _logs(db: Session, **filters: object) -> list[AuditLog]:
    db.expire_all()
    stmt = select(AuditLog).order_by(AuditLog.occurred_at, AuditLog.id)
    for key, value in filters.items():
        stmt = stmt.where(getattr(AuditLog, key) == value)
    return list(db.scalars(stmt))


def _login_admin(client: TestClient, db: Session, email: str = "audit.admin@example.com") -> None:
    seed_dev_admin(db, email=email, password=ADMIN_PASSWORD, full_name="Audit Admin")
    client.cookies.clear()
    res = client.post("/api/v1/auth/login", json={"email": email, "password": ADMIN_PASSWORD})
    assert res.status_code == 200


def test_registration_and_consent_lifecycle_are_audited(
    client: TestClient, db_session: Session
) -> None:
    user_id = _register(client, "audit.consent@example.com")
    core = _grant_core(client)
    decline = client.post(
        "/api/v1/consent",
        headers=_csrf(client),
        json={
            "consent_type": ConsentType.OPTIONAL_DATA_SHARING.value,
            "policy_version": "v1.0",
            "granted": False,
        },
    )
    assert decline.status_code == 201
    # Re-granting an already active consent is a no-op and must not add an audit row
    _grant_core(client)
    revoke = client.post(f"/api/v1/consent/{core['id']}/revoke", headers=_csrf(client))
    assert revoke.status_code == 200

    logs = _logs(db_session, subject_user_id=uuid.UUID(user_id))
    assert [log.action for log in logs] == [
        AuditAction.USER_REGISTERED,
        AuditAction.CONSENT_GRANTED,
        AuditAction.CONSENT_DECLINED,
        AuditAction.CONSENT_REVOKED,
    ]
    for log in logs:
        assert str(log.actor_user_id) == user_id
        assert log.actor_role == "BORROWER"
    consent_logs = logs[1:]
    assert all(log.entity_type == AuditEntityType.CONSENT_RECORD for log in consent_logs)
    assert str(consent_logs[0].entity_id) == core["id"]
    assert str(consent_logs[2].entity_id) == core["id"]
    # Only non-sensitive metadata is stored
    assert set(consent_logs[0].details) == {"consent_type", "policy_version"}
    assert set(logs[0].details) == {"role"}


def test_profile_create_and_update_audit_field_names_not_values(
    client: TestClient, db_session: Session
) -> None:
    user_id = uuid.UUID(_register(client, "audit.profile@example.com"))
    _grant_core(client)
    created = client.post(
        "/api/v1/borrowers/onboarding/farmer", headers=_csrf(client), json=FARMER_PAYLOAD
    )
    assert created.status_code == 201
    profile = created.json()

    update = {
        "entity_name": "Synthetic Audit Farm Renamed",
        "state": profile["state"],
        "district": profile["district"],
        "primary_activity": profile["primary_activity"],
        "years_active": 5,
        "segment_details": profile["segment_details"],
    }
    assert client.put("/api/v1/borrowers/me", headers=_csrf(client), json=update).status_code == 200
    # Identical update changes nothing and must not be audited
    assert client.put("/api/v1/borrowers/me", headers=_csrf(client), json=update).status_code == 200

    created_logs = _logs(db_session, subject_user_id=user_id, action=AuditAction.PROFILE_CREATED.value)
    assert len(created_logs) == 1
    assert created_logs[0].details == {"segment": "FARMER"}
    assert str(created_logs[0].entity_id) == profile["id"]

    updated_logs = _logs(db_session, subject_user_id=user_id, action=AuditAction.PROFILE_UPDATED.value)
    assert len(updated_logs) == 1
    assert updated_logs[0].details == {"changed_fields": ["entity_name", "years_active"]}
    assert "Renamed" not in str(updated_logs[0].details)


def test_admin_creation_is_audited_with_acting_admin(
    client: TestClient, db_session: Session
) -> None:
    _login_admin(client, db_session)
    bootstrap = _logs(db_session, action=AuditAction.ADMIN_CREATED.value)
    assert len(bootstrap) == 1
    assert bootstrap[0].actor_user_id is None
    assert bootstrap[0].actor_role == "SYSTEM"
    assert bootstrap[0].details["via"] == "dev_bootstrap_cli"

    acting_admin_id = client.get("/api/v1/auth/me").json()["user"]["id"]
    res = client.post(
        "/api/v1/admin/admins",
        headers=_csrf(client),
        json={
            "full_name": "Second Audit Admin",
            "email": "second.audit.admin@example.com",
            "password": ADMIN_PASSWORD,
        },
    )
    assert res.status_code == 201
    logs = _logs(db_session, action=AuditAction.ADMIN_CREATED.value)
    assert len(logs) == 2
    assert str(logs[1].actor_user_id) == acting_admin_id
    assert str(logs[1].subject_user_id) == res.json()["id"]
    assert logs[1].actor_role == "ADMIN"
    assert "password" not in str(logs[1].details).lower()


def test_audit_rows_cannot_be_updated_or_deleted(
    client: TestClient, db_session: Session
) -> None:
    _register(client, "audit.immutable@example.com")
    row_id = _logs(db_session)[0].id

    with pytest.raises(DBAPIError, match="append-only"):
        db_session.execute(
            text("UPDATE audit_logs SET action = 'TAMPERED' WHERE id = :id"), {"id": row_id}
        )
    db_session.rollback()

    with pytest.raises(DBAPIError, match="append-only"):
        db_session.execute(text("DELETE FROM audit_logs WHERE id = :id"), {"id": row_id})
    db_session.rollback()

    assert _logs(db_session)[0].action == AuditAction.USER_REGISTERED


def test_action_and_audit_row_share_one_transaction(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _register(client, "audit.atomic@example.com")

    def _failing_audit(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("simulated audit failure")

    monkeypatch.setattr("app.modules.auth.consent.record_audit_event", _failing_audit)
    with pytest.raises(RuntimeError, match="simulated audit failure"):
        client.post(
            "/api/v1/consent",
            headers=_csrf(client),
            json={
                "consent_type": ConsentType.CORE_PLATFORM_PROCESSING.value,
                "policy_version": "v1.0",
                "granted": True,
            },
        )
    db_session.rollback()
    # The consent change must not persist without its audit record
    assert db_session.scalar(select(func.count(ConsentRecord.id))) == 0


def test_sensitive_detail_keys_are_rejected(db_session: Session) -> None:
    for details in ({"password": "x"}, {"nested": {"access_token": "x"}}, {"csrf": "x"}):
        with pytest.raises(ValueError, match="sensitive"):
            record_audit_event(
                db_session,
                action=AuditAction.USER_REGISTERED,
                entity_type=AuditEntityType.USER,
                entity_id=None,
                actor_user_id=None,
                actor_role="SYSTEM",
                subject_user_id=None,
                details=details,
            )
    db_session.rollback()


def test_audit_log_endpoint_is_admin_only_filtered_and_paginated(
    client: TestClient, db_session: Session
) -> None:
    assert client.get("/api/v1/admin/audit-logs").status_code == 401

    borrower_id = _register(client, "audit.reader@example.com")
    _grant_core(client)
    assert client.get("/api/v1/admin/audit-logs").status_code == 403

    _login_admin(client, db_session)
    everything = client.get("/api/v1/admin/audit-logs")
    assert everything.status_code == 200
    assert everything.json()["total"] == 3  # registered, consent granted, admin bootstrap

    mine = client.get(f"/api/v1/admin/audit-logs?subject_user_id={borrower_id}").json()
    assert mine["total"] == 2
    # Newest first
    assert [item["action"] for item in mine["items"]] == ["CONSENT_GRANTED", "USER_REGISTERED"]
    assert mine["items"][0]["subject_email"] == "audit.reader@example.com"
    assert mine["items"][0]["actor_email"] == "audit.reader@example.com"

    filtered = client.get(
        f"/api/v1/admin/audit-logs?subject_user_id={borrower_id}&action=CONSENT_GRANTED"
    ).json()
    assert filtered["total"] == 1

    page = client.get("/api/v1/admin/audit-logs?limit=1&offset=1").json()
    assert page["total"] == 3 and len(page["items"]) == 1 and page["offset"] == 1

    assert client.get("/api/v1/admin/audit-logs?action=NOT_A_REAL_ACTION").status_code == 422
    assert client.get("/api/v1/admin/audit-logs?limit=500").status_code == 422


def test_new_accounts_are_not_synthetic_by_default(client: TestClient) -> None:
    _register(client, "audit.synthetic@example.com")
    assert client.get("/api/v1/auth/me").json()["user"]["is_synthetic"] is False
