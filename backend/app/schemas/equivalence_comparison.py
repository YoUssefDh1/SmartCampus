"""Schemas for indicative candidate-to-curriculum comparisons."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EquivalenceComparisonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program_id: UUID
    curriculum_id: UUID


class ComparisonDimensions(BaseModel):
    name: float = Field(ge=0, le=100)
    content: float | None = Field(None, ge=0, le=100)
    competencies: float | None = Field(None, ge=0, le=100)
    credits: float | None = Field(None, ge=0, le=100)
    hours: float | None = Field(None, ge=0, le=100)


class MatchedSubject(BaseModel):
    candidate_subject_name: str
    official_subject_name: str
    official_subject_code: str
    score_percent: float = Field(ge=0, le=100)
    dimensions: ComparisonDimensions
    candidate_credits: float | None
    official_credits: float | None
    candidate_hours: float | None
    official_hours: float | None


class MissingOfficialSubject(BaseModel):
    name: str
    code: str
    credits: float | None
    hours: float | None
    is_mandatory: bool


class EquivalenceComparisonResult(BaseModel):
    program_id: UUID
    program_name: str
    curriculum_id: UUID
    specialty_name: str | None
    academic_year: str
    curriculum_version: int
    indicator_percent: float = Field(ge=0, le=100)
    matching_threshold_percent: float = Field(ge=0, le=100)
    candidate_subjects_count: int
    official_subjects_count: int
    matched_subjects_count: int
    missing_subjects_count: int
    matched_subjects: list[MatchedSubject]
    missing_subjects: list[MissingOfficialSubject]
    unmatched_candidate_subjects: list[str]
    dimensions_used: list[Literal["name", "content", "competencies", "credits", "hours"]]
    warnings: list[str]
    method: str


EquivalenceReportStatus = Literal["to_review", "validated", "refused"]


class EquivalenceReportOut(EquivalenceComparisonResult):
    id: UUID
    candidate_id: UUID
    candidate_name: str
    candidate_email: str
    status: EquivalenceReportStatus
    created_at: datetime
    decided_at: datetime | None
    decision_comment: str | None
    decided_by_name: str | None


class EquivalenceReportPage(BaseModel):
    items: list[EquivalenceReportOut]
    total: int
    page: int
    size: int


class EquivalenceReportDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["validated", "refused"]
    decision_comment: str | None = Field(None, max_length=2000)
