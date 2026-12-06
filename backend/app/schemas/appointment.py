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

    status: Literal["confirmed", "cancelled"] | None = None
    slot_id: UUID | None = None

    @model_validator(mode="after")
    def require_action(self):
        if self.status is None and self.slot_id is None:
            raise ValueError("Indiquez un statut ou un nouveau créneau.")
        if self.status == "cancelled" and self.slot_id is not None:
            raise ValueError("Un rendez-vous annulé ne peut pas être déplacé.")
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
    created_at: datetime
    updated_at: datetime
