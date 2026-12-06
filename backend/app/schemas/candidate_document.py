"""Schemas for candidate-owned academic documents and extracted data."""

import json
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

CandidateDocumentType = Literal["transcript", "subject_description", "identity", "other"]
CandidateDocumentUploadType = Literal["transcript", "subject_description"]
ExtractionStatus = Literal["extracted", "needs_review", "failed"]


class CandidateDocumentOut(BaseModel):
    id: UUID
    doc_type: CandidateDocumentType
    original_filename: str
    mime_type: str
    size_bytes: int
    created_at: datetime
    extracted_text: str | None
    extracted_data: dict[str, Any]
    extraction_status: ExtractionStatus
    extraction_warning: str | None


class CandidateDocumentCorrection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    extracted_data: dict[str, Any] = Field(
        description="Données extraites corrigées par le candidat (ex. liste de matières, notes et crédits)."
    )

    @model_validator(mode="after")
    def limit_extracted_data_size(self):
        if len(json.dumps(self.extracted_data, ensure_ascii=False)) > 100_000:
            raise ValueError("Les données corrigées ne peuvent pas dépasser 100 Ko.")
        return self


class CandidateDocumentPage(BaseModel):
    items: list[CandidateDocumentOut]
    total: int
    page: Annotated[int, Field(ge=1)]
    size: Annotated[int, Field(ge=1, le=100)]
