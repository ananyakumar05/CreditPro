from __future__ import annotations

import secrets
import uuid
from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.security import decode_access_token
from app.db.session import get_db
from app.modules.auth.consent import ConsentType, has_active_consent
from app.modules.auth.models import RoleName, User


CORE_CONSENT_REQUIRED_DETAIL = (
    "Active core platform processing consent is required for this action. "
    "Your existing records are kept. Restore consent from your dashboard to continue."
)


def verify_csrf(request: Request) -> None:
    """Verify double-submit CSRF cookie and X-CSRF-Token header for mutations."""
    csrf_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME)
    csrf_header = request.headers.get("X-CSRF-Token")
    if (
        not csrf_cookie
        or not csrf_header
        or not secrets.compare_digest(csrf_cookie, csrf_header)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF verification failed.",
        )


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """Authenticate current user from HttpOnly JWT access cookie."""
    token = request.cookies.get(settings.ACCESS_COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    try:
        payload = decode_access_token(token)
        user_id = uuid.UUID(str(payload["sub"]))
    except (ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication session.",
        ) from exc

    user = db.scalars(
        select(User)
        .options(selectinload(User.role), selectinload(User.borrower_profile))
        .where(User.id == user_id)
    ).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication session is no longer valid.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )
    return user


def require_role(*allowed_roles: RoleName) -> Callable[[User], User]:
    """Build a FastAPI dependency enforcing role-based access control."""
    allowed_values = {role.value for role in allowed_roles}

    def _role_guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role is None or current_user.role.name not in allowed_values:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return _role_guard


def require_active_core_consent(
    current_user: User = Depends(require_role(RoleName.BORROWER)),
    db: Session = Depends(get_db),
) -> User:
    """Ensure the borrower holds active core processing consent.

    Used for onboarding and for any action that creates or changes processed
    borrower data. Existing records are never deleted when consent is withdrawn.
    """
    if not has_active_consent(
        db,
        user_id=current_user.id,
        consent_type=ConsentType.CORE_PLATFORM_PROCESSING,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=CORE_CONSENT_REQUIRED_DETAIL,
        )
    return current_user
