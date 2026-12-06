"""Schemas for candidate preregistration drafts and submissions."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.catalog import AcademicYear, Grade20


class PreregistrationDraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program_id: UUID | None = None
    specialty_id: UUID | None = None
    academic_year: AcademicYear | None = None
    phone: str | None = Field(None, max_length=30)
    school_level: str | None = Field(None, max_length=150)
    declared_average: Grade20 | None = None

    @field_validator("phone", "school_level", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Ce champ doit être du texte.")
        normalized = value.strip()
        return normalized or None


class PreregistrationDraftOut(BaseModel):
    id: UUID
    candidate_id: UUID
    candidate_name: str
    candidate_email: str
    program_id: UUID | None
    program_code: str | None
    program_name: str | None
    specialty_id: UUID | None
    specialty_name: str | None
    academic_year: str | None
    phone: str | None
    school_level: str | None
    declared_average: Decimal | None
    status: Literal["draft", "submitted"]
    preregistration_id: UUID | None
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None


class PreregistrationDraftPage(BaseModel):
    items: list[PreregistrationDraftOut]
    total: int
    page: int
    size: int


class PreregistrationSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data_processing_consent: bool = Field(
        description="Consentement explicite au traitement des données pour la préinscription."
    )

    @field_validator("data_processing_consent")
    @classmethod
    def require_consent(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Le consentement au traitement des données est obligatoire pour soumettre.")
        return value


class PreregistrationOut(BaseModel):
    id: UUID
    candidate_id: UUID
    candidate_name: str
    candidate_email: str
    program_id: UUID
    program_code: str
    program_name: str
    specialty_id: UUID | None
    specialty_name: str | None
    academic_year: str
    phone: str
    school_level: str
    declared_average: Decimal | None
    status: str
    consent_id: UUID
    created_at: datetime
    updated_at: datetime


class PreregistrationPage(BaseModel):
    items: list[PreregistrationOut]
    total: int
    page: int
    size: int
