"""Metadata schemas for official document management."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

DocumentType = Literal["brochure", "regulation", "curriculum", "admission_conditions", "equivalence_rules", "other"]
DocumentStatus = Literal["draft", "active", "archived", "deleted"]
IndexingStatus = Literal["queued", "running", "succeeded", "failed", "cancelled"]


class DocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Annotated[str, Field(min_length=1, max_length=250)] | None = None
    description: Annotated[str, Field(max_length=5000)] | None = None
    doc_type: DocumentType | None = None
    program_id: UUID | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        if not self.model_fields_set:
            raise ValueError("Au moins un champ doit être fourni.")
        if self.model_fields_set.intersection({"title", "doc_type", "program_id"}):
            null_fields = [
                name for name in ("title", "doc_type", "program_id")
                if name in self.model_fields_set and getattr(self, name) is None
            ]
            if null_fields:
                raise ValueError(f"Ces champs ne peuvent pas être vides : {', '.join(null_fields)}.")
        return self

    def changes(self) -> dict:
        return self.model_dump(exclude_unset=True)


class DocumentOut(BaseModel):
    id: UUID
    institution_id: UUID
    school: str
    program_id: UUID
    program_code: str
    program_name: str
    title: str
    description: str | None
    doc_type: DocumentType
    status: DocumentStatus
    original_filename: str
    current_version_id: UUID | None
    current_version_number: int | None
    current_mime_type: str | None
    current_size_bytes: int | None
    current_checksum_sha256: str | None
    current_uploaded_at: datetime | None
    created_by_id: UUID
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    # Dernière indexation pour l'assistant (table ingestion_job) : None si jamais demandée.
    indexing_status: IndexingStatus | None = None
    # Raison d'un échec, ou pages ignorées d'un PDF indexé en partie.
    indexing_message: str | None = None
    indexing_finished_at: datetime | None = None
    # Renseigné seulement dans la réponse à l'import : le fichier est illisible ou incomplet.
    extraction_warning: str | None = None


class DocumentVersionOut(BaseModel):
    id: UUID
    document_id: UUID
    version_number: int
    original_filename: str
    mime_type: str
    size_bytes: int
    checksum_sha256: str
    language: str | None
    uploaded_by_id: UUID
    uploaded_at: datetime
    is_current: bool
    # Renseigné seulement dans la réponse à l'import : le fichier est illisible ou incomplet.
    extraction_warning: str | None = None


class IngestionJobOut(BaseModel):
    """Un traitement de synchronisation avec la base vectorielle (table ingestion_job)."""

    id: UUID
    document_id: UUID
    version_id: UUID | None
    # add / update / delete : enregistrés automatiquement ; reindex : relance manuelle.
    action: Literal["add", "update", "delete", "reindex"]
    # queued = en attente, running = en cours, succeeded = terminé, failed = échoué,
    # cancelled = couvert par un traitement plus récent du même document.
    status: IndexingStatus
    current_step: Literal["extract", "chunk", "embed", "index", "cleanup"] | None
    attempt_count: int
    max_attempts: int
    run_after: datetime
    embedding_model: str | None
    passages_count: int | None
    last_error: str | None
    requested_by_id: UUID | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
