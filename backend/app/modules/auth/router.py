from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.rate_limit import LoginRateLimiter
from app.core.security import (
    clear_auth_cookies,
    create_access_token,
    generate_csrf_token,
    hash_password,
    set_auth_cookies,
    verify_password,
)
from app.db.session import get_db
from app.modules.audit.models import AuditAction, AuditEntityType
from app.modules.audit.service import record_audit_event
from app.modules.auth.consent import ConsentType, has_active_consent
from app.modules.auth.dependencies import get_current_user, verify_csrf
from app.modules.auth.models import Role, RoleName, User, normalize_email
from app.modules.auth.schemas import (
    AuthSessionResponse,
    LoginRequest,
    OnboardingStatus,
    RegisterRequest,
    UserPublic,
)
from app.modules.auth.seed import seed_roles

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

login_rate_limiter = LoginRateLimiter(
    max_failures_per_account=settings.LOGIN_MAX_FAILED_ATTEMPTS,
    max_failures_per_ip=settings.LOGIN_MAX_FAILED_ATTEMPTS_PER_IP,
    window_seconds=settings.LOGIN_THROTTLE_WINDOW_SECONDS,
)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def serialize_user_public(user: User) -> UserPublic:
    """Convert a User ORM instance into a safe public schema."""
    return UserPublic(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name,
        is_active=user.is_active,
        is_synthetic=user.is_synthetic,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


def compute_onboarding_status(db: Session, user: User) -> OnboardingStatus:
    """Compute current onboarding stage from DB consent and profile state."""
    has_core = has_active_consent(
        db, user_id=user.id, consent_type=ConsentType.CORE_PLATFORM_PROCESSING
    )
    has_optional = has_active_consent(
        db, user_id=user.id, consent_type=ConsentType.OPTIONAL_DATA_SHARING
    )
    has_profile = user.borrower_profile is not None
    segment = user.borrower_profile.segment if user.borrower_profile is not None else None

    if user.role.name == RoleName.ADMIN.value:
        step = "ADMIN_READY"
    elif not has_core:
        step = "CONSENT_REQUIRED"
    elif not has_profile:
        step = "PROFILE_REQUIRED"
    else:
        step = "COMPLETED"

    return OnboardingStatus(
        step=step,
        has_active_core_consent=has_core,
        has_optional_sharing_consent=has_optional,
        has_borrower_profile=has_profile,
        segment=segment,
    )


def _issue_session_cookies(response: Response, user: User) -> None:
    token = create_access_token(subject=str(user.id), role=user.role.name)
    csrf_token = generate_csrf_token()
    set_auth_cookies(response, access_token=token, csrf_token=csrf_token)


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_borrower(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Register a new BORROWER account; public registration cannot create ADMINs."""
    normalized_email = normalize_email(str(payload.email))
    existing = db.scalars(select(User).where(User.email == normalized_email)).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    borrower_role = db.scalars(
        select(Role).where(Role.name == RoleName.BORROWER.value)
    ).first()
    if borrower_role is None:
        seeded = {r.name: r for r in seed_roles(db)}
        borrower_role = seeded[RoleName.BORROWER.value]

    user = User(
        id=uuid.uuid4(),
        email=normalized_email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role_id=borrower_role.id,
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    record_audit_event(
        db,
        action=AuditAction.USER_REGISTERED,
        entity_type=AuditEntityType.USER,
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=RoleName.BORROWER.value,
        subject_user_id=user.id,
        details={"role": RoleName.BORROWER.value},
    )
    db.commit()

    created = db.scalars(
        select(User)
        .options(selectinload(User.role), selectinload(User.borrower_profile))
        .where(User.id == user.id)
    ).one()
    _issue_session_cookies(response, created)

    return AuthSessionResponse(
        user=serialize_user_public(created),
        onboarding=compute_onboarding_status(db, created),
    )


@router.post("/login", response_model=AuthSessionResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Authenticate an existing user and issue an HttpOnly JWT cookie.

    Repeated failed attempts are throttled (HTTP 429) per IP + email and per IP.
    """
    normalized_email = normalize_email(str(payload.email))
    client_ip = _client_ip(request)
    retry_after = login_rate_limiter.retry_after_seconds(client_ip, normalized_email)
    if retry_after > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Too many failed sign-in attempts. "
                f"Please wait about {max(1, round(retry_after / 60))} minute(s) and try again."
            ),
            headers={"Retry-After": str(retry_after)},
        )
    user = db.scalars(
        select(User)
        .options(selectinload(User.role), selectinload(User.borrower_profile))
        .where(User.email == normalized_email)
    ).first()

    if user is None or not verify_password(payload.password, user.password_hash):
        login_rate_limiter.record_failure(client_ip, normalized_email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )

    login_rate_limiter.record_success(client_ip, normalized_email)
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    _issue_session_cookies(response, user)
    return AuthSessionResponse(
        user=serialize_user_public(user),
        onboarding=compute_onboarding_status(db, user),
    )


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    response: Response,
    _csrf: None = Depends(verify_csrf),
    _current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    """Clear authentication and CSRF cookies."""
    clear_auth_cookies(response)
    return {"detail": "Logged out successfully."}


@router.get("/me", response_model=AuthSessionResponse)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Return the authenticated user's profile and onboarding progress."""
    return AuthSessionResponse(
        user=serialize_user_public(current_user),
        onboarding=compute_onboarding_status(db, current_user),
    )
