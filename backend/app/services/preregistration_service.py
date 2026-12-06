"""Candidate preregistration draft and submission workflow."""

from uuid import UUID

import psycopg

from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.security import Actor, Role
from app.schemas.common import Page
from app.schemas.preregistration import (
    PreregistrationDraftInput,
    PreregistrationDraftOut,
    PreregistrationOut,
    PreregistrationSubmitRequest,
)
from app.services.db_utils import audit, translate_db_errors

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
       r.declared_average, r.status, r.consent_id, r.created_at, r.updated_at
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
