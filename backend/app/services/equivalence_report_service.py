"""Persistence and human review workflow for candidate equivalence reports."""

from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.security import Actor, Role
from app.schemas.common import Page
from app.schemas.equivalence_comparison import (
    EquivalenceComparisonResult,
    EquivalenceReportDecision,
    EquivalenceReportOut,
    EquivalenceReportStatus,
)
from app.services.db_utils import audit
from app.services.equivalence_comparison_service import compare_candidate_curriculum

_REPORT_SELECT = """
SELECT r.id, r.candidate_id, u.first_name || ' ' || u.last_name AS candidate_name,
       u.email AS candidate_email, r.comparison, r.status, r.created_at, r.decided_at,
       r.decision_comment, reviewer.first_name || ' ' || reviewer.last_name AS decided_by_name
  FROM equivalence_report r
  JOIN app_user u ON u.id = r.candidate_id
  LEFT JOIN app_user reviewer ON reviewer.id = r.decided_by_id
"""


def _report_out(row: dict) -> EquivalenceReportOut:
    comparison = row["comparison"]
    return EquivalenceReportOut(
        **comparison,
        id=row["id"],
        candidate_id=row["candidate_id"],
        candidate_name=row["candidate_name"],
        candidate_email=row["candidate_email"],
        status=row["status"],
        created_at=row["created_at"],
        decided_at=row["decided_at"],
        decision_comment=row["decision_comment"],
        decided_by_name=row["decided_by_name"],
    )


def create_report(
    conn: psycopg.Connection, actor: Actor, program_id: UUID, curriculum_id: UUID
) -> EquivalenceReportOut:
    if actor.role != Role.CANDIDATE or actor.user_id is None:
        raise ForbiddenError("Un compte candidat authentifié est requis.")

    with conn.transaction():
        comparison: EquivalenceComparisonResult = compare_candidate_curriculum(
            conn, actor, program_id, curriculum_id
        )
        created = conn.execute(
            """
            INSERT INTO equivalence_report (candidate_id, program_id, curriculum_id, comparison)
            VALUES (%s, %s, %s, %s)
            RETURNING id
            """,
            (actor.user_id, program_id, curriculum_id, Jsonb(comparison.model_dump(mode="json"))),
        ).fetchone()
        row = conn.execute(
            _REPORT_SELECT + " WHERE r.id = %s",
            (created["id"],),
        ).fetchone()
        audit(
            conn, actor, "equivalence_report.create", "equivalence_report", created["id"],
            {
                "program_id": program_id,
                "curriculum_id": curriculum_id,
                "indicator_percent": comparison.indicator_percent,
            },
        )
    return _report_out(row)


def list_candidate_reports(
    conn: psycopg.Connection, actor: Actor, *, page: int = 1, size: int = 20
) -> Page[EquivalenceReportOut]:
    if actor.role != Role.CANDIDATE or actor.user_id is None:
        raise ForbiddenError("Un compte candidat authentifié est requis.")
    total = conn.execute(
        "SELECT count(*) AS n FROM equivalence_report WHERE candidate_id = %s",
        (actor.user_id,),
    ).fetchone()["n"]
    rows = conn.execute(
        _REPORT_SELECT + """
         WHERE r.candidate_id = %s
         ORDER BY r.created_at DESC, r.id
         LIMIT %s OFFSET %s
        """,
        (actor.user_id, size, (page - 1) * size),
    ).fetchall()
    return Page[EquivalenceReportOut](
        items=[_report_out(row) for row in rows], total=total, page=page, size=size
    )


def get_candidate_report(
    conn: psycopg.Connection, actor: Actor, report_id: UUID
) -> EquivalenceReportOut:
    if actor.role != Role.CANDIDATE or actor.user_id is None:
        raise ForbiddenError("Un compte candidat authentifié est requis.")
    row = conn.execute(
        _REPORT_SELECT + " WHERE r.id = %s AND r.candidate_id = %s",
        (report_id, actor.user_id),
    ).fetchone()
    if not row:
        raise NotFoundError("Rapport d'équivalence introuvable.")
    return _report_out(row)


def list_reports_for_review(
    conn: psycopg.Connection,
    actor: Actor,
    *,
    status: EquivalenceReportStatus | None = None,
    page: int = 1,
    size: int = 20,
) -> Page[EquivalenceReportOut]:
    institution_id = actor.scoped_institution_id()
    filters = [
        "(%s::text IS NULL OR r.status = %s)",
        "(%s::uuid IS NULL OR p.institution_id = %s)",
    ]
    params = [status, status, institution_id, institution_id]
    where = " WHERE " + " AND ".join(filters)
    total = conn.execute(
        "SELECT count(*) AS n FROM equivalence_report r "
        "JOIN program p ON p.id = r.program_id" + where,
        params,
    ).fetchone()["n"]
    rows = conn.execute(
        _REPORT_SELECT + " JOIN program p ON p.id = r.program_id" + where
        + " ORDER BY CASE r.status WHEN 'to_review' THEN 0 ELSE 1 END, r.created_at, r.id"
        + " LIMIT %s OFFSET %s",
        [*params, size, (page - 1) * size],
    ).fetchall()
    return Page[EquivalenceReportOut](
        items=[_report_out(row) for row in rows], total=total, page=page, size=size
    )


def decide_report(
    conn: psycopg.Connection,
    actor: Actor,
    report_id: UUID,
    decision: EquivalenceReportDecision,
) -> EquivalenceReportOut:
    if actor.role not in (Role.IIT_MANAGER, Role.ISB_MANAGER, Role.ADMIN) or actor.user_id is None:
        raise ForbiddenError("Un responsable académique ou un administrateur doit prendre la décision.")

    with conn.transaction():
        current = conn.execute(
            """
            SELECT r.status, p.institution_id
              FROM equivalence_report r JOIN program p ON p.id = r.program_id
             WHERE r.id = %s
             FOR UPDATE OF r
            """,
            (report_id,),
        ).fetchone()
        if not current:
            raise NotFoundError("Rapport d'équivalence introuvable.")
        if not actor.can_manage_institution(current["institution_id"]):
            raise ForbiddenError("Vous ne pouvez décider que pour les formations de votre école.")
        if current["status"] != "to_review":
            raise ConflictError("Ce rapport a déjà reçu une décision finale.")

        updated = conn.execute(
            """
            UPDATE equivalence_report
               SET status = %s, decision_comment = %s, decided_by_id = %s, decided_at = now()
             WHERE id = %s
            RETURNING id
            """,
            (
                decision.status,
                decision.decision_comment.strip() if decision.decision_comment else None,
                actor.user_id,
                report_id,
            ),
        ).fetchone()
        audit(
            conn, actor, "equivalence_report.decision", "equivalence_report", updated["id"],
            {"from_status": current["status"], "status": decision.status,
             "decision_comment": decision.decision_comment},
        )
        row = conn.execute(
            _REPORT_SELECT + " WHERE r.id = %s",
            (report_id,),
        ).fetchone()
    return _report_out(row)


def reopen_report(conn: psycopg.Connection, actor: Actor, report_id: UUID) -> EquivalenceReportOut:
    """Put a decided report back in the review queue (a decision taken by mistake can be corrected)."""
    if actor.role not in (Role.IIT_MANAGER, Role.ISB_MANAGER, Role.ADMIN) or actor.user_id is None:
        raise ForbiddenError("Un responsable académique ou un administrateur doit rouvrir le rapport.")
    with conn.transaction():
        current = conn.execute(
            """
            SELECT r.status, r.decision_comment, p.institution_id
              FROM equivalence_report r JOIN program p ON p.id = r.program_id
             WHERE r.id = %s
             FOR UPDATE OF r
            """,
            (report_id,),
        ).fetchone()
        if not current:
            raise NotFoundError("Rapport d'équivalence introuvable.")
        if not actor.can_manage_institution(current["institution_id"]):
            raise ForbiddenError("Vous ne pouvez rouvrir que les rapports de votre école.")
        if current["status"] == "to_review":
            raise ConflictError("Ce rapport est déjà en attente de décision.")
        conn.execute(
            """
            UPDATE equivalence_report
               SET status = 'to_review', decision_comment = NULL, decided_by_id = NULL, decided_at = NULL
             WHERE id = %s
            """,
            (report_id,),
        )
        audit(
            conn, actor, "equivalence_report.reopen", "equivalence_report", report_id,
            {"previous_status": current["status"], "previous_comment": current["decision_comment"]},
        )
        row = conn.execute(_REPORT_SELECT + " WHERE r.id = %s", (report_id,)).fetchone()
    return _report_out(row)
