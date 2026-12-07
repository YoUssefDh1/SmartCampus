"""Schemas for interviewer availability and candidate interviews."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class InterviewSlotCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    starts_at: datetime
    ends_at: datetime
    location_or_link: str | None = Field(None, max_length=2000)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("La date et l'heure doivent inclure un fuseau horaire.")
        return value

    @model_validator(mode="after")
    def validate_period(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("La fin du créneau doit être postérieure à son début.")
        return self


class InterviewSlotUpdate(BaseModel):
    """Modifier un créneau encore libre : horaires et/ou salle."""
    model_config = ConfigDict(extra="forbid")

    starts_at: datetime | None = None
    ends_at: datetime | None = None
    location_or_link: str | None = Field(None, max_length=2000)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("La date et l'heure doivent inclure un fuseau horaire.")
        return value

    @model_validator(mode="after")
    def validate_period(self):
        if (self.starts_at is None) != (self.ends_at is None):
            raise ValueError("Indiquez à la fois le début et la fin du créneau.")
        if self.starts_at is not None and self.ends_at <= self.starts_at:
            raise ValueError("La fin du créneau doit être postérieure à son début.")
        return self


class InterviewSlotOut(BaseModel):
    id: UUID
    interviewer_id: UUID
    interviewer_name: str
    starts_at: datetime
    ends_at: datetime
    location_or_link: str | None
    is_available: bool
    created_at: datetime


class AppointmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preregistration_id: UUID
    slot_id: UUID


class AppointmentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["confirmed", "cancelled", "completed", "no_show"] | None = None
    slot_id: UUID | None = None
    # Motif d'annulation, montré au candidat.
    reason: str | None = Field(None, max_length=500)
    # Avis de l'intervieweur à l'issue de l'entretien, lu par le responsable seulement.
    assessment: Literal["favorable", "reserved", "unfavorable"] | None = None
    comment: str | None = Field(None, max_length=2000)

    @field_validator("comment", mode="before")
    @classmethod
    def strip_comment(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @model_validator(mode="after")
    def require_action(self):
        if self.status is None and self.slot_id is None:
            raise ValueError("Indiquez un statut ou un nouveau créneau.")
        if self.status in {"cancelled", "completed", "no_show"} and self.slot_id is not None:
            raise ValueError("Un rendez-vous annulé ou terminé ne peut pas être déplacé.")
        if self.reason is not None and self.status != "cancelled":
            raise ValueError("Un motif ne s'indique que pour une annulation.")
        if self.assessment is not None and self.status != "completed":
            raise ValueError("Un avis ne s'indique qu'à l'issue de l'entretien.")
        if self.comment is not None and self.status not in {"completed", "no_show"}:
            raise ValueError("Une note ne s'indique qu'à l'issue de l'entretien.")
        return self


class AppointmentOut(BaseModel):
    id: UUID
    preregistration_id: UUID
    candidate_id: UUID
    candidate_name: str
    candidate_email: str
    program_id: UUID
    program_name: str
    slot_id: UUID
    interviewer_id: UUID
    interviewer_name: str
    starts_at: datetime
    ends_at: datetime
    location_or_link: str | None
    status: Literal["proposed", "confirmed", "cancelled", "completed", "no_show"]
    confirmed_at: datetime | None
    cancellation_reason: str | None = None
    # Réservés au personnel : vidés avant d'être renvoyés au candidat.
    assessment: Literal["favorable", "reserved", "unfavorable"] | None = None
    assessment_comment: str | None = None
    outcome_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class DossierDocument(BaseModel):
    id: UUID
    doc_type: str
    original_filename: str
    extraction_status: str
    created_at: datetime


class DossierReport(BaseModel):
    id: UUID
    program_name: str
    indicator_percent: float | None
    status: str
    created_at: datetime


class AppointmentDossier(BaseModel):
    """Ce que le chargé d'entretiens doit savoir avant de recevoir le candidat."""
    appointment_id: UUID
    candidate_name: str
    candidate_email: str
    program_name: str
    specialty_name: str | None
    academic_year: str
    phone: str
    school_level: str
    declared_average: float | None
    preregistration_status: str
    submitted_at: datetime
    documents: list[DossierDocument]
    equivalence_reports: list[DossierReport]
