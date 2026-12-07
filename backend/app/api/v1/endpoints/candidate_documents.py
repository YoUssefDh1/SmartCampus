"""Candidate-owned academic document uploads and extraction corrections."""

from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from fastapi.responses import FileResponse

from app.core.security import Actor, get_current_actor
from app.db.session import get_db
from app.schemas.candidate_document import (
    CandidateDocumentCorrection,
    CandidateDocumentOut,
    CandidateDocumentPage,
    CandidateDocumentUploadType,
)
from app.services import candidate_document_service as svc

router = APIRouter(prefix="/candidates/me/documents", tags=["Candidats"])


@router.post("", response_model=CandidateDocumentOut, status_code=201, summary="Déposer un relevé ou descriptif")
def upload_candidate_document(
    doc_type: Annotated[CandidateDocumentUploadType, Form()],
    file: Annotated[UploadFile, File()],
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
):
    return svc.create_document(conn, actor, doc_type, file)


@router.get("", response_model=CandidateDocumentPage, summary="Lister ses documents académiques")
def list_candidate_documents(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
):
    return svc.list_documents(conn, actor, page=page, size=size)


@router.get("/{document_id}", response_model=CandidateDocumentOut, summary="Consulter le résultat d'extraction")
def get_candidate_document(
    document_id: UUID,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
):
    return svc.get_document(conn, actor, document_id)


@router.patch("/{document_id}/extraction", response_model=CandidateDocumentOut,
              summary="Corriger les données extraites")
def correct_candidate_document(
    document_id: UUID,
    correction: CandidateDocumentCorrection,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
):
    return svc.correct_extraction(conn, actor, document_id, correction)


@router.get("/{document_id}/download", summary="Télécharger son document")
def download_candidate_document(
    document_id: UUID,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
):
    path, mime_type, filename = svc.document_file(conn, actor, document_id)
    return FileResponse(path, media_type=mime_type, filename=filename)


@router.delete("/{document_id}", status_code=204, response_class=Response, summary="Supprimer son document")
def delete_candidate_document(
    document_id: UUID,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> Response:
    svc.delete_document(conn, actor, document_id)
    return Response(status_code=204)
