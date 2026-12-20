from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_non_empty(value: str, *, field_label: str, min_len: int = 2) -> str:
    cleaned = value.strip()
    if len(cleaned) < min_len:
        raise ValueError(f"{field_label} must be at least {min_len} characters.")
    return cleaned


def _clean_string_list(values: list[str], *, field_label: str) -> list[str]:
    cleaned = [item.strip() for item in values if item and item.strip()]
    if not cleaned:
        raise ValueError(f"{field_label} must contain at least one item.")
    # Preserve order while removing case-insensitive duplicates
    seen: set[str] = set()
    unique: list[str] = []
    for item in cleaned:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


class FarmerDetailsSchema(BaseModel):
    """Structured initial agricultural metadata for FARMER borrowers."""

    model_config = ConfigDict(extra="forbid")

    primary_crops: list[str] = Field(min_length=1, max_length=10)
    cropping_seasons: list[str] = Field(min_length=1, max_length=4)
    landholding_band: Literal[
        "marginal_lt_1_ha",
        "small_1_2_ha",
        "medium_2_10_ha",
        "large_gt_10_ha",
        "leased_or_tenant",
    ]
    irrigation_source: Literal[
        "rainfed",
        "canal",
        "borewell",
        "drip_sprinkler",
        "mixed",
    ]
    selling_channel: Literal[
        "mandi_apmc",
        "fpo_cooperative",
        "direct_buyer",
        "contract_farming",
        "mixed",
    ]

    @field_validator("primary_crops")
    @classmethod
    def _validate_crops(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value, field_label="Primary crops")

    @field_validator("cropping_seasons")
    @classmethod
    def _validate_seasons(cls, value: list[str]) -> list[str]:
        return _clean_string_list(value, field_label="Cropping seasons")


class StartupDetailsSchema(BaseModel):
    """Structured initial business metadata for STARTUP borrowers."""

    model_config = ConfigDict(extra="forbid")

    entity_type: Literal[
        "sole_proprietorship",
        "partnership",
        "llp",
        "private_limited",
        "opc",
    ]
    registration_status: Literal[
        "unregistered_early",
        "udyam_registered",
        "dpiit_recognized",
        "mca_incorporated",
    ]
    operating_stage: Literal["pre_revenue", "early_revenue", "growth"]
    team_size_band: Literal["1_2", "3_10", "11_50", "50_plus"]
    revenue_model: Literal["b2b", "b2c", "b2b2c", "saas", "marketplace", "d2c"]


class _BaseOnboardingRequest(BaseModel):
    """Shared profile attributes across all borrower segments."""

    model_config = ConfigDict(extra="forbid")

    entity_name: str = Field(min_length=2, max_length=200)
    state: str = Field(min_length=2, max_length=100)
    district: str = Field(min_length=2, max_length=100)
    years_active: int = Field(ge=0, le=100)

    @field_validator("entity_name")
    @classmethod
    def _validate_entity_name(cls, value: str) -> str:
        return _clean_non_empty(value, field_label="Entity name")

    @field_validator("state")
    @classmethod
    def _validate_state(cls, value: str) -> str:
        return _clean_non_empty(value, field_label="State")

    @field_validator("district")
    @classmethod
    def _validate_district(cls, value: str) -> str:
        return _clean_non_empty(value, field_label="District")


class FarmerOnboardingRequest(_BaseOnboardingRequest):
    """Onboarding payload for FARMER borrowers."""

    primary_activity: str = Field(min_length=2, max_length=255)
    details: FarmerDetailsSchema

    @field_validator("primary_activity")
    @classmethod
    def _validate_activity(cls, value: str) -> str:
        return _clean_non_empty(value, field_label="Primary agricultural activity")


class StartupOnboardingRequest(_BaseOnboardingRequest):
    """Onboarding payload for STARTUP borrowers."""

    sector: str = Field(min_length=2, max_length=255)
    details: StartupDetailsSchema

    @field_validator("sector")
    @classmethod
    def _validate_sector(cls, value: str) -> str:
        return _clean_non_empty(value, field_label="Sector")


class BorrowerProfileUpdateRequest(_BaseOnboardingRequest):
    """Update payload for an existing borrower profile within its current segment."""

    primary_activity: str = Field(min_length=2, max_length=255)
    segment_details: dict[str, Any]

    @field_validator("primary_activity")
    @classmethod
    def _validate_activity(cls, value: str) -> str:
        return _clean_non_empty(value, field_label="Primary activity")


class BorrowerProfileResponse(BaseModel):
    """Serialized borrower profile."""

    id: uuid.UUID
    user_id: uuid.UUID
    segment: str
    entity_name: str
    state: str | None
    district: str | None
    primary_activity: str | None
    years_active: int | None
    segment_details: dict[str, Any]
    created_at: datetime
    updated_at: datetime
