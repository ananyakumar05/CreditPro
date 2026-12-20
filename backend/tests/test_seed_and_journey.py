from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.seed_admin import seed_dev_admin
from app.db.seed_demo import ADMIN_EMAIL, FARMER_EMAIL, STARTUP_EMAIL, seed_demo
from app.modules.assessment import service as assessment_service
from app.modules.assessment.models import AssessmentSnapshot
from app.modules.auth.models import User
from app.modules.borrowers.models import BorrowerProfile
from app.modules.evidence.models import EvidenceDocument, EvidenceRecord
from tests.test_evidence import _csrf

PDF = b"%PDF-1.4\nSynthetic journey receipt\n%%EOF\n"


@pytest.fixture(autouse=True)
def storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    monkeypatch.setattr(settings, "DOCUMENT_ENCRYPTION_KEYS", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "PRIVATE_UPLOAD_DIR", tmp_path)
    for name in ("DEMO_ADMIN_PASSWORD", "DEMO_FARMER_PASSWORD", "DEMO_STARTUP_PASSWORD"):
        monkeypatch.setenv(name, "SyntheticDemo!2026")
    yield


def _status_counts(db: Session, email: str) -> dict[str, int]:
    profile = db.scalars(select(BorrowerProfile).join(User).where(User.email == email)).one()
    rows = db.execute(
        select(EvidenceRecord.status, func.count()).where(EvidenceRecord.borrower_profile_id == profile.id).group_by(EvidenceRecord.status)
    )
    return {status: count for status, count in rows}


def test_demo_seed_is_synthetic_idempotent_and_realistic(db_session: Session) -> None:
    created = seed_demo(db_session)
    assert set(created) == {ADMIN_EMAIL, FARMER_EMAIL, STARTUP_EMAIL}
    users = db_session.scalars(select(User).where(User.email.in_(created))).all()
    assert len(users) == 3 and all(u.is_synthetic for u in users)
    assert all(u.full_name.startswith("[SYNTHETIC]") for u in users)

    farmer = _status_counts(db_session, FARMER_EMAIL)
    startup = _status_counts(db_session, STARTUP_EMAIL)
    assert farmer["VERIFIED"] >= 8 and farmer["REJECTED"] == 1 and farmer["PENDING"] == 2
    assert startup["VERIFIED"] >= 15 and startup["REJECTED"] == 1 and startup["PENDING"] == 3
    assert db_session.scalar(select(func.count(EvidenceDocument.id))) >= 10
    assert db_session.scalar(select(func.count(AssessmentSnapshot.id))) >= 2
    evidence_total = db_session.scalar(select(func.count(EvidenceRecord.id)))

    # Second run creates nothing and duplicates nothing
    assert seed_demo(db_session) == {}
    assert db_session.scalar(select(func.count(EvidenceRecord.id))) == evidence_total

    farmer_profile = db_session.scalars(select(BorrowerProfile).join(User).where(User.email == FARMER_EMAIL)).one()
    farmer_result = assessment_service.compute(db_session, farmer_profile)
    assert farmer_result.financial_activity.status == "AVAILABLE"
    assert farmer_result.financial_activity.regularity.basis == "SEASONAL"
    assert farmer_result.financial_activity.regularity.label == "REGULAR"
    assert farmer_result.repayment.status == "OBSERVED"

    startup_profile = db_session.scalars(select(BorrowerProfile).join(User).where(User.email == STARTUP_EMAIL)).one()
    startup_result = assessment_service.compute(db_session, startup_profile)
    assert startup_result.financial_activity.status == "AVAILABLE"
    assert startup_result.financial_activity.regularity.basis == "MONTHLY"
    assert startup_result.repayment.status == "UNAVAILABLE"
    # Invoices and bank/GST summaries are not counted as income: inflows equal verified payments only.
    verified_payments = db_session.scalar(
        select(func.sum(EvidenceRecord.amount)).where(
            EvidenceRecord.borrower_profile_id == startup_profile.id,
            EvidenceRecord.category == "CUSTOMER_PAYMENT",
            EvidenceRecord.status == "VERIFIED",
        )
    )
    assert startup_result.financial_activity.total_inflows == verified_payments


def test_full_borrower_and_admin_journey_over_http(client: TestClient, db_session: Session) -> None:
    # Borrower: register -> consent -> segment onboarding
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Journey Farmer", "email": "journey.farmer@example.com", "password": "JourneyPass!2026"},
    )
    assert reg.status_code == 201 and reg.json()["onboarding"]["step"] == "CONSENT_REQUIRED"
    assert client.post(
        "/api/v1/consent",
        headers=_csrf(client),
        json={"consent_type": "CORE_PLATFORM_PROCESSING", "policy_version": "v1.0", "granted": True},
    ).status_code == 201
    assert client.get("/api/v1/auth/me").json()["onboarding"]["step"] == "PROFILE_REQUIRED"
    assert client.post(
        "/api/v1/borrowers/onboarding/farmer",
        headers=_csrf(client),
        json={
            "entity_name": "Journey Farm",
            "state": "Karnataka",
            "district": "Mandya",
            "primary_activity": "Paddy",
            "years_active": 5,
            "details": {
                "primary_crops": ["paddy"],
                "cropping_seasons": ["Kharif"],
                "landholding_band": "small_1_2_ha",
                "irrigation_source": "canal",
                "selling_channel": "mandi_apmc",
            },
        },
    ).status_code == 201
    assert client.get("/api/v1/auth/me").json()["onboarding"]["step"] == "COMPLETED"
    assert client.get("/api/v1/assessment/me").json()["financial_activity"]["status"] == "INSUFFICIENT_VERIFIED_EVIDENCE"

    # Evidence submission with a supporting document
    from tests.test_evidence import _produce_sale

    entry = client.post("/api/v1/evidence", headers=_csrf(client), json=_produce_sale(amount="42000")).json()
    upload = client.post(
        f"/api/v1/evidence/{entry['id']}/documents",
        headers=_csrf(client),
        files={"file": ("receipt.pdf", PDF, "application/pdf")},
    )
    assert upload.status_code == 201
    history = client.get("/api/v1/evidence").json()
    assert history[0]["status"] == "PENDING" and history[0]["evidence_basis"] == "DOCUMENT_SUPPORTED"
    assert client.get("/api/v1/borrowers/me/progress").json()["counts"]["PENDING"] == 1

    # Administrator: login -> queue -> review -> verify
    seed_dev_admin(db_session, email="journey.admin@example.com", password="AdminPassword!2026", full_name="Journey Admin")
    client.cookies.clear()
    assert client.post("/api/v1/auth/login", json={"email": "journey.admin@example.com", "password": "AdminPassword!2026"}).status_code == 200
    queue = client.get("/api/v1/admin/review-queue").json()
    assert [i["evidence_id"] for i in queue["items"]] == [entry["id"]]
    detail = client.get(f"/api/v1/admin/evidence/{entry['id']}").json()
    doc_id = detail["evidence"]["documents"][0]["id"]
    assert client.get(f"/api/v1/admin/evidence/{entry['id']}/documents/{doc_id}/download").content == PDF
    assert client.post(f"/api/v1/admin/evidence/{entry['id']}/verify", headers=_csrf(client), json={"note": "Matches receipt."}).status_code == 200
    assert client.get("/api/v1/admin/review-queue").json()["total"] == 0

    # Borrower sees the updated verification status, assessment and snapshot
    client.cookies.clear()
    client.post("/api/v1/auth/login", json={"email": "journey.farmer@example.com", "password": "JourneyPass!2026"})
    assert client.get(f"/api/v1/evidence/{entry['id']}").json()["review"]["decision"] == "VERIFIED"
    result = client.get("/api/v1/assessment/me").json()
    assert result["financial_activity"]["status"] == "AVAILABLE"
    assert result["financial_activity"]["total_inflows"] == "42000.00"
    assert result["repayment"]["status"] == "UNAVAILABLE"
    assert len(client.get("/api/v1/assessment/me/snapshots").json()) == 1
    income = next(g for g in client.get("/api/v1/borrowers/me/progress").json()["groups"] if g["group"] == "INCOME")
    assert income["covered"] is True and income["verified"] == 1
