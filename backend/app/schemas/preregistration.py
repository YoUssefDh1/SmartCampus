"""Schemas for candidate preregistration drafts and submissions."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.catalog import AcademicYear, Grade20
from app.schemas.equivalence_comparison import EquivalenceReportOut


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
    decision_comment: str | None = None
    decided_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class PreregistrationPage(BaseModel):
    items: list[PreregistrationOut]
    total: int
    page: int
    size: int


PreregistrationReviewStatus = Literal["validated", "complement_required", "accepted", "rejected"]


class PreregistrationDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: PreregistrationReviewStatus
    comment: str | None = Field(None, max_length=2000)
    # Accepter sans relevé de notes ou sans entretien passé exige un accord explicite (tracé).
    acknowledge_missing: bool = False

    @field_validator("comment", mode="before")
    @classmethod
    def strip_comment(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.strip() or None
        return value


class PreregistrationHistoryEntry(BaseModel):
    from_status: str | None
    to_status: str
    changed_by_name: str | None
    changed_at: datetime


class ReviewDocument(BaseModel):
    id: UUID
    doc_type: str
    original_filename: str
    extraction_status: str
    created_at: datetime


class ReviewReport(BaseModel):
    id: UUID
    program_name: str
    indicator_percent: float | None
    status: str
    created_at: datetime


class ReviewInterview(BaseModel):
    id: UUID
    status: str
    starts_at: datetime
    interviewer_name: str | None
    cancellation_reason: str | None
    assessment: str | None = None
    assessment_comment: str | None = None


class PreregistrationReviewOut(PreregistrationOut):
    institution_code: str
    decided_by_name: str | None = None
    history: list[PreregistrationHistoryEntry] = []
    documents: list[ReviewDocument] = []
    equivalence_reports: list[EquivalenceReportOut] = []
    interviews: list[ReviewInterview] = []
    # Fenêtre pendant laquelle l'auteur de la décision peut l'annuler (None : rien à annuler).
    undo_until: datetime | None = None


class PreregistrationReviewItem(PreregistrationOut):
    institution_code: str


class PreregistrationReviewPage(BaseModel):
    items: list[PreregistrationReviewItem]
    total: int
    page: int
    size: int
