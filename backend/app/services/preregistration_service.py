"""Candidate preregistration draft and submission workflow."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

import psycopg

from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.security import Actor, Role
from app.schemas.common import Page
from app.schemas.preregistration import (
    PreregistrationDraftInput,
    PreregistrationDecision,
    PreregistrationDraftOut,
    PreregistrationHistoryEntry,
    PreregistrationOut,
    PreregistrationReviewItem,
    PreregistrationReviewOut,
    ReviewDocument,
    ReviewInterview,
    PreregistrationSubmitRequest,
)
from app.services.db_utils import audit, translate_db_errors
from app.services.equivalence_report_service import _REPORT_SELECT, _report_out

_DATA_PROCESSING_POLICY_VERSION = "v1"
_DRAFT_SELECT = """
SELECT d.id, d.candidate_id, u.first_name || ' ' || u.last_name AS candidate_name,
       u.email AS candidate_email, d.program_id, p.code AS program_code, p.name AS program_name,
       d.specialty_id, s.name AS specialty_name, d.academic_year, d.phone, d.school_level,
       d.declared_average, d.status, d.preregistration_id, d.created_at, d.updated_at, d.submitted_at
  FROM preregistration_draft d
  JOIN app_user u ON u.id = d.candidate_id
  LEFT JOIN program p ON p.id = d.program_id
  LEFT JOIN specialty s ON s.id = d.specialty_id
"""
_PREREGISTRATION_SELECT = """
SELECT r.id, r.candidate_id, u.first_name || ' ' || u.last_name AS candidate_name,
       u.email AS candidate_email, r.program_id, p.code AS program_code, p.name AS program_name,
       r.specialty_id, s.name AS specialty_name, r.academic_year, r.phone, r.school_level,
       r.declared_average, r.status, r.consent_id, r.decision_comment, r.decided_at,
       r.created_at, r.updated_at
  FROM preregistration r
  JOIN app_user u ON u.id = r.candidate_id
  JOIN program p ON p.id = r.program_id
  LEFT JOIN specialty s ON s.id = r.specialty_id
"""


def _candidate_id(actor: Actor) -> UUID:
    if actor.role != Role.CANDIDATE or actor.user_id is None:
        raise ForbiddenError("Un compte candidat authentifié est requis.")
    return actor.user_id


def _validate_program_selection(
    conn: psycopg.Connection, program_id: UUID | None, specialty_id: UUID | None
) -> None:
    if program_id is not None:
        program = conn.execute(
            "SELECT id FROM program WHERE id = %s AND is_active FOR SHARE",
            (program_id,),
        ).fetchone()
        if not program:
            raise NotFoundError("Formation active introuvable.")
    if specialty_id is not None:
        if program_id is None:
            raise UnprocessableError("Choisissez une formation avant sa spécialité.")
        specialty = conn.execute(
            "SELECT id FROM specialty WHERE id = %s AND program_id = %s AND is_active FOR SHARE",
            (specialty_id, program_id),
        ).fetchone()
        if not specialty:
            raise UnprocessableError("La spécialité choisie n'appartient pas à cette formation active.")


def _fetch_draft(
    conn: psycopg.Connection, candidate_id: UUID, draft_id: UUID, *, lock: bool = False
) -> dict:
    suffix = " FOR UPDATE OF d" if lock else ""
    row = conn.execute(
        """
        SELECT id, candidate_id, program_id, specialty_id, academic_year, phone, school_level,
               declared_average, status
          FROM preregistration_draft d
         WHERE d.id = %s AND d.candidate_id = %s
        """ + suffix,
        (draft_id, candidate_id),
    ).fetchone()
    if not row:
        raise NotFoundError("Brouillon de préinscription introuvable.")
    return row


def _draft_out(conn: psycopg.Connection, draft_id: UUID) -> PreregistrationDraftOut:
    row = conn.execute(_DRAFT_SELECT + " WHERE d.id = %s", (draft_id,)).fetchone()
    if not row:
        raise NotFoundError("Brouillon de préinscription introuvable.")
    return PreregistrationDraftOut(**row)


def _preregistration_out(conn: psycopg.Connection, preregistration_id: UUID) -> PreregistrationOut:
    row = conn.execute(_PREREGISTRATION_SELECT + " WHERE r.id = %s", (preregistration_id,)).fetchone()
    if not row:
        raise NotFoundError("Préinscription introuvable.")
    return PreregistrationOut(**row)


def create_draft(
    conn: psycopg.Connection, actor: Actor, data: PreregistrationDraftInput
) -> PreregistrationDraftOut:
    candidate_id = _candidate_id(actor)
    values = data.model_dump()

    with translate_db_errors(), conn.transaction():
        _validate_program_selection(conn, values["program_id"], values["specialty_id"])
        draft_id = conn.execute(
            """
            INSERT INTO preregistration_draft
                (candidate_id, program_id, specialty_id, academic_year, phone, school_level, declared_average)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                candidate_id, values["program_id"], values["specialty_id"], values["academic_year"],
                values["phone"], values["school_level"], values["declared_average"],
            ),
        ).fetchone()["id"]
        audit(conn, actor, "preregistration_draft.create", "preregistration_draft", draft_id)
        result = _draft_out(conn, draft_id)
    return result


def update_draft(
    conn: psycopg.Connection,
    actor: Actor,
    draft_id: UUID,
    data: PreregistrationDraftInput,
) -> PreregistrationDraftOut:
    candidate_id = _candidate_id(actor)
    changes = data.model_dump(exclude_unset=True)

    with translate_db_errors(), conn.transaction():
        current = _fetch_draft(conn, candidate_id, draft_id, lock=True)
        if current["status"] != "draft":
            raise ConflictError("Une préinscription déjà soumise ne peut plus être modifiée.")
        merged = {**current, **changes}
        _validate_program_selection(conn, merged["program_id"], merged["specialty_id"])
        conn.execute(
            """
            UPDATE preregistration_draft
               SET program_id = %s, specialty_id = %s, academic_year = %s, phone = %s,
                   school_level = %s, declared_average = %s
             WHERE id = %s
            """,
            (
                merged["program_id"], merged["specialty_id"], merged["academic_year"], merged["phone"],
                merged["school_level"], merged["declared_average"], draft_id,
            ),
        )
        audit(
            conn, actor, "preregistration_draft.update", "preregistration_draft", draft_id,
            {"fields": sorted(changes)},
        )
        result = _draft_out(conn, draft_id)
    return result


def get_draft(conn: psycopg.Connection, actor: Actor, draft_id: UUID) -> PreregistrationDraftOut:
    candidate_id = _candidate_id(actor)
    _fetch_draft(conn, candidate_id, draft_id)
    return _draft_out(conn, draft_id)


def list_drafts(
    conn: psycopg.Connection, actor: Actor, *, page: int = 1, size: int = 20
) -> Page[PreregistrationDraftOut]:
    candidate_id = _candidate_id(actor)
    total = conn.execute(
        "SELECT count(*) AS n FROM preregistration_draft WHERE candidate_id = %s AND status = 'draft'",
        (candidate_id,),
    ).fetchone()["n"]
    rows = conn.execute(
        _DRAFT_SELECT + """
         WHERE d.candidate_id = %s AND d.status = 'draft'
         ORDER BY d.updated_at DESC, d.id
         LIMIT %s OFFSET %s
        """,
        (candidate_id, size, (page - 1) * size),
    ).fetchall()
    return Page[PreregistrationDraftOut](
        items=[PreregistrationDraftOut(**row) for row in rows],
        total=total,
        page=page,
        size=size,
    )


def submit_draft(
    conn: psycopg.Connection,
    actor: Actor,
    draft_id: UUID,
    request: PreregistrationSubmitRequest,
) -> PreregistrationOut:
    candidate_id = _candidate_id(actor)
    with translate_db_errors(), conn.transaction():
        draft = _fetch_draft(conn, candidate_id, draft_id, lock=True)
        if draft["status"] != "draft":
            raise ConflictError("Ce brouillon a déjà été soumis.")

        missing_fields = [
            field for field in ("program_id", "academic_year", "phone", "school_level")
            if draft[field] is None
        ]
        if missing_fields:
            raise UnprocessableError(
                "Complétez les champs obligatoires avant de soumettre la préinscription.",
                [{"field": field, "issue": "Champ obligatoire."} for field in missing_fields],
            )
        _validate_program_selection(conn, draft["program_id"], draft["specialty_id"])

        consent_id = conn.execute(
            """
            INSERT INTO consent (candidate_id, purpose, policy_version)
            VALUES (%s, 'data_processing', %s)
            RETURNING id
            """,
            (candidate_id, _DATA_PROCESSING_POLICY_VERSION),
        ).fetchone()["id"]
        conn.execute("SELECT set_config('app.user_id', %s, true)", (str(candidate_id),))
        preregistration_id = conn.execute(
            """
            INSERT INTO preregistration
                (candidate_id, program_id, specialty_id, academic_year, phone, school_level,
                 declared_average, consent_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                candidate_id, draft["program_id"], draft["specialty_id"], draft["academic_year"],
                draft["phone"], draft["school_level"], draft["declared_average"], consent_id,
            ),
        ).fetchone()["id"]
        conn.execute(
            """
            UPDATE preregistration_draft
               SET status = 'submitted', preregistration_id = %s, submitted_at = now()
             WHERE id = %s
            """,
            (preregistration_id, draft_id),
        )
        audit(
            conn, actor, "preregistration.submit", "preregistration", preregistration_id,
            {"program_id": draft["program_id"], "draft_id": draft_id},
        )
        result = _preregistration_out(conn, preregistration_id)
    return result


def list_mine(
    conn: psycopg.Connection, actor: Actor, *, page: int = 1, size: int = 20
) -> Page[PreregistrationOut]:
    candidate_id = _candidate_id(actor)
    total = conn.execute(
        "SELECT count(*) AS n FROM preregistration WHERE candidate_id = %s",
        (candidate_id,),
    ).fetchone()["n"]
    rows = conn.execute(
        _PREREGISTRATION_SELECT + """
         WHERE r.candidate_id = %s
         ORDER BY r.created_at DESC, r.id
         LIMIT %s OFFSET %s
        """,
        (candidate_id, size, (page - 1) * size),
    ).fetchall()
    return Page[PreregistrationOut](
        items=[PreregistrationOut(**row) for row in rows],
        total=total,
        page=page,
        size=size,
    )


# --- Candidate withdrawal -------------------------------------------------------------------

# A candidate may withdraw while no final decision has been taken.
_WITHDRAWABLE = ("submitted", "qcm_completed", "validated", "interview_scheduled", "complement_required")


def withdraw(conn: psycopg.Connection, actor: Actor, preregistration_id: UUID) -> PreregistrationOut:
    candidate_id = _candidate_id(actor)
    with translate_db_errors(), conn.transaction():
        row = conn.execute(
            "SELECT status FROM preregistration WHERE id = %s AND candidate_id = %s FOR UPDATE",
            (preregistration_id, candidate_id),
        ).fetchone()
        if not row:
            raise NotFoundError("Préinscription introuvable.")
        if row["status"] not in _WITHDRAWABLE:
            raise ConflictError("Cette demande a déjà reçu une décision : elle ne peut plus être retirée.")
        conn.execute("SELECT set_config('app.user_id', %s, true)", (str(candidate_id),))
        conn.execute(
            """
            UPDATE interview
               SET status = 'cancelled',
                   cancellation_reason = COALESCE(cancellation_reason, 'Demande retirée par le candidat.')
             WHERE preregistration_id = %s AND status IN ('proposed', 'confirmed')
            """,
            (preregistration_id,),
        )
        conn.execute(
            "UPDATE preregistration SET status = 'withdrawn' WHERE id = %s",
            (preregistration_id,),
        )
        audit(conn, actor, "preregistration.withdraw", "preregistration", preregistration_id,
              {"from_status": row["status"]})
        result = _preregistration_out(conn, preregistration_id)
    return result


# --- Staff review queue ---------------------------------------------------------------------

_REVIEW_READ_ROLES = (Role.IIT_MANAGER, Role.ISB_MANAGER, Role.ADMIN, Role.DIRECTION, Role.ADVISOR)
_REVIEW_WRITE_ROLES = (Role.IIT_MANAGER, Role.ISB_MANAGER, Role.ADMIN)
DECISION_UNDO_WINDOW = timedelta(minutes=10)
DECISION_UNDO_STATUSES = ("validated", "complement_required", "accepted", "rejected")
_OPEN_STATUSES = ("submitted", "qcm_completed", "validated", "interview_scheduled", "interviewed",
                  "complement_required")
# Allowed decisions from each status. Final decisions close the file.
_TRANSITIONS = {
    "validated": {"submitted", "qcm_completed", "complement_required"},
    "complement_required": {"submitted", "qcm_completed", "validated", "interview_scheduled", "interviewed"},
    "accepted": set(_OPEN_STATUSES),
    "rejected": set(_OPEN_STATUSES),
}
_REVIEW_SELECT = _PREREGISTRATION_SELECT.replace(
    "  FROM preregistration r",
    """     , i.code AS institution_code, r.decided_by_id,
       decider.first_name || ' ' || decider.last_name AS decided_by_name
  FROM preregistration r""",
).replace(
    "  JOIN program p ON p.id = r.program_id",
    """  JOIN program p ON p.id = r.program_id
  JOIN institution i ON i.id = p.institution_id
  LEFT JOIN app_user decider ON decider.id = r.decided_by_id""",
)


def _require_reviewer(actor: Actor, *, write: bool = False) -> None:
    allowed = _REVIEW_WRITE_ROLES if write else _REVIEW_READ_ROLES
    if actor.role not in allowed:
        raise ForbiddenError("Votre rôle ne permet pas de traiter les préinscriptions.")


def list_for_review(
    conn: psycopg.Connection,
    actor: Actor,
    *,
    status: str | None = None,
    query: str | None = None,
    page: int = 1,
    size: int = 20,
    sort: str = "oldest",
) -> Page[PreregistrationReviewItem]:
    _require_reviewer(actor)
    institution_id = actor.scoped_institution_id()
    conditions = ["(%s::uuid IS NULL OR p.institution_id = %s)"]
    params: list[object] = [institution_id, institution_id]
    if status == "open":
        conditions.append("r.status = ANY(%s)")
        params.append(list(_OPEN_STATUSES))
    elif status == "closed":
        conditions.append("NOT (r.status = ANY(%s))")
        params.append(list(_OPEN_STATUSES))
    elif status:
        conditions.append("r.status = %s")
        params.append(status)
    if query:
        conditions.append(
            "(u.first_name || ' ' || u.last_name ILIKE %s OR u.email ILIKE %s OR p.name ILIKE %s)"
        )
        like = f"%{query.strip()}%"
        params.extend([like, like, like])
    where = " WHERE " + " AND ".join(conditions)
    total = conn.execute(
        "SELECT count(*) AS n FROM preregistration r JOIN app_user u ON u.id = r.candidate_id "
        "JOIN program p ON p.id = r.program_id" + where,
        params,
    ).fetchone()["n"]
    rows = conn.execute(
        _REVIEW_SELECT + where
        + " ORDER BY CASE WHEN r.status = ANY(%s) THEN 0 ELSE 1 END, "
        + {"newest": "r.created_at DESC", "program": "p.name, r.created_at"}.get(sort, "r.created_at")
        + ", r.id LIMIT %s OFFSET %s",
        [*params, list(_OPEN_STATUSES), size, (page - 1) * size],
    ).fetchall()
    return Page[PreregistrationReviewItem](
        items=[PreregistrationReviewItem(**{k: v for k, v in row.items() if k != "decided_by_name"})
               for row in rows],
        total=total, page=page, size=size,
    )


def _review_row(conn: psycopg.Connection, actor: Actor, preregistration_id: UUID) -> dict:
    row = conn.execute(
        _REVIEW_SELECT + " WHERE r.id = %s", (preregistration_id,)
    ).fetchone()
    if not row:
        raise NotFoundError("Préinscription introuvable.")
    scoped = actor.scoped_institution_id()
    if scoped is not None:
        institution = conn.execute(
            "SELECT institution_id FROM program WHERE id = %s", (row["program_id"],)
        ).fetchone()
        if institution["institution_id"] != scoped:
            raise ForbiddenError("Cette préinscription relève d'une autre école.")
    return row


def get_for_review(conn: psycopg.Connection, actor: Actor, preregistration_id: UUID) -> PreregistrationReviewOut:
    _require_reviewer(actor)
    row = _review_row(conn, actor, preregistration_id)
    history = conn.execute(
        """
        SELECT h.from_status, h.to_status, h.changed_at,
               u.first_name || ' ' || u.last_name AS changed_by_name
          FROM preregistration_status_history h
          LEFT JOIN app_user u ON u.id = h.changed_by_id
         WHERE h.preregistration_id = %s
         ORDER BY h.changed_at, h.id
        """,
        (preregistration_id,),
    ).fetchall()
    documents = conn.execute(
        """
        SELECT id, doc_type, original_filename, extraction_status, created_at
          FROM candidate_document WHERE candidate_id = %s ORDER BY created_at DESC
        """,
        (row["candidate_id"],),
    ).fetchall()
    reports = conn.execute(
        _REPORT_SELECT + " WHERE r.candidate_id = %s ORDER BY r.created_at DESC",
        (row["candidate_id"],),
    ).fetchall()
    interviews = conn.execute(
        """
        SELECT iv.id, iv.status, s.starts_at, iv.cancellation_reason, iv.assessment,
               iv.assessment_comment, u.first_name || ' ' || u.last_name AS interviewer_name
          FROM interview iv
          JOIN interview_slot s ON s.id = iv.slot_id
          LEFT JOIN app_user u ON u.id = s.interviewer_id
         WHERE iv.preregistration_id = %s
         ORDER BY s.starts_at DESC
        """,
        (preregistration_id,),
    ).fetchall()
    audit(conn, actor, "preregistration.review_view", "preregistration", preregistration_id, {})
    return PreregistrationReviewOut(
        **row,
        history=[PreregistrationHistoryEntry(**entry) for entry in history],
        documents=[ReviewDocument(**document) for document in documents],
        equivalence_reports=[_report_out(report) for report in reports],
        interviews=[ReviewInterview(**interview) for interview in interviews],
        undo_until=_undo_until(row, actor),
    )


def decide(
    conn: psycopg.Connection,
    actor: Actor,
    preregistration_id: UUID,
    decision: PreregistrationDecision,
) -> PreregistrationReviewOut:
    _require_reviewer(actor, write=True)
    if actor.user_id is None:
        raise ForbiddenError("Un compte du personnel authentifié est requis.")
    if decision.status in {"complement_required", "rejected"} and not decision.comment:
        raise UnprocessableError(
            "Expliquez votre décision au candidat.",
            [{"field": "comment", "issue": "Champ obligatoire pour cette décision."}],
        )
    with translate_db_errors(), conn.transaction():
        current = _review_row(conn, actor, preregistration_id)
        conn.execute("SELECT 1 FROM preregistration WHERE id = %s FOR UPDATE", (preregistration_id,))
        if not actor.can_manage_institution(
            conn.execute("SELECT institution_id FROM program WHERE id = %s",
                         (current["program_id"],)).fetchone()["institution_id"]
        ):
            raise ForbiddenError("Vous ne pouvez décider que pour les formations de votre école.")
        if current["status"] not in _TRANSITIONS[decision.status]:
            raise ConflictError("Cette décision n'est pas possible à l'étape actuelle du dossier.")
        missing = _missing_evidence(conn, current) if decision.status == "accepted" else []
        if missing and not decision.acknowledge_missing:
            raise ConflictError(
                "Le dossier est incomplet : confirmez que vous acceptez malgré tout.",
                [{"field": "acknowledge_missing", "issue": item} for item in missing],
                code="EVIDENCE_MISSING",
            )
        conn.execute("SELECT set_config('app.user_id', %s, true)", (str(actor.user_id),))
        if decision.status in {"accepted", "rejected"}:
            conn.execute(
                """
                UPDATE interview
                   SET status = 'cancelled',
                       cancellation_reason = COALESCE(cancellation_reason, 'Décision prise sur le dossier.')
                 WHERE preregistration_id = %s AND status IN ('proposed', 'confirmed')
                """,
                (preregistration_id,),
            )
        conn.execute(
            """
            UPDATE preregistration
               SET status = %s, decision_comment = %s, decided_by_id = %s, decided_at = now()
             WHERE id = %s
            """,
            (decision.status, decision.comment, actor.user_id, preregistration_id),
        )
        audit(
            conn, actor, f"preregistration.{decision.status}", "preregistration", preregistration_id,
            {"from_status": current["status"], "comment": decision.comment,
             "accepted_without": missing or None},
        )
    return get_for_review(conn, actor, preregistration_id)


def _missing_evidence(conn: psycopg.Connection, current: dict) -> list[str]:
    """Ce qui manque au dossier pour une admission éclairée."""
    missing = []
    has_transcript = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM candidate_document WHERE candidate_id = %s AND doc_type = 'transcript') AS ok",
        (current["candidate_id"],),
    ).fetchone()["ok"]
    if not has_transcript:
        missing.append("no_transcript")
    interviewed = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM interview WHERE preregistration_id = %s AND status = 'completed') AS ok",
        (current["id"],),
    ).fetchone()["ok"]
    if not interviewed:
        missing.append("no_interview")
    return missing


def _undo_until(row: dict, actor: Actor):
    if (row["status"] in DECISION_UNDO_STATUSES and row["decided_at"] is not None
            and row.get("decided_by_id") == actor.user_id):
        until = row["decided_at"] + DECISION_UNDO_WINDOW
        return until if until > datetime.now(timezone.utc) else None
    return None


def undo_decision(conn: psycopg.Connection, actor: Actor, preregistration_id: UUID) -> PreregistrationReviewOut:
    """Annuler sa propre décision dans les minutes qui suivent (erreur de clic ou de dossier)."""
    _require_reviewer(actor, write=True)
    with translate_db_errors(), conn.transaction():
        conn.execute("SELECT 1 FROM preregistration WHERE id = %s FOR UPDATE", (preregistration_id,))
        current = _review_row(conn, actor, preregistration_id)
        if _undo_until(current, actor) is None:
            raise ConflictError("Cette décision ne peut plus être annulée ici.")
        previous = conn.execute(
            """
            SELECT from_status FROM preregistration_status_history
             WHERE preregistration_id = %s AND to_status = %s AND from_status IS NOT NULL
             ORDER BY changed_at DESC, id DESC LIMIT 1
            """,
            (preregistration_id, current["status"]),
        ).fetchone()
        if not previous:
            raise ConflictError("L'étape précédente du dossier est introuvable.")
        conn.execute("SELECT set_config('app.user_id', %s, true)", (str(actor.user_id),))
        if current["status"] in {"accepted", "rejected"}:
            # Rétablit les entretiens annulés par cette décision.
            conn.execute(
                """
                UPDATE interview
                   SET status = CASE WHEN confirmed_at IS NULL THEN 'proposed' ELSE 'confirmed' END,
                       cancellation_reason = NULL
                 WHERE preregistration_id = %s AND status = 'cancelled'
                   AND cancellation_reason = 'Décision prise sur le dossier.'
                   AND updated_at >= %s - interval '5 seconds'
                """,
                (preregistration_id, current["decided_at"]),
            )
        conn.execute(
            """
            UPDATE preregistration
               SET status = %s, decision_comment = NULL, decided_by_id = NULL, decided_at = NULL
             WHERE id = %s
            """,
            (previous["from_status"], preregistration_id),
        )
        audit(conn, actor, "preregistration.decision_undo", "preregistration", preregistration_id,
              {"from_status": current["status"], "to_status": previous["from_status"]})
    return get_for_review(conn, actor, preregistration_id)


def review_document_file(
    conn: psycopg.Connection, actor: Actor, preregistration_id: UUID, document_id: UUID
) -> dict:
    """Storage row of a candidate document, for the staff member reviewing the file."""
    _require_reviewer(actor)
    row = _review_row(conn, actor, preregistration_id)
    document = conn.execute(
        """
        SELECT storage_path, mime_type, original_filename
          FROM candidate_document WHERE id = %s AND candidate_id = %s
        """,
        (document_id, row["candidate_id"]),
    ).fetchone()
    if not document:
        raise NotFoundError("Document introuvable dans ce dossier.")
    audit(conn, actor, "candidate_document.staff_download", "candidate_document", document_id,
          {"preregistration_id": preregistration_id})
    return document
