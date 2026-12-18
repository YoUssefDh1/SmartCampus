"""Configuration de l'agent : outils métier et sources autorisés (Dashboard responsable).

- Lecture : responsables (leur école), direction et administrateur (toutes les écoles).
- Réglage global : administrateur. Réglage d'une école et documents : son responsable ou
  l'administrateur.
"""
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Query

from app.core.security import MANAGER_ROLES, Actor, Role, require_roles
from app.db.session import get_db
from app.schemas.agent_config import AgentConfigOut, AgentSettingsUpdate, AgentSourceOut, DocumentAgentUpdate
from app.schemas.common import ErrorResponse
from app.services import agent_config_service as svc

router = APIRouter(prefix="/agent/config", tags=["Configuration de l'agent"])

reader = require_roles(*MANAGER_ROLES, Role.DIRECTION, Role.ADMIN)
manager = require_roles(*MANAGER_ROLES, Role.ADMIN)
admin = require_roles(Role.ADMIN)
ERRORS = {404: {"model": ErrorResponse, "description": "École ou document introuvable"}}


@router.get("", response_model=AgentConfigOut,
            summary="Outils et réglages de l'agent (global et par école)")
def get_config(actor: Actor = Depends(reader), conn: psycopg.Connection = Depends(get_db)):
    return svc.get_config(conn, actor)


@router.put("/global", response_model=AgentConfigOut,
            summary="Régler l'agent pour toutes les écoles (administrateur)")
def update_global(body: AgentSettingsUpdate, actor: Actor = Depends(admin),
                  conn: psycopg.Connection = Depends(get_db)):
    return svc.update_global(conn, actor, body)


@router.put("/schools/{school}", response_model=AgentConfigOut, responses=ERRORS,
            summary="Régler l'agent pour une école (outils des formations et sources)")
def update_school(school: str, body: AgentSettingsUpdate, actor: Actor = Depends(manager),
                  conn: psycopg.Connection = Depends(get_db)):
    return svc.update_school(conn, actor, school, body)


@router.get("/sources", response_model=list[AgentSourceOut],
            summary="Sources consultables par l'agent, avec leur état effectif")
def list_sources(school: str | None = Query(None, max_length=20), actor: Actor = Depends(reader),
                 conn: psycopg.Connection = Depends(get_db)):
    return svc.list_sources(conn, actor, school)


@router.put("/sources/documents/{document_id}", response_model=AgentSourceOut, responses=ERRORS,
            summary="Autoriser ou retirer un document téléversé des réponses de l'agent")
def set_document(document_id: UUID, body: DocumentAgentUpdate, actor: Actor = Depends(manager),
                 conn: psycopg.Connection = Depends(get_db)):
    return svc.set_document_enabled(conn, actor, document_id, body.agent_enabled)
