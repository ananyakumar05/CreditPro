from __future__ import annotations

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.dependencies import require_active_core_consent, require_role
from app.modules.auth.models import RoleName, User
from app.modules.borrowers.models import BorrowerProfile

PROFILE_REQUIRED_DETAIL = "Complete your borrower profile before working with evidence."


def _load_profile(db: Session, user: User) -> BorrowerProfile:
    profile = db.scalars(
        select(BorrowerProfile).where(BorrowerProfile.user_id == user.id)
    ).first()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=PROFILE_REQUIRED_DETAIL)
    return profile


def get_current_borrower_profile(
    current_user: User = Depends(require_role(RoleName.BORROWER)),
    db: Session = Depends(get_db),
) -> BorrowerProfile:
    """The authenticated borrower's own profile (read access; consent not required)."""
    return _load_profile(db, current_user)


def get_consented_borrower_profile(
    current_user: User = Depends(require_active_core_consent),
    db: Session = Depends(get_db),
) -> BorrowerProfile:
    """The borrower's own profile, for actions that create or change processed data."""
    return _load_profile(db, current_user)
