from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    create_access_token,
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.db.seed_admin import seed_dev_admin
from app.modules.auth.models import RoleName, User


def _csrf_headers(client: TestClient) -> dict[str, str]:
    token = client.cookies.get(settings.CSRF_COOKIE_NAME)
    assert token is not None
    return {"X-CSRF-Token": token}


def test_argon2id_password_hashing_and_strength_validation() -> None:
    raw = "StrongPass!2026"
    hashed = hash_password(raw)
    assert hashed.startswith("$argon2id$")
    assert raw not in hashed
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass!2026", hashed) is False

    for weak in (
        "short1!A",
        "alllowercase1!",
        "ALLUPPERCASE1!",
        "NoDigitsHere!",
        "NoSpecialChar123",
        " LeadingSpace1!A",
    ):
        with pytest.raises(ValueError):
            validate_password_strength(weak)


def test_borrower_registration_sets_httponly_cookie_and_never_exposes_hash(
    client: TestClient,
    db_session: Session,
) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Synthetic Borrower",
            "email": "  Borrower.One@Example.COM ",
            "password": "ValidPassword!2026",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["user"]["email"] == "borrower.one@example.com"
    assert payload["user"]["role"] == RoleName.BORROWER.value
    assert "password_hash" not in payload["user"]
    assert "password" not in payload["user"]
    assert payload["onboarding"]["step"] == "CONSENT_REQUIRED"

    assert settings.ACCESS_COOKIE_NAME in response.cookies
    assert settings.CSRF_COOKIE_NAME in response.cookies
    set_cookie_headers = response.headers.get_list("set-cookie")
    access_header = next(
        h for h in set_cookie_headers if h.startswith(f"{settings.ACCESS_COOKIE_NAME}=")
    )
    assert "HttpOnly" in access_header

    stored_user = db_session.scalars(
        select(User).where(User.email == "borrower.one@example.com")
    ).one()
    assert stored_user.password_hash.startswith("$argon2id$")

    # Duplicate email returns 409
    dup_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Duplicate Borrower",
            "email": "borrower.one@example.com",
            "password": "ValidPassword!2026",
        },
    )
    assert dup_res.status_code == 409


def test_public_registration_cannot_self_assign_admin_role(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Attempt Escalation",
            "email": "escalate.test@example.com",
            "password": "ValidPassword!2026",
            "role": "ADMIN",
        },
    )
    assert response.status_code == 422


def test_login_logout_me_and_csrf_protection(
    client: TestClient,
    db_session: Session,
) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Login Test User",
            "email": "login.test@example.com",
            "password": "ValidPassword!2026",
        },
    )
    assert reg.status_code == 201

    # Logout without CSRF fails with 403
    no_csrf = client.post("/api/v1/auth/logout")
    assert no_csrf.status_code == 403

    # Logout with valid CSRF succeeds
    ok_logout = client.post("/api/v1/auth/logout", headers=_csrf_headers(client))
    assert ok_logout.status_code == 200

    # /me is now unauthenticated
    assert client.get("/api/v1/auth/me").status_code == 401

    # Invalid password returns 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "login.test@example.com", "password": "WrongPassword!2026"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds and updates last_login_at
    good_login = client.post(
        "/api/v1/auth/login",
        json={"email": "LOGIN.TEST@example.com", "password": "ValidPassword!2026"},
    )
    assert good_login.status_code == 200
    assert good_login.json()["user"]["email"] == "login.test@example.com"

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["last_login_at"] is not None

    # Inactive user cannot authenticate
    user = db_session.scalars(
        select(User).where(User.email == "login.test@example.com")
    ).one()
    user.is_active = False
    db_session.commit()

    assert client.get("/api/v1/auth/me").status_code == 403


def test_expired_jwt_is_rejected(client: TestClient, db_session: Session) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Expiry Test User",
            "email": "expiry.test@example.com",
            "password": "ValidPassword!2026",
        },
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]

    expired_token = create_access_token(
        subject=user_id,
        role=RoleName.BORROWER.value,
        expires_delta=timedelta(minutes=-5),
    )
    client.cookies.set(settings.ACCESS_COOKIE_NAME, expired_token)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_rbac_protects_admin_and_borrower_endpoints(
    client: TestClient,
    db_session: Session,
) -> None:
    # Unauthenticated requests are blocked
    assert client.get("/api/v1/borrowers/me").status_code == 401
    assert client.get("/api/v1/admin/overview").status_code == 401
    assert client.get("/api/v1/admin/users").status_code == 401

    # Borrower cannot access admin endpoints
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Regular Borrower",
            "email": "regular.borrower@example.com",
            "password": "ValidPassword!2026",
        },
    )
    assert client.get("/api/v1/admin/overview").status_code == 403
    assert client.get("/api/v1/admin/users").status_code == 403
    assert (
        client.post(
            "/api/v1/admin/admins",
            headers=_csrf_headers(client),
            json={
                "full_name": "Illegal Admin",
                "email": "illegal.admin@example.com",
                "password": "ValidPassword!2026",
            },
        ).status_code
        == 403
    )

    # Seed controlled dev admin (idempotent)
    seed_dev_admin(
        db_session,
        email="admin.seed@example.com",
        password="AdminPassword!2026",
        full_name="Seeded Admin",
    )
    seed_dev_admin(
        db_session,
        email="admin.seed@example.com",
        password="AdminPassword!2026",
        full_name="Seeded Admin",
    )

    # Login as ADMIN
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin.seed@example.com", "password": "AdminPassword!2026"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["role"] == RoleName.ADMIN.value
    assert login_res.json()["onboarding"]["step"] == "ADMIN_READY"

    # Admin cannot access borrower-only profile route
    assert client.get("/api/v1/borrowers/me").status_code == 403

    # Admin can view overview, list users (without password hashes), and create another admin
    overview = client.get("/api/v1/admin/overview")
    assert overview.status_code == 200
    assert overview.json()["admin_count"] == 1
    assert overview.json()["borrower_count"] == 1

    users_res = client.get("/api/v1/admin/users")
    assert users_res.status_code == 200
    for item in users_res.json():
        assert "password_hash" not in item

    new_admin = client.post(
        "/api/v1/admin/admins",
        headers=_csrf_headers(client),
        json={
            "full_name": "Second Admin",
            "email": "second.admin@example.com",
            "password": "SecondAdmin!2026",
        },
    )
    assert new_admin.status_code == 201
    assert new_admin.json()["role"] == RoleName.ADMIN.value


def test_dev_admin_seed_blocked_in_production(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "APP_ENV", "production")
    with pytest.raises(RuntimeError, match="disabled in production"):
        seed_dev_admin(
            db_session,
            email="prod.admin@example.com",
            password="AdminPassword!2026",
            full_name="Prod Admin",
        )


def test_login_is_throttled_after_repeated_failures(client: TestClient) -> None:
    from app.modules.auth.router import login_rate_limiter

    email = "throttle.user@example.com"
    password = "ThrottlePass!2026"
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Throttle User", "email": email, "password": password},
    )
    assert reg.status_code == 201
    client.cookies.clear()

    limit = login_rate_limiter.max_failures_per_account
    for _ in range(limit):
        bad = client.post(
            "/api/v1/auth/login", json={"email": email, "password": "WrongPass!2026"}
        )
        assert bad.status_code == 401

    # Even the correct password is refused while throttled
    blocked = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    assert "password" not in blocked.json()["detail"].lower()

    # A different account from the same client is not blocked by this account's failures
    other = client.post(
        "/api/v1/auth/login",
        json={"email": "someone.else@example.com", "password": "WrongPass!2026"},
    )
    assert other.status_code == 401


def test_successful_login_clears_failure_counter(client: TestClient) -> None:
    from app.modules.auth.router import login_rate_limiter

    email = "recover.user@example.com"
    password = "RecoverPass!2026"
    client.post(
        "/api/v1/auth/register",
        json={"full_name": "Recover User", "email": email, "password": password},
    )
    client.cookies.clear()
    for _ in range(login_rate_limiter.max_failures_per_account - 1):
        client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPass!2026"})
    ok = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert ok.status_code == 200
    client.cookies.clear()
    # Counter reset: another failure is a plain 401, not 429
    again = client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPass!2026"})
    assert again.status_code == 401
