"""Configuration de l'agent : outils métier et sources autorisés (Dashboard responsable)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ToolKind = Literal["catalog", "workflow", "action"]
SourceKind = Literal["knowledge_base", "document"]


class AgentToolOut(BaseModel):
    name: str
    description: str
    kind: ToolKind
    roles: list[str] = Field(description="Rôles pour lesquels l'agent peut utiliser l'outil")
    school_scoped: bool = Field(description="Porte sur une formation : désactivable école par école")
    enabled: bool = Field(description="Autorisé au niveau global")
    disabled_for_schools: list[str] = Field(description="Écoles où l'outil est désactivé")


class AgentSettingsOut(BaseModel):
    school: str | None = Field(description="Code de l'école ; null pour le réglage global")
    disabled_tools: list[str]
    knowledge_base_enabled: bool
    uploaded_documents_enabled: bool
    updated_at: datetime | None = None
    updated_by_id: UUID | None = None


class AgentConfigOut(BaseModel):
    tools: list[AgentToolOut]
    global_settings: AgentSettingsOut
    schools: list[AgentSettingsOut] = Field(description="Réglages des écoles visibles par l'utilisateur")


class AgentSettingsUpdate(BaseModel):
    """Remplace tout le réglage (global ou d'une école)."""

    model_config = ConfigDict(extra="forbid")

    disabled_tools: list[str] = Field(default_factory=list, max_length=50)
    knowledge_base_enabled: bool = True
    uploaded_documents_enabled: bool = True


class AgentSourceOut(BaseModel):
    kind: SourceKind
    document_id: UUID | None = None
    file: str
    title: str
    school: str | None
    program_code: str | None = None
    document_status: str | None = None
    agent_enabled: bool | None = Field(None, description="Interrupteur du document (documents téléversés)")
    passages: int = Field(description="Passages indexés utilisables par la recherche")
    allowed: bool = Field(description="L'agent peut-il s'appuyer sur cette source ?")
    reason: str | None = Field(None, description="Pourquoi la source n'est pas utilisée")


class DocumentAgentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_enabled: bool
