"""Candidate preregistration drafts and submission."""

from typing import Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse

from app.core.security import Actor, get_current_actor
from app.db.session import get_db
from app.schemas.preregistration import (
    PreregistrationDecision,
    PreregistrationDraftInput,
    PreregistrationDraftOut,
    PreregistrationDraftPage,
    PreregistrationOut,
    PreregistrationPage,
    PreregistrationReviewOut,
    PreregistrationReviewPage,
    PreregistrationSubmitRequest,
)
from app.services import candidate_document_service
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


@router.post("/{preregistration_id}/withdraw", response_model=PreregistrationOut,
             summary="Retirer sa préinscription")
def withdraw_preregistration(
    preregistration_id: UUID,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationOut:
    return svc.withdraw(conn, actor, preregistration_id)


review_router = APIRouter(prefix="/preregistration-reviews", tags=["Traitement des préinscriptions"])


@review_router.get("", response_model=PreregistrationReviewPage, summary="File des préinscriptions")
def list_for_review(
    status: str | None = Query(None, max_length=30, description="open, closed ou un statut précis"),
    q: str | None = Query(None, max_length=100, description="Nom, e-mail ou formation"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    sort: Literal["oldest", "newest", "program"] = Query("oldest"),
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationReviewPage:
    return svc.list_for_review(conn, actor, status=status, query=q, page=page, size=size, sort=sort)


@review_router.get("/{preregistration_id}", response_model=PreregistrationReviewOut,
                   summary="Dossier complet d'une préinscription")
def get_for_review(
    preregistration_id: UUID,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationReviewOut:
    return svc.get_for_review(conn, actor, preregistration_id)


@review_router.patch("/{preregistration_id}/decision", response_model=PreregistrationReviewOut,
                     summary="Décider d'une préinscription")
def decide(
    preregistration_id: UUID,
    decision: PreregistrationDecision,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationReviewOut:
    return svc.decide(conn, actor, preregistration_id, decision)


@review_router.post("/{preregistration_id}/decision/undo", response_model=PreregistrationReviewOut,
                    summary="Annuler sa décision dans les minutes qui suivent")
def undo_decision(
    preregistration_id: UUID,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> PreregistrationReviewOut:
    return svc.undo_decision(conn, actor, preregistration_id)


@review_router.get("/{preregistration_id}/documents/{document_id}/download",
                   summary="Télécharger un document du dossier")
def download_review_document(
    preregistration_id: UUID,
    document_id: UUID,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
):
    document = svc.review_document_file(conn, actor, preregistration_id, document_id)
    path = candidate_document_service.stored_path(document["storage_path"])
    return FileResponse(path, media_type=document["mime_type"], filename=document["original_filename"])
