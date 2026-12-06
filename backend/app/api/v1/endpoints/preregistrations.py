"""Candidate preregistration drafts and submission."""

from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Query

from app.core.security import Actor, get_current_actor
from app.db.session import get_db
from app.schemas.preregistration import (
    PreregistrationDraftInput,
    PreregistrationDraftOut,
    PreregistrationDraftPage,
    PreregistrationOut,
    PreregistrationPage,
    PreregistrationSubmitRequest,
)
from app.services import preregistration_service as svc

router = APIRouter(prefix="/preregistrations", tags=["Préinscriptions"])


@router.post("", response_model=PreregistrationDraftOut, status_code=201,
             summary="Créer un brouillon de préinscription")
def create_draft(
    data: PreregistrationDraftInput,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationDraftOut:
    return svc.create_draft(conn, actor, data)


@router.get("/me/drafts", response_model=PreregistrationDraftPage, summary="Lister ses brouillons")
def list_my_drafts(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationDraftPage:
    return svc.list_drafts(conn, actor, page=page, size=size)


@router.get("/drafts/{draft_id}", response_model=PreregistrationDraftOut,
            summary="Consulter son brouillon")
def get_draft(
    draft_id: UUID,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationDraftOut:
    return svc.get_draft(conn, actor, draft_id)


@router.patch("/drafts/{draft_id}", response_model=PreregistrationDraftOut,
              summary="Modifier un brouillon")
def update_draft(
    draft_id: UUID,
    data: PreregistrationDraftInput,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationDraftOut:
    return svc.update_draft(conn, actor, draft_id, data)


@router.post("/drafts/{draft_id}/submit", response_model=PreregistrationOut, status_code=201,
             summary="Valider les champs et soumettre la préinscription")
def submit_draft(
    draft_id: UUID,
    request: PreregistrationSubmitRequest,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationOut:
    return svc.submit_draft(conn, actor, draft_id, request)


@router.get("/me", response_model=PreregistrationPage, summary="Lister ses préinscriptions soumises")
def list_my_preregistrations(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationPage:
    return svc.list_mine(conn, actor, page=page, size=size)
