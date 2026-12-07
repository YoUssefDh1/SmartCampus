"""Candidate comparison and staff review routes for equivalence reports."""

from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Query

from app.schemas.common import ErrorResponse
from app.core.errors import ForbiddenError
from app.core.security import CATALOG_WRITE_ROLES, Actor, Role, get_current_actor, require_roles
from app.db.session import get_db
from app.schemas.equivalence_comparison import (
    EquivalenceComparisonRequest,
    EquivalenceComparisonResult,
    EquivalenceReportDecision,
    EquivalenceReportOut,
    EquivalenceReportPage,
    EquivalenceReportStatus,
)
from app.services import equivalence_report_service as svc
from app.services.equivalence_comparison_service import compare_candidate_curriculum

router = APIRouter(prefix="/candidates/me/equivalence-comparisons", tags=["Candidats"])
reviewer = require_roles(*CATALOG_WRITE_ROLES)


@router.post("", response_model=EquivalenceReportOut, status_code=201,
             summary="Créer et enregistrer un rapport de comparaison")
def compare_my_subjects(
    request: EquivalenceComparisonRequest,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> EquivalenceReportOut:
    return svc.create_report(conn, actor, request.program_id, request.curriculum_id)


@router.post("/preview", response_model=EquivalenceComparisonResult,
             summary="Comparer sans enregistrer ni transmettre le rapport")
def preview_my_comparison(
    request: EquivalenceComparisonRequest,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> EquivalenceComparisonResult:
    """Auto-évaluation : rien n'est transmis au responsable tant que le candidat ne joint pas le rapport."""
    if actor.role != Role.CANDIDATE or actor.user_id is None:
        raise ForbiddenError("Un compte candidat authentifié est requis.")
    return compare_candidate_curriculum(conn, actor, request.program_id, request.curriculum_id)


@router.get("", response_model=EquivalenceReportPage, summary="Lister ses rapports de comparaison")
def list_my_reports(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> EquivalenceReportPage:
    return svc.list_candidate_reports(conn, actor, page=page, size=size)


@router.get("/{report_id}", response_model=EquivalenceReportOut,
            responses={404: {"model": ErrorResponse}}, summary="Consulter un de ses rapports")
def get_my_report(
    report_id: UUID,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> EquivalenceReportOut:
    return svc.get_candidate_report(conn, actor, report_id)


review_router = APIRouter(prefix="/equivalence-reports", tags=["Décisions d'équivalence"])


@review_router.get("", response_model=EquivalenceReportPage, summary="Rapports à examiner")
def list_reports_for_review(
    status: Annotated[EquivalenceReportStatus | None, Query()] = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    actor: Actor = Depends(reviewer),
    conn: psycopg.Connection = Depends(get_db),
) -> EquivalenceReportPage:
    return svc.list_reports_for_review(conn, actor, status=status, page=page, size=size)


@review_router.patch("/{report_id}/decision", response_model=EquivalenceReportOut,
                     summary="Valider ou refuser un rapport")
def decide_report(
    report_id: UUID,
    decision: EquivalenceReportDecision,
    actor: Actor = Depends(reviewer),
    conn: psycopg.Connection = Depends(get_db),
) -> EquivalenceReportOut:
    return svc.decide_report(conn, actor, report_id, decision)


@review_router.post("/{report_id}/reopen", response_model=EquivalenceReportOut,
                    summary="Rouvrir un rapport décidé pour corriger la décision")
def reopen_report(
    report_id: UUID,
    actor: Actor = Depends(reviewer),
    conn: psycopg.Connection = Depends(get_db),
) -> EquivalenceReportOut:
    return svc.reopen_report(conn, actor, report_id)
