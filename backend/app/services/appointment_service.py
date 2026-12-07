"""Interview availability, reservation, and confirmation workflow."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

import psycopg

from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.security import Actor, Role
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentDossier,
    AppointmentOut,
    AppointmentUpdate,
    DossierDocument,
    DossierReport,
    InterviewSlotCreate,
    InterviewSlotOut,
    InterviewSlotUpdate,
)
from app.schemas.common import Page
from app.services.db_utils import audit, translate_db_errors

_BLOCKING_STATUSES = ("proposed", "confirmed", "completed", "no_show")
# Délai pendant lequel l'intervieweur peut revenir sur l'issue d'un entretien (erreur de clic).
OUTCOME_UNDO_WINDOW = timedelta(minutes=10)
_SLOT_FROM = """
  FROM interview_slot s
  JOIN app_user interviewer ON interviewer.id = s.interviewer_id
"""
_SLOT_AVAILABLE = """
  NOT EXISTS (
    SELECT 1 FROM interview i
     WHERE i.slot_id = s.id AND i.status IN ('proposed', 'confirmed', 'completed', 'no_show')
  )
"""
_SLOT_SELECT = f"""
SELECT s.id, s.interviewer_id,
       interviewer.first_name || ' ' || interviewer.last_name AS interviewer_name,
       s.starts_at, s.ends_at, s.location_or_link, {_SLOT_AVAILABLE} AS is_available,
       s.created_at
{_SLOT_FROM}
"""
_APPOINTMENT_SELECT = """
SELECT i.id, i.preregistration_id, r.candidate_id,
       candidate.first_name || ' ' || candidate.last_name AS candidate_name,
       candidate.email AS candidate_email, r.program_id, p.name AS program_name, i.slot_id,
       s.interviewer_id,
       interviewer.first_name || ' ' || interviewer.last_name AS interviewer_name,
       s.starts_at, s.ends_at, s.location_or_link, i.status, i.confirmed_at,
       i.cancellation_reason, i.assessment, i.assessment_comment, i.outcome_at,
       i.created_at, i.updated_at
  FROM interview i
  JOIN preregistration r ON r.id = i.preregistration_id
  JOIN app_user candidate ON candidate.id = r.candidate_id
  JOIN program p ON p.id = r.program_id
  JOIN interview_slot s ON s.id = i.slot_id
  JOIN app_user interviewer ON interviewer.id = s.interviewer_id
"""


def _require_candidate(actor: Actor) -> UUID:
    if actor.role != Role.CANDIDATE or actor.user_id is None:
        raise ForbiddenError("Un compte candidat authentifié est requis.")
    return actor.user_id


def _require_interviewer(actor: Actor) -> UUID:
    if actor.role != Role.INTERVIEWER or actor.user_id is None:
        raise ForbiddenError("Un compte intervieweur authentifié est requis.")
    return actor.user_id


def _require_aware(value: datetime | None, field: str) -> None:
    if value is not None and (value.tzinfo is None or value.utcoffset() is None):
        raise UnprocessableError(f"Le filtre {field} doit inclure un fuseau horaire.")


def _slot_out(conn: psycopg.Connection, slot_id: UUID) -> InterviewSlotOut:
    row = conn.execute(_SLOT_SELECT + " WHERE s.id = %s", (slot_id,)).fetchone()
    if not row:
        raise NotFoundError("Créneau introuvable.")
    return InterviewSlotOut(**row)


def _for_actor(row: dict, actor: Actor) -> AppointmentOut:
    """L'avis de l'intervieweur reste interne : le candidat ne le voit jamais."""
    if actor.role == Role.CANDIDATE:
        row = {**row, "assessment": None, "assessment_comment": None}
    return AppointmentOut(**row)


def _appointment_out(conn: psycopg.Connection, appointment_id: UUID, actor: Actor) -> AppointmentOut:
    row = conn.execute(_APPOINTMENT_SELECT + " WHERE i.id = %s", (appointment_id,)).fetchone()
    if not row:
        raise NotFoundError("Rendez-vous introuvable.")
    return _for_actor(row, actor)


def create_slot(
    conn: psycopg.Connection, actor: Actor, data: InterviewSlotCreate
) -> InterviewSlotOut:
    interviewer_id = _require_interviewer(actor)
    if data.starts_at <= datetime.now(timezone.utc):
        raise UnprocessableError("Le début du créneau doit être dans le futur.")

    with translate_db_errors(), conn.transaction():
        slot_id = conn.execute(
            """
            INSERT INTO interview_slot (interviewer_id, starts_at, ends_at, location_or_link)
            VALUES (%s, %s, %s, %s)
            RETURNING id
            """,
            (interviewer_id, data.starts_at, data.ends_at, data.location_or_link),
        ).fetchone()["id"]
        audit(
            conn, actor, "interview_slot.create", "interview_slot", slot_id,
            {"starts_at": data.starts_at, "ends_at": data.ends_at},
        )
        result = _slot_out(conn, slot_id)
    return result


def _own_free_slot(conn: psycopg.Connection, actor: Actor, slot_id: UUID) -> dict:
    """Le créneau de l'intervieweur, verrouillé, s'il n'est pas déjà réservé."""
    interviewer_id = _require_interviewer(actor)
    slot = conn.execute(
        "SELECT id, interviewer_id, starts_at FROM interview_slot WHERE id = %s FOR UPDATE",
        (slot_id,),
    ).fetchone()
    if not slot:
        raise NotFoundError("Créneau introuvable.")
    if slot["interviewer_id"] != interviewer_id:
        raise ForbiddenError("Ce créneau ne vous appartient pas.")
    taken = conn.execute(
        f"SELECT NOT {_SLOT_AVAILABLE} AS taken FROM interview_slot s WHERE s.id = %s",
        (slot_id,),
    ).fetchone()["taken"]
    if taken:
        raise ConflictError("Ce créneau est réservé : annulez d'abord le rendez-vous.")
    return slot


def update_slot(
    conn: psycopg.Connection, actor: Actor, slot_id: UUID, data: InterviewSlotUpdate
) -> InterviewSlotOut:
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise UnprocessableError("Indiquez au moins une modification.")
    if data.starts_at is not None and data.starts_at <= datetime.now(timezone.utc):
        raise UnprocessableError("Le début du créneau doit être dans le futur.")
    with translate_db_errors(), conn.transaction():
        _own_free_slot(conn, actor, slot_id)
        columns = [column for column in ("starts_at", "ends_at", "location_or_link") if column in changes]
        conn.execute(
            f"UPDATE interview_slot SET {', '.join(f'{c} = %s' for c in columns)} WHERE id = %s",
            [*(changes[c] for c in columns), slot_id],
        )
        audit(conn, actor, "interview_slot.update", "interview_slot", slot_id, changes)
        result = _slot_out(conn, slot_id)
    return result


def delete_slot(conn: psycopg.Connection, actor: Actor, slot_id: UUID) -> None:
    with translate_db_errors(), conn.transaction():
        _own_free_slot(conn, actor, slot_id)
        used = conn.execute(
            "SELECT EXISTS (SELECT 1 FROM interview WHERE slot_id = %s) AS used", (slot_id,),
        ).fetchone()["used"]
        if used:
            # Un ancien rendez-vous annulé y reste rattaché (historique) : on garde le créneau.
            raise ConflictError("Ce créneau garde l'historique d'un rendez-vous annulé ; modifiez-le plutôt.")
        conn.execute("DELETE FROM interview_slot WHERE id = %s", (slot_id,))
        audit(conn, actor, "interview_slot.delete", "interview_slot", slot_id, {})


def get_dossier(conn: psycopg.Connection, actor: Actor, appointment_id: UUID) -> AppointmentDossier:
    """Dossier du candidat pour l'intervieweur du rendez-vous (ou l'administrateur)."""
    row = conn.execute(
        """
        SELECT i.id AS appointment_id, s.interviewer_id, r.candidate_id,
               candidate.first_name || ' ' || candidate.last_name AS candidate_name,
               candidate.email AS candidate_email, p.name AS program_name,
               sp.name AS specialty_name, r.academic_year::text AS academic_year, r.phone,
               r.school_level, r.declared_average, r.status AS preregistration_status,
               r.created_at AS submitted_at
          FROM interview i
          JOIN preregistration r ON r.id = i.preregistration_id
          JOIN app_user candidate ON candidate.id = r.candidate_id
          JOIN program p ON p.id = r.program_id
          LEFT JOIN specialty sp ON sp.id = r.specialty_id
          JOIN interview_slot s ON s.id = i.slot_id
         WHERE i.id = %s
        """,
        (appointment_id,),
    ).fetchone()
    if not row:
        raise NotFoundError("Rendez-vous introuvable.")
    if actor.role == Role.INTERVIEWER:
        if _require_interviewer(actor) != row["interviewer_id"]:
            raise ForbiddenError("Ce rendez-vous ne relève pas de vos créneaux.")
    elif actor.role != Role.ADMIN:
        raise ForbiddenError("Votre rôle ne permet pas de consulter ce dossier.")
    documents = conn.execute(
        """
        SELECT id, doc_type, original_filename, extraction_status, created_at
          FROM candidate_document WHERE candidate_id = %s ORDER BY created_at DESC
        """,
        (row["candidate_id"],),
    ).fetchall()
    reports = conn.execute(
        """
        SELECT e.id, p.name AS program_name,
               (e.comparison->>'indicator_percent')::float AS indicator_percent,
               e.status, e.created_at
          FROM equivalence_report e JOIN program p ON p.id = e.program_id
         WHERE e.candidate_id = %s ORDER BY e.created_at DESC
        """,
        (row["candidate_id"],),
    ).fetchall()
    audit(conn, actor, "interview.dossier_view", "interview", appointment_id, {})
    return AppointmentDossier(
        **{k: v for k, v in row.items() if k not in {"interviewer_id", "candidate_id"}},
        documents=[DossierDocument(**document) for document in documents],
        equivalence_reports=[DossierReport(**report) for report in reports],
    )


def list_slots(
    conn: psycopg.Connection,
    actor: Actor,
    *,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    page: int = 1,
    size: int = 50,
) -> Page[InterviewSlotOut]:
    _require_aware(start_at, "start_at")
    _require_aware(end_at, "end_at")
    if start_at and end_at and end_at <= start_at:
        raise UnprocessableError("Le filtre end_at doit être postérieur à start_at.")

    conditions = ["s.starts_at > now()"]
    params: list[object] = []
    if actor.role == Role.CANDIDATE:
        _require_candidate(actor)
        conditions.append(_SLOT_AVAILABLE)
    elif actor.role == Role.INTERVIEWER:
        interviewer_id = _require_interviewer(actor)
        conditions.append("s.interviewer_id = %s")
        params.append(interviewer_id)
    elif actor.role != Role.ADMIN:
        raise ForbiddenError("Votre rôle ne permet pas de consulter les créneaux.")
    if start_at is not None:
        conditions.append("s.starts_at >= %s")
        params.append(start_at)
    if end_at is not None:
        conditions.append("s.starts_at < %s")
        params.append(end_at)
    where = " WHERE " + " AND ".join(conditions)

    total = conn.execute(
        f"SELECT count(*) AS n {_SLOT_FROM}{where}",
        params,
    ).fetchone()["n"]
    rows = conn.execute(
        _SLOT_SELECT + where + " ORDER BY s.starts_at, s.id LIMIT %s OFFSET %s",
        [*params, size, (page - 1) * size],
    ).fetchall()
    return Page[InterviewSlotOut](
        items=[InterviewSlotOut(**row) for row in rows],
        total=total,
        page=page,
        size=size,
    )


def create_appointment(
    conn: psycopg.Connection, actor: Actor, data: AppointmentCreate
) -> AppointmentOut:
    candidate_id = _require_candidate(actor)
    with translate_db_errors(), conn.transaction():
        preregistration = conn.execute(
            """
            SELECT id, status
              FROM preregistration
             WHERE id = %s AND candidate_id = %s
             FOR UPDATE
            """,
            (data.preregistration_id, candidate_id),
        ).fetchone()
        if not preregistration:
            raise NotFoundError("Préinscription introuvable.")
        if preregistration["status"] not in {
            "submitted", "qcm_completed", "validated", "interview_scheduled",
        }:
            raise ConflictError("Cette préinscription ne peut pas recevoir de rendez-vous.")

        slot = conn.execute(
            "SELECT id, starts_at FROM interview_slot WHERE id = %s FOR UPDATE",
            (data.slot_id,),
        ).fetchone()
        if not slot:
            raise NotFoundError("Créneau introuvable.")
        if slot["starts_at"] <= datetime.now(timezone.utc):
            raise ConflictError("Ce créneau est passé et ne peut plus être réservé.")
        is_taken = conn.execute(
            """
            SELECT EXISTS (
                SELECT 1 FROM interview
                 WHERE slot_id = %s AND status IN ('proposed', 'confirmed', 'completed', 'no_show')
            ) AS taken
            """,
            (data.slot_id,),
        ).fetchone()["taken"]
        if is_taken:
            raise ConflictError("Ce créneau est déjà réservé.")

        conn.execute("SELECT set_config('app.user_id', %s, true)", (str(candidate_id),))
        appointment_id = conn.execute(
            """
            INSERT INTO interview (preregistration_id, slot_id, status)
            VALUES (%s, %s, 'proposed')
            RETURNING id
            """,
            (data.preregistration_id, data.slot_id),
        ).fetchone()["id"]
        if preregistration["status"] != "interview_scheduled":
            conn.execute(
                "UPDATE preregistration SET status = 'interview_scheduled' WHERE id = %s",
                (data.preregistration_id,),
            )
        audit(
            conn, actor, "interview.propose", "interview", appointment_id,
            {"preregistration_id": data.preregistration_id, "slot_id": data.slot_id},
        )
        result = _appointment_out(conn, appointment_id, actor)
    return result


def list_appointments(
    conn: psycopg.Connection, actor: Actor, *, page: int = 1, size: int = 50
) -> Page[AppointmentOut]:
    conditions: list[str] = []
    params: list[object] = []
    if actor.role == Role.CANDIDATE:
        conditions.append("r.candidate_id = %s")
        params.append(_require_candidate(actor))
    elif actor.role == Role.INTERVIEWER:
        conditions.append("s.interviewer_id = %s")
        params.append(_require_interviewer(actor))
    elif actor.role != Role.ADMIN:
        raise ForbiddenError("Votre rôle ne permet pas de consulter les rendez-vous.")
    where = " WHERE " + " AND ".join(conditions) if conditions else ""

    total = conn.execute(
        f"SELECT count(*) FROM interview i JOIN preregistration r ON r.id = i.preregistration_id "
        f"JOIN interview_slot s ON s.id = i.slot_id{where}",
        params,
    ).fetchone()["count"]
    rows = conn.execute(
        _APPOINTMENT_SELECT + where + " ORDER BY s.starts_at DESC, i.id LIMIT %s OFFSET %s",
        [*params, size, (page - 1) * size],
    ).fetchall()
    return Page[AppointmentOut](
        items=[_for_actor(row, actor) for row in rows],
        total=total,
        page=page,
        size=size,
    )


def update_appointment(
    conn: psycopg.Connection,
    actor: Actor,
    appointment_id: UUID,
    data: AppointmentUpdate,
) -> AppointmentOut:
    changes = data.model_dump(exclude_unset=True)
    with translate_db_errors(), conn.transaction():
        current = conn.execute(
            """
            SELECT i.id, i.preregistration_id, i.slot_id, i.status, i.confirmed_at,
                   r.candidate_id, s.interviewer_id, s.starts_at
              FROM interview i
              JOIN preregistration r ON r.id = i.preregistration_id
              JOIN interview_slot s ON s.id = i.slot_id
             WHERE i.id = %s
             FOR UPDATE OF i
            """,
            (appointment_id,),
        ).fetchone()
        if not current:
            raise NotFoundError("Rendez-vous introuvable.")
        if actor.role == Role.CANDIDATE:
            if _require_candidate(actor) != current["candidate_id"]:
                raise ForbiddenError("Ce rendez-vous ne vous appartient pas.")
        elif actor.role == Role.INTERVIEWER:
            if _require_interviewer(actor) != current["interviewer_id"]:
                raise ForbiddenError("Ce rendez-vous ne relève pas de vos créneaux.")
        elif actor.role != Role.ADMIN:
            raise ForbiddenError("Votre rôle ne permet pas de modifier ce rendez-vous.")

        requested_status = changes.get("status")
        new_slot_id = changes.get("slot_id", current["slot_id"])
        if new_slot_id != current["slot_id"]:
            if current["status"] not in {"proposed", "confirmed"}:
                raise ConflictError("Seul un rendez-vous en attente ou confirmé peut être déplacé.")
            slot = conn.execute(
                "SELECT id, starts_at FROM interview_slot WHERE id = %s FOR UPDATE",
                (new_slot_id,),
            ).fetchone()
            if not slot:
                raise NotFoundError("Nouveau créneau introuvable.")
            if slot["starts_at"] <= datetime.now(timezone.utc):
                raise ConflictError("Le nouveau créneau est passé et ne peut pas être réservé.")
            is_taken = conn.execute(
                """
                SELECT EXISTS (
                    SELECT 1 FROM interview
                     WHERE slot_id = %s AND id <> %s
                       AND status IN ('proposed', 'confirmed', 'completed', 'no_show')
                ) AS taken
                """,
                (new_slot_id, appointment_id),
            ).fetchone()["taken"]
            if is_taken:
                raise ConflictError("Le nouveau créneau est déjà réservé.")

        current_status = current["status"]
        cancellation_reason = None
        if requested_status in {"completed", "no_show"}:
            # Seul l'intervieweur (ou l'administrateur) constate l'issue, une fois l'heure passée.
            if actor.role == Role.CANDIDATE:
                raise ForbiddenError("Seul le chargé d'entretiens indique l'issue de l'entretien.")
            if current_status != "confirmed":
                raise ConflictError("Seul un rendez-vous confirmé peut être marqué terminé ou absent.")
            if current["starts_at"] > datetime.now(timezone.utc):
                raise ConflictError("L'entretien n'a pas encore commencé.")
            if requested_status == "completed" and changes.get("assessment") is None:
                raise UnprocessableError(
                    "Indiquez votre avis sur l'entretien.",
                    [{"field": "assessment", "issue": "Champ obligatoire pour clôturer l'entretien."}],
                )
            next_status = requested_status
            confirmed_at = current["confirmed_at"]
        elif requested_status == "confirmed":
            if current_status not in {"proposed", "confirmed"}:
                raise ConflictError("Ce rendez-vous ne peut plus être confirmé.")
            next_status = "confirmed"
            confirmed_at = current["confirmed_at"] or datetime.now(timezone.utc)
        elif requested_status == "cancelled":
            if current_status not in {"proposed", "confirmed", "cancelled"}:
                raise ConflictError("Ce rendez-vous ne peut plus être annulé.")
            next_status = "cancelled"
            confirmed_at = current["confirmed_at"]
            cancellation_reason = (changes.get("reason") or "").strip() or None
        else:
            if current_status not in {"proposed", "confirmed"}:
                raise ConflictError("Seul un rendez-vous en attente ou confirmé peut être déplacé.")
            next_status = current_status
            confirmed_at = current["confirmed_at"]

        is_outcome = requested_status in {"completed", "no_show"}
        conn.execute(
            """
            UPDATE interview
               SET slot_id = %s, status = %s, confirmed_at = %s,
                   cancellation_reason = COALESCE(%s, cancellation_reason),
                   assessment = CASE WHEN %s THEN %s ELSE assessment END,
                   assessment_comment = CASE WHEN %s THEN %s ELSE assessment_comment END,
                   outcome_at = CASE WHEN %s THEN now() ELSE outcome_at END
             WHERE id = %s
            """,
            (new_slot_id, next_status, confirmed_at, cancellation_reason,
             is_outcome, changes.get("assessment"), is_outcome, changes.get("comment"), is_outcome,
             appointment_id),
        )
        if requested_status == "cancelled" and current_status in {"proposed", "confirmed"}:
            has_open_appointment = conn.execute(
                """
                SELECT EXISTS (
                    SELECT 1 FROM interview
                     WHERE preregistration_id = %s AND id <> %s
                       AND status IN ('proposed', 'confirmed')
                ) AS has_open
                """,
                (current["preregistration_id"], appointment_id),
            ).fetchone()["has_open"]
            if not has_open_appointment:
                preregistration = conn.execute(
                    "SELECT status FROM preregistration WHERE id = %s",
                    (current["preregistration_id"],),
                ).fetchone()
                if preregistration and preregistration["status"] == "interview_scheduled":
                    previous_status = conn.execute(
                        """
                        SELECT from_status
                          FROM preregistration_status_history
                         WHERE preregistration_id = %s
                           AND to_status = 'interview_scheduled'
                           AND from_status IS NOT NULL
                         ORDER BY changed_at DESC, id DESC
                         LIMIT 1
                        """,
                        (current["preregistration_id"],),
                    ).fetchone()
                    if actor.user_id is not None:
                        conn.execute(
                            "SELECT set_config('app.user_id', %s, true)",
                            (str(actor.user_id),),
                        )
                    conn.execute(
                        "UPDATE preregistration SET status = %s WHERE id = %s",
                        (
                            previous_status["from_status"] if previous_status else "validated",
                            current["preregistration_id"],
                        ),
                    )
        if requested_status == "completed":
            # L'entretien a eu lieu : le dossier passe en attente de décision.
            if actor.user_id is not None:
                conn.execute("SELECT set_config('app.user_id', %s, true)", (str(actor.user_id),))
            conn.execute(
                "UPDATE preregistration SET status = 'interviewed' WHERE id = %s AND status = 'interview_scheduled'",
                (current["preregistration_id"],),
            )
        action = {
            "confirmed": "interview.confirm",
            "cancelled": "interview.cancel",
            "completed": "interview.complete",
            "no_show": "interview.no_show",
        }.get(requested_status, "interview.reschedule")
        audit(
            conn, actor, action, "interview", appointment_id,
            {"status": next_status, "slot_id": new_slot_id, "assessment": changes.get("assessment")},
        )
        result = _appointment_out(conn, appointment_id, actor)
    return result


def undo_outcome(conn: psycopg.Connection, actor: Actor, appointment_id: UUID) -> AppointmentOut:
    """Revenir sur « Entretien passé » / « Candidat absent » juste après l'avoir indiqué."""
    if actor.role not in {Role.INTERVIEWER, Role.ADMIN}:
        raise ForbiddenError("Seul le chargé d'entretiens revient sur l'issue de l'entretien.")
    with translate_db_errors(), conn.transaction():
        current = conn.execute(
            """
            SELECT i.id, i.preregistration_id, i.status, i.outcome_at, s.interviewer_id
              FROM interview i JOIN interview_slot s ON s.id = i.slot_id
             WHERE i.id = %s
             FOR UPDATE OF i
            """,
            (appointment_id,),
        ).fetchone()
        if not current:
            raise NotFoundError("Rendez-vous introuvable.")
        if actor.role == Role.INTERVIEWER and _require_interviewer(actor) != current["interviewer_id"]:
            raise ForbiddenError("Ce rendez-vous ne relève pas de vos créneaux.")
        if current["status"] not in {"completed", "no_show"} or current["outcome_at"] is None:
            raise ConflictError("Cet entretien n'a pas d'issue à annuler.")
        if datetime.now(timezone.utc) - current["outcome_at"] > OUTCOME_UNDO_WINDOW:
            raise ConflictError("L'issue de cet entretien ne peut plus être modifiée.")
        conn.execute(
            """
            UPDATE interview
               SET status = 'confirmed', assessment = NULL, assessment_comment = NULL, outcome_at = NULL
             WHERE id = %s
            """,
            (appointment_id,),
        )
        if current["status"] == "completed":
            if actor.user_id is not None:
                conn.execute("SELECT set_config('app.user_id', %s, true)", (str(actor.user_id),))
            conn.execute(
                "UPDATE preregistration SET status = 'interview_scheduled' WHERE id = %s AND status = 'interviewed'",
                (current["preregistration_id"],),
            )
        audit(conn, actor, "interview.outcome_undo", "interview", appointment_id,
              {"from_status": current["status"]})
        result = _appointment_out(conn, appointment_id, actor)
    return result
