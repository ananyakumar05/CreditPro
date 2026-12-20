from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.seed_admin import seed_dev_admin
from app.modules.audit.models import AuditLog
from app.modules.auth.consent import ConsentType
from app.modules.evidence.models import EvidenceRecord

PASSWORD = "BorrowerPass!2026"
TODAY = datetime.now(timezone.utc).date()


def _d(days_ago: int) -> str:
    return (TODAY - timedelta(days=days_ago)).isoformat()


def _csrf(client: TestClient) -> dict[str, str]:
    token = client.cookies.get(settings.CSRF_COOKIE_NAME)
    assert token is not None
    return {"X-CSRF-Token": token}


def _grant_core(client: TestClient) -> str:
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
    return res.json()["id"]


def _borrower(client: TestClient, email: str, segment: str = "FARMER", *, onboard: bool = True) -> None:
    client.cookies.clear()
    res = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Evidence Borrower", "email": email, "password": PASSWORD},
    )
    assert res.status_code == 201
    _grant_core(client)
    if not onboard:
        return
    if segment == "FARMER":
        body = {
            "entity_name": "Synthetic Evidence Farm",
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
        path = "/api/v1/borrowers/onboarding/farmer"
    else:
        body = {
            "entity_name": "Synthetic Evidence Startup",
            "state": "Maharashtra",
            "district": "Pune",
            "sector": "Logistics",
            "years_active": 2,
            "details": {
                "entity_type": "private_limited",
                "registration_status": "udyam_registered",
                "operating_stage": "early_revenue",
                "team_size_band": "3_10",
                "revenue_model": "b2b",
            },
        }
        path = "/api/v1/borrowers/onboarding/startup"
    assert client.post(path, headers=_csrf(client), json=body).status_code == 201


def _login(client: TestClient, email: str) -> None:
    client.cookies.clear()
    assert client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).status_code == 200


def _produce_sale(**overrides: object) -> dict:
    body: dict = {
        "category": "PRODUCE_SALE",
        "title": "Kharif paddy sale to FPO",
        "description": "Synthetic test entry",
        "period_start": _d(40),
        "period_end": _d(38),
        "amount": "48500.00",
        "details": {
            "crop": "Paddy",
            "quantity": "25",
            "unit": "QUINTAL",
            "buyer_channel": "FPO_COOPERATIVE",
            "season": "KHARIF",
        },
    }
    body.update(overrides)
    return body


def _create(client: TestClient, body: dict) -> dict:
    res = client.post("/api/v1/evidence", headers=_csrf(client), json=body)
    assert res.status_code == 201, res.text
    return res.json()


def _audit_actions(db: Session, entity_id: str) -> list[str]:
    db.expire_all()
    return list(
        db.scalars(
            select(AuditLog.action)
            .where(AuditLog.entity_id == uuid.UUID(entity_id))
            .order_by(AuditLog.occurred_at, AuditLog.id)
        )
    )


def _set_status(db: Session, evidence_id: str, status: str) -> None:
    # Verification decisions arrive in M4; set directly to test locking.
    record = db.get(EvidenceRecord, uuid.UUID(evidence_id))
    assert record is not None
    record.status = status
    db.commit()


# ---------------------------------------------------------------------------


def test_categories_are_segment_specific_with_field_specs(client: TestClient) -> None:
    _borrower(client, "cat.farmer@example.com", "FARMER")
    farmer = {c["code"]: c for c in client.get("/api/v1/evidence/categories").json()}
    assert "PRODUCE_SALE" in farmer and "CROP_CYCLE" in farmer and "UTILITY_BILL" in farmer
    assert "SALES_INVOICE" not in farmer and "CUSTOMER_PAYMENT" not in farmer
    sale_fields = {f["name"]: f for f in farmer["PRODUCE_SALE"]["fields"]}
    assert sale_fields["unit"]["type"] == "select"
    assert {"value": "QUINTAL", "label": "Quintal"} in sale_fields["unit"]["options"]
    assert sale_fields["quantity"]["type"] == "number"
    assert farmer["PRODUCE_SALE"]["flow_role"] == "CASH_INFLOW"
    assert farmer["CROP_CYCLE"]["allows_future_period_end"] is True

    _borrower(client, "cat.startup@example.com", "STARTUP")
    startup = {c["code"]: c for c in client.get("/api/v1/evidence/categories").json()}
    assert "PRODUCE_SALE" not in startup
    assert startup["SALES_INVOICE"]["flow_role"] == "ACTIVITY"
    assert startup["GST_FILING_SUMMARY"]["flow_role"] == "SUMMARY"
    assert startup["BANK_STATEMENT_SUMMARY"]["flow_role"] == "SUMMARY"
    link_field = next(f for f in startup["CUSTOMER_PAYMENT"]["fields"] if f["name"] == "invoice_evidence_id")
    assert link_field["type"] == "evidence_ref" and link_field["ref_category"] == "SALES_INVOICE"
    assert link_field["required"] is False


def test_create_and_read_evidence_with_audit(client: TestClient, db_session: Session) -> None:
    _borrower(client, "create.farmer@example.com")
    created = _create(client, _produce_sale())
    assert created["status"] == "PENDING"
    assert created["evidence_basis"] == "SELF_DECLARED"
    assert created["document_count"] == 0
    assert created["flow_role"] == "CASH_INFLOW"
    assert created["category_label"] == "Produce sale"
    assert created["amount"] == "48500.00"
    assert created["details"]["quantity"] == "25"
    assert created["details_schema_version"] == 1
    assert created["can_edit"] is True and created["can_withdraw"] is True

    fetched = client.get(f"/api/v1/evidence/{created['id']}")
    assert fetched.status_code == 200 and fetched.json()["title"] == "Kharif paddy sale to FPO"
    assert _audit_actions(db_session, created["id"]) == ["EVIDENCE_SUBMITTED"]
    log = db_session.scalars(select(AuditLog).where(AuditLog.entity_id == uuid.UUID(created["id"]))).one()
    assert log.details == {"category": "PRODUCE_SALE", "flow_role": "CASH_INFLOW"}


def test_category_and_details_validation(client: TestClient) -> None:
    _borrower(client, "valid.farmer@example.com")
    post = lambda body: client.post("/api/v1/evidence", headers=_csrf(client), json=body)  # noqa: E731

    assert post(_produce_sale(category="SALES_INVOICE")).status_code == 422  # other segment
    assert post(_produce_sale(category="NOT_A_CATEGORY")).status_code == 422

    missing = _produce_sale(details={"crop": "Paddy", "unit": "KG", "buyer_channel": "OTHER"})
    res = post(missing)
    assert res.status_code == 422
    assert "Quantity sold" in res.json()["detail"][0]["msg"]

    extra = _produce_sale()
    extra["details"] = {**extra["details"], "unexpected": "x"}
    assert post(extra).status_code == 422

    bad_enum = _produce_sale()
    bad_enum["details"] = {**bad_enum["details"], "unit": "BUCKET"}
    assert post(bad_enum).status_code == 422

    assert post({**_produce_sale(), "unknown_top_level": 1}).status_code == 422
    assert post(_produce_sale(amount=None)).status_code == 422  # amount required
    assert post(_produce_sale(amount="0")).status_code == 422
    assert post(_produce_sale(amount="-5")).status_code == 422


def test_period_rules(client: TestClient) -> None:
    _borrower(client, "period.farmer@example.com")
    post = lambda body: client.post("/api/v1/evidence", headers=_csrf(client), json=body)  # noqa: E731

    res = post(_produce_sale(period_start=_d(5), period_end=_d(10)))
    assert res.status_code == 422 and "on or after" in res.json()["detail"][0]["msg"]
    assert post(_produce_sale(period_start=_d(-3), period_end=_d(-3))).status_code == 422
    assert post(_produce_sale(period_start=_d(3), period_end=_d(-3))).status_code == 422
    assert post(_produce_sale(period_start=_d(400), period_end=_d(1))).status_code == 422

    crop_cycle = {
        "category": "CROP_CYCLE",
        "title": "Rabi ragi crop",
        "period_start": _d(30),
        "period_end": _d(-90),  # expected harvest in the future is allowed for crop cycles
        "amount": None,
        "details": {
            "crop": "Ragi",
            "season": "RABI",
            "area_band": "SMALL_1_2_HA",
            "outcome": "IN_PROGRESS",
        },
    }
    res = post(crop_cycle)
    assert res.status_code == 201, res.text
    assert res.json()["flow_role"] == "ACTIVITY" and res.json()["amount"] is None


def test_list_filters_and_ordering(client: TestClient, db_session: Session) -> None:
    _borrower(client, "list.farmer@example.com")
    first = _create(client, _produce_sale(title="First sale"))
    second = _create(
        client,
        {
            "category": "UTILITY_BILL",
            "title": "Electricity bill",
            "period_start": _d(60),
            "period_end": _d(31),
            "amount": "1250.50",
            "details": {"utility_type": "ELECTRICITY"},
        },
    )
    assert second["details"]["frequency"] == "MONTHLY"  # default applied
    assert second["flow_role"] == "OBLIGATION"
    _set_status(db_session, first["id"], "VERIFIED")

    items = client.get("/api/v1/evidence").json()
    assert [i["id"] for i in items] == [second["id"], first["id"]]
    assert [i["id"] for i in client.get("/api/v1/evidence?status=VERIFIED").json()] == [first["id"]]
    assert [i["id"] for i in client.get("/api/v1/evidence?category=UTILITY_BILL").json()] == [second["id"]]
    assert client.get("/api/v1/evidence?status=BOGUS").status_code == 422


def test_edit_and_withdraw_only_while_pending(client: TestClient, db_session: Session) -> None:
    _borrower(client, "edit.farmer@example.com")
    entry = _create(client, _produce_sale())
    edit_body = {k: v for k, v in _produce_sale(title="Corrected title", amount="49000").items() if k != "category"}

    res = client.put(f"/api/v1/evidence/{entry['id']}", headers=_csrf(client), json=edit_body)
    assert res.status_code == 200 and res.json()["title"] == "Corrected title"
    # Identical edit is a no-op and is not audited
    assert client.put(f"/api/v1/evidence/{entry['id']}", headers=_csrf(client), json=edit_body).status_code == 200
    assert _audit_actions(db_session, entry["id"]) == ["EVIDENCE_SUBMITTED", "EVIDENCE_UPDATED"]
    upd = db_session.scalars(
        select(AuditLog).where(AuditLog.action == "EVIDENCE_UPDATED", AuditLog.entity_id == uuid.UUID(entry["id"]))
    ).one()
    assert upd.details["changed_fields"] == ["amount", "title"]
    assert "Corrected" not in str(upd.details)

    # Category cannot be changed through an edit
    assert client.put(
        f"/api/v1/evidence/{entry['id']}", headers=_csrf(client), json={**edit_body, "category": "UTILITY_BILL"}
    ).status_code == 422

    withdrawn = client.post(f"/api/v1/evidence/{entry['id']}/withdraw", headers=_csrf(client))
    assert withdrawn.status_code == 200
    assert withdrawn.json()["status"] == "WITHDRAWN" and withdrawn.json()["can_edit"] is False
    assert client.put(f"/api/v1/evidence/{entry['id']}", headers=_csrf(client), json=edit_body).status_code == 409
    assert client.post(f"/api/v1/evidence/{entry['id']}/withdraw", headers=_csrf(client)).status_code == 409
    assert _audit_actions(db_session, entry["id"])[-1] == "EVIDENCE_WITHDRAWN"

    for locked_status in ("VERIFIED", "REJECTED"):
        locked = _create(client, _produce_sale())
        _set_status(db_session, locked["id"], locked_status)
        res = client.put(f"/api/v1/evidence/{locked['id']}", headers=_csrf(client), json=edit_body)
        assert res.status_code == 409 and "locked" in res.json()["detail"]
        assert client.post(f"/api/v1/evidence/{locked['id']}/withdraw", headers=_csrf(client)).status_code == 409


def test_borrowers_cannot_see_or_change_each_others_evidence(client: TestClient) -> None:
    _borrower(client, "owner.a@example.com")
    a_entry = _create(client, _produce_sale())

    _borrower(client, "intruder.b@example.com")
    edit_body = {k: v for k, v in _produce_sale().items() if k != "category"}
    assert client.get(f"/api/v1/evidence/{a_entry['id']}").status_code == 404
    assert client.put(f"/api/v1/evidence/{a_entry['id']}", headers=_csrf(client), json=edit_body).status_code == 404
    assert client.post(f"/api/v1/evidence/{a_entry['id']}/withdraw", headers=_csrf(client)).status_code == 404
    assert client.get("/api/v1/evidence").json() == []
    assert client.get(f"/api/v1/evidence/{uuid.uuid4()}").status_code == 404

    _login(client, "owner.a@example.com")
    assert client.get(f"/api/v1/evidence/{a_entry['id']}").json()["status"] == "PENDING"


def test_role_profile_csrf_and_auth_requirements(client: TestClient, db_session: Session) -> None:
    client.cookies.clear()
    assert client.get("/api/v1/evidence").status_code == 401

    _borrower(client, "noprofile@example.com", onboard=False)
    res = client.get("/api/v1/evidence/categories")
    assert res.status_code == 409 and "profile" in res.json()["detail"].lower()

    _borrower(client, "csrf.farmer@example.com")
    assert client.post("/api/v1/evidence", json=_produce_sale()).status_code == 403

    seed_dev_admin(db_session, email="evidence.admin@example.com", password="AdminPassword!2026", full_name="Admin")
    client.cookies.clear()
    client.post("/api/v1/auth/login", json={"email": "evidence.admin@example.com", "password": "AdminPassword!2026"})
    assert client.get("/api/v1/evidence").status_code == 403
    assert client.get("/api/v1/evidence/categories").status_code == 403
    assert client.post("/api/v1/evidence", headers=_csrf(client), json=_produce_sale()).status_code == 403


def test_withdrawn_consent_blocks_create_and_edit_but_keeps_records(client: TestClient) -> None:
    _borrower(client, "consent.farmer@example.com")
    keep = _create(client, _produce_sale(title="Kept entry"))
    other = _create(client, _produce_sale(title="To withdraw"))
    core_id = next(
        c["id"] for c in client.get("/api/v1/consent/me").json()
        if c["consent_type"] == "CORE_PLATFORM_PROCESSING" and c["is_active"]
    )
    assert client.post(f"/api/v1/consent/{core_id}/revoke", headers=_csrf(client)).status_code == 200

    blocked = client.post("/api/v1/evidence", headers=_csrf(client), json=_produce_sale())
    assert blocked.status_code == 403 and "consent" in blocked.json()["detail"].lower()
    edit_body = {k: v for k, v in _produce_sale().items() if k != "category"}
    assert client.put(f"/api/v1/evidence/{keep['id']}", headers=_csrf(client), json=edit_body).status_code == 403

    # Reading and withdrawing (which reduces processing) remain possible
    assert len(client.get("/api/v1/evidence").json()) == 2
    assert client.get(f"/api/v1/evidence/{keep['id']}").status_code == 200
    assert client.post(f"/api/v1/evidence/{other['id']}/withdraw", headers=_csrf(client)).status_code == 200


def _invoice(client: TestClient, amount: str = "100000.00") -> dict:
    return _create(
        client,
        {
            "category": "SALES_INVOICE",
            "title": "November invoices",
            "period_start": _d(50),
            "period_end": _d(20),
            "amount": amount,
            "details": {"invoice_count": 4, "customer_type": "B2B", "invoice_reference": "INV-101 to INV-104"},
        },
    )


def _payment(invoice_id: str | None, amount: str) -> dict:
    details: dict = {"payment_mode": "BANK_TRANSFER", "customer_type": "B2B"}
    if invoice_id:
        details["invoice_evidence_id"] = invoice_id
    return {
        "category": "CUSTOMER_PAYMENT",
        "title": "Payment received",
        "period_start": _d(10),
        "period_end": _d(10),
        "amount": amount,
        "details": details,
    }


def test_customer_payments_link_to_invoices(client: TestClient, db_session: Session) -> None:
    _borrower(client, "invoice.other@example.com", "STARTUP")
    foreign_invoice = _invoice(client)

    _borrower(client, "invoice.startup@example.com", "STARTUP")
    invoice = _invoice(client)
    assert invoice["flow_role"] == "ACTIVITY"
    assert invoice["invoice_payments"]["coverage"] == "NO_LINKED_PAYMENTS"

    partial = _create(client, _payment(invoice["id"], "40000.00"))
    assert partial["flow_role"] == "CASH_INFLOW"
    assert partial["linked_invoice"]["id"] == invoice["id"]
    detail = client.get(f"/api/v1/evidence/{invoice['id']}").json()["invoice_payments"]
    assert detail["coverage"] == "PARTLY_PAID" and detail["linked_amount"] == "40000.00"

    _create(client, _payment(invoice["id"], "60000.00"))
    assert client.get(f"/api/v1/evidence/{invoice['id']}").json()["invoice_payments"]["coverage"] == "FULLY_PAID"

    # Withdrawn payments no longer count toward coverage
    client.post(f"/api/v1/evidence/{partial['id']}/withdraw", headers=_csrf(client))
    detail = client.get(f"/api/v1/evidence/{invoice['id']}").json()["invoice_payments"]
    assert detail["coverage"] == "PARTLY_PAID" and len(detail["linked_payments"]) == 2

    # Unlinked payments are allowed
    assert _create(client, _payment(None, "5000.00"))["linked_invoice"] is None

    post = lambda body: client.post("/api/v1/evidence", headers=_csrf(client), json=body)  # noqa: E731
    assert post(_payment(foreign_invoice["id"], "1.00")).status_code == 422  # another borrower's invoice
    assert post(_payment(str(uuid.uuid4()), "1.00")).status_code == 422
    assert post(_payment(partial["id"], "1.00")).status_code == 422  # not an invoice
    withdrawn_invoice = _invoice(client)
    client.post(f"/api/v1/evidence/{withdrawn_invoice['id']}/withdraw", headers=_csrf(client))
    res = post(_payment(withdrawn_invoice["id"], "1.00"))
    assert res.status_code == 422 and "pending or verified" in res.json()["detail"][0]["msg"]


def test_summary_categories_accept_optional_amount(client: TestClient) -> None:
    _borrower(client, "summary.startup@example.com", "STARTUP")
    summary = _create(
        client,
        {
            "category": "BANK_STATEMENT_SUMMARY",
            "title": "HDFC current account statement",
            "period_start": _d(120),
            "period_end": _d(30),
            "amount": None,
            "details": {"total_credits": "350000", "total_debits": "290000", "months_covered": 3},
        },
    )
    assert summary["flow_role"] == "SUMMARY" and summary["amount"] is None
