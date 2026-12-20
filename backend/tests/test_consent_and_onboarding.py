from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import settings
from app.modules.auth.consent import ConsentType


def _csrf_headers(client: TestClient) -> dict[str, str]:
    token = client.cookies.get(settings.CSRF_COOKIE_NAME)
    assert token is not None
    return {"X-CSRF-Token": token}


def _register_borrower(client: TestClient, email: str, full_name: str) -> None:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": "BorrowerPass!2026",
        },
    )
    assert res.status_code == 201


def test_consent_policy_and_withdrawal_blocks_inactive_usage(
    client: TestClient,
) -> None:
    policies_res = client.get("/api/v1/consent/policy")
    assert policies_res.status_code == 200
    policies = {p["consent_type"]: p for p in policies_res.json()}
    assert policies[ConsentType.CORE_PLATFORM_PROCESSING.value]["required"] is True
    assert policies[ConsentType.OPTIONAL_DATA_SHARING.value]["required"] is False

    _register_borrower(client, "consent.flow@example.com", "Consent Flow Borrower")

    # Cannot onboard before granting core consent
    blocked = client.post(
        "/api/v1/borrowers/onboarding/farmer",
        headers=_csrf_headers(client),
        json={
            "entity_name": "Sample Green Farm",
            "state": "Karnataka",
            "district": "Mandya",
            "primary_activity": "Sugarcane cultivation",
            "years_active": 4,
            "details": {
                "primary_crops": ["sugarcane"],
                "cropping_seasons": ["perennial"],
                "landholding_band": "small_1_2_ha",
                "irrigation_source": "canal",
                "selling_channel": "fpo_cooperative",
            },
        },
    )
    assert blocked.status_code == 403

    # Grant required core consent
    core_grant = client.post(
        "/api/v1/consent",
        headers=_csrf_headers(client),
        json={
            "consent_type": ConsentType.CORE_PLATFORM_PROCESSING.value,
            "policy_version": "v1.0",
            "granted": True,
        },
    )
    assert core_grant.status_code == 201
    core_id = core_grant.json()["id"]
    assert core_grant.json()["is_active"] is True

    # Decline optional data-sharing consent explicitly (must succeed and not block)
    opt_decline = client.post(
        "/api/v1/consent",
        headers=_csrf_headers(client),
        json={
            "consent_type": ConsentType.OPTIONAL_DATA_SHARING.value,
            "policy_version": "v1.0",
            "granted": False,
        },
    )
    assert opt_decline.status_code == 201
    assert opt_decline.json()["granted"] is False
    assert opt_decline.json()["is_active"] is False

    # Withdraw core consent; revoked consent must NOT be treated as active
    revoked = client.post(
        f"/api/v1/consent/{core_id}/revoke",
        headers=_csrf_headers(client),
    )
    assert revoked.status_code == 200
    assert revoked.json()["granted"] is False
    assert revoked.json()["is_active"] is False
    assert revoked.json()["revoked_at"] is not None

    me_after_revoke = client.get("/api/v1/auth/me").json()
    assert me_after_revoke["onboarding"]["has_active_core_consent"] is False
    assert me_after_revoke["onboarding"]["step"] == "CONSENT_REQUIRED"

    # Onboarding must remain blocked while core consent is revoked
    blocked_after_revoke = client.post(
        "/api/v1/borrowers/onboarding/farmer",
        headers=_csrf_headers(client),
        json={
            "entity_name": "Sample Green Farm",
            "state": "Karnataka",
            "district": "Mandya",
            "primary_activity": "Sugarcane cultivation",
            "years_active": 4,
            "details": {
                "primary_crops": ["sugarcane"],
                "cropping_seasons": ["perennial"],
                "landholding_band": "small_1_2_ha",
                "irrigation_source": "canal",
                "selling_channel": "fpo_cooperative",
            },
        },
    )
    assert blocked_after_revoke.status_code == 403

    # Re-granting core consent creates a new record while preserving full history
    regrant = client.post(
        "/api/v1/consent",
        headers=_csrf_headers(client),
        json={
            "consent_type": ConsentType.CORE_PLATFORM_PROCESSING.value,
            "policy_version": "v1.0",
            "granted": True,
        },
    )
    assert regrant.status_code == 201
    assert regrant.json()["id"] != core_id
    assert regrant.json()["is_active"] is True

    history = client.get("/api/v1/consent/me").json()
    assert len(history) == 3


def test_farmer_onboarding_and_profile_update(client: TestClient) -> None:
    _register_borrower(client, "farmer.onboard@example.com", "Sample Farmer")

    client.post(
        "/api/v1/consent",
        headers=_csrf_headers(client),
        json={
            "consent_type": ConsentType.CORE_PLATFORM_PROCESSING.value,
            "policy_version": "v1.0",
            "granted": True,
        },
    )
    # Declining optional sharing still allows full farmer onboarding
    client.post(
        "/api/v1/consent",
        headers=_csrf_headers(client),
        json={
            "consent_type": ConsentType.OPTIONAL_DATA_SHARING.value,
            "policy_version": "v1.0",
            "granted": False,
        },
    )

    onboard_res = client.post(
        "/api/v1/borrowers/onboarding/farmer",
        headers=_csrf_headers(client),
        json={
            "entity_name": "Kaveri Millet Collective Farm",
            "state": "Karnataka",
            "district": "Mysuru",
            "primary_activity": "Rainfed millet and pulses farming",
            "years_active": 7,
            "details": {
                "primary_crops": ["Ragi", "Tur Dal"],
                "cropping_seasons": ["Kharif", "Rabi"],
                "landholding_band": "small_1_2_ha",
                "irrigation_source": "rainfed",
                "selling_channel": "fpo_cooperative",
            },
        },
    )
    assert onboard_res.status_code == 201
    profile = onboard_res.json()
    assert profile["segment"] == "FARMER"
    assert profile["segment_details"]["primary_crops"] == ["Ragi", "Tur Dal"]

    # Duplicate onboarding returns 409
    dup = client.post(
        "/api/v1/borrowers/onboarding/startup",
        headers=_csrf_headers(client),
        json={
            "entity_name": "Another Entity",
            "state": "Karnataka",
            "district": "Mysuru",
            "sector": "AgriTech",
            "years_active": 1,
            "details": {
                "entity_type": "private_limited",
                "registration_status": "udyam_registered",
                "operating_stage": "early_revenue",
                "team_size_band": "3_10",
                "revenue_model": "b2b",
            },
        },
    )
    assert dup.status_code == 409

    me = client.get("/api/v1/auth/me").json()
    assert me["onboarding"]["step"] == "COMPLETED"
    assert me["onboarding"]["segment"] == "FARMER"

    # Update profile
    update_res = client.put(
        "/api/v1/borrowers/me",
        headers=_csrf_headers(client),
        json={
            "entity_name": "Kaveri Millet Collective Farm",
            "state": "Karnataka",
            "district": "Mysuru",
            "primary_activity": "Irrigated millet and pulses farming",
            "years_active": 8,
            "segment_details": {
                "primary_crops": ["Ragi", "Tur Dal", "Groundnut"],
                "cropping_seasons": ["Kharif", "Rabi"],
                "landholding_band": "medium_2_10_ha",
                "irrigation_source": "drip_sprinkler",
                "selling_channel": "fpo_cooperative",
            },
        },
    )
    assert update_res.status_code == 200
    assert update_res.json()["years_active"] == 8


def test_startup_onboarding(client: TestClient) -> None:
    _register_borrower(client, "startup.onboard@example.com", "Sample Founder")

    client.post(
        "/api/v1/consent",
        headers=_csrf_headers(client),
        json={
            "consent_type": ConsentType.CORE_PLATFORM_PROCESSING.value,
            "policy_version": "v1.0",
            "granted": True,
        },
    )

    onboard_res = client.post(
        "/api/v1/borrowers/onboarding/startup",
        headers=_csrf_headers(client),
        json={
            "entity_name": "Narmada ColdChain Solutions Pvt Ltd",
            "state": "Maharashtra",
            "district": "Pune",
            "sector": "Agricultural Cold-Chain Logistics",
            "years_active": 2,
            "details": {
                "entity_type": "private_limited",
                "registration_status": "dpiit_recognized",
                "operating_stage": "early_revenue",
                "team_size_band": "3_10",
                "revenue_model": "b2b",
            },
        },
    )
    assert onboard_res.status_code == 201
    profile = onboard_res.json()
    assert profile["segment"] == "STARTUP"
    assert profile["primary_activity"] == "Agricultural Cold-Chain Logistics"
    assert profile["segment_details"]["registration_status"] == "dpiit_recognized"

    fetched = client.get("/api/v1/borrowers/me")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == profile["id"]


def test_profile_update_blocked_after_core_consent_withdrawn(
    client: TestClient,
) -> None:
    _register_borrower(client, "withdrawn.update@example.com", "Withdrawn Update")
    grant = client.post(
        "/api/v1/consent",
        headers=_csrf_headers(client),
        json={
            "consent_type": ConsentType.CORE_PLATFORM_PROCESSING.value,
            "policy_version": "v1.0",
            "granted": True,
        },
    )
    assert grant.status_code == 201

    created = client.post(
        "/api/v1/borrowers/onboarding/startup",
        headers=_csrf_headers(client),
        json={
            "entity_name": "Synthetic Test Startup",
            "state": "Maharashtra",
            "district": "Pune",
            "sector": "Agritech logistics",
            "years_active": 2,
            "details": {
                "entity_type": "private_limited",
                "registration_status": "dpiit_recognized",
                "operating_stage": "early_revenue",
                "team_size_band": "3_10",
                "revenue_model": "b2b",
            },
        },
    )
    assert created.status_code == 201
    update_payload = {
        "entity_name": "Synthetic Test Startup Renamed",
        "state": "Maharashtra",
        "district": "Pune",
        "primary_activity": "Agritech logistics",
        "years_active": 3,
        "segment_details": created.json()["segment_details"],
    }

    revoked = client.post(
        f"/api/v1/consent/{grant.json()['id']}/revoke",
        headers=_csrf_headers(client),
    )
    assert revoked.status_code == 200

    blocked = client.put(
        "/api/v1/borrowers/me", headers=_csrf_headers(client), json=update_payload
    )
    assert blocked.status_code == 403
    assert "consent" in blocked.json()["detail"].lower()

    # Existing profile is preserved and still readable after withdrawal
    kept = client.get("/api/v1/borrowers/me")
    assert kept.status_code == 200
    assert kept.json()["entity_name"] == "Synthetic Test Startup"

    regrant = client.post(
        "/api/v1/consent",
        headers=_csrf_headers(client),
        json={
            "consent_type": ConsentType.CORE_PLATFORM_PROCESSING.value,
            "policy_version": "v1.0",
            "granted": True,
        },
    )
    assert regrant.status_code == 201
    allowed = client.put(
        "/api/v1/borrowers/me", headers=_csrf_headers(client), json=update_payload
    )
    assert allowed.status_code == 200
    assert allowed.json()["entity_name"] == "Synthetic Test Startup Renamed"
    assert allowed.json()["segment"] == "STARTUP"
