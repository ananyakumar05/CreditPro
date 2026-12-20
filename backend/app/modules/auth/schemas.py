from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import validate_password_strength
from app.modules.auth.consent import ConsentType


class RegisterRequest(BaseModel):
    """Public borrower registration payload (role cannot be self-assigned)."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

    @field_validator("full_name")
    @classmethod
    def _clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return validate_password_strength(value)


class LoginRequest(BaseModel):
    """User login credentials."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    """Safe user representation that never includes password hashes."""

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    is_synthetic: bool
    last_login_at: datetime | None
    created_at: datetime


class OnboardingStatus(BaseModel):
    """Derived onboarding state for post-login frontend routing."""

    step: Literal[
        "ADMIN_READY",
        "CONSENT_REQUIRED",
        "PROFILE_REQUIRED",
        "COMPLETED",
    ]
    has_active_core_consent: bool
    has_optional_sharing_consent: bool
    has_borrower_profile: bool
    segment: str | None = None


class AuthSessionResponse(BaseModel):
    """Authenticated session snapshot."""

    user: UserPublic
    onboarding: OnboardingStatus


class ConsentPolicyItem(BaseModel):
    """Authoritative consent policy descriptor."""

    consent_type: ConsentType
    policy_version: str
    title: str
    purpose: str
    required: bool
    assessment_impact_note: str


class ConsentDecisionRequest(BaseModel):
    """Explicit consent grant or optional decline payload."""

    model_config = ConfigDict(extra="forbid")

    consent_type: ConsentType
    policy_version: str = Field(min_length=1, max_length=50)
    granted: bool


class ConsentRecordResponse(BaseModel):
    """Serialized consent history record."""

    id: uuid.UUID
    user_id: uuid.UUID
    consent_type: str
    policy_version: str
    granted: bool
    is_active: bool
    purpose: str
    granted_at: datetime
    revoked_at: datetime | None
    created_at: datetime


class AdminCreateRequest(BaseModel):
    """Payload used by an authorized ADMIN to provision another ADMIN."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

    @field_validator("full_name")
    @classmethod
    def _clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return validate_password_strength(value)


class AdminOverviewResponse(BaseModel):
    """Non-sensitive aggregate counts for the Admin dashboard placeholder."""

    total_users: int
    active_users: int
    borrower_count: int
    admin_count: int
    farmer_profiles: int
    startup_profiles: int
    pending_reviews: int = 0
    verified_evidence: int = 0
    rejected_evidence: int = 0
    borrowers_with_pending: int = 0
