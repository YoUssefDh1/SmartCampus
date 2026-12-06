"""Interview availability, reservation, and confirmation workflow."""

from datetime import datetime, timezone
from uuid import UUID

import psycopg

from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.security import Actor, Role
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentUpdate,
    InterviewSlotCreate,
    InterviewSlotOut,
)
from app.schemas.common import Page
from app.services.db_utils import audit, translate_db_errors

_BLOCKING_STATUSES = ("proposed", "confirmed", "completed", "no_show")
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


def _appointment_out(conn: psycopg.Connection, appointment_id: UUID) -> AppointmentOut:
    row = conn.execute(_APPOINTMENT_SELECT + " WHERE i.id = %s", (appointment_id,)).fetchone()
    if not row:
        raise NotFoundError("Rendez-vous introuvable.")
    return AppointmentOut(**row)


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
        result = _appointment_out(conn, appointment_id)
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
        items=[AppointmentOut(**row) for row in rows],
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
                   r.candidate_id, s.interviewer_id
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
        if requested_status == "confirmed":
            if current_status not in {"proposed", "confirmed"}:
                raise ConflictError("Ce rendez-vous ne peut plus être confirmé.")
            next_status = "confirmed"
            confirmed_at = current["confirmed_at"] or datetime.now(timezone.utc)
        elif requested_status == "cancelled":
            if current_status not in {"proposed", "confirmed", "cancelled"}:
                raise ConflictError("Ce rendez-vous ne peut plus être annulé.")
            next_status = "cancelled"
            confirmed_at = current["confirmed_at"]
        else:
            if current_status not in {"proposed", "confirmed"}:
                raise ConflictError("Seul un rendez-vous en attente ou confirmé peut être déplacé.")
            next_status = current_status
            confirmed_at = current["confirmed_at"]

        conn.execute(
            """
            UPDATE interview
               SET slot_id = %s, status = %s, confirmed_at = %s
             WHERE id = %s
            """,
            (new_slot_id, next_status, confirmed_at, appointment_id),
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
        action = {
            "confirmed": "interview.confirm",
            "cancelled": "interview.cancel",
        }.get(requested_status, "interview.reschedule")
        audit(
            conn, actor, action, "interview", appointment_id,
            {"status": next_status, "slot_id": new_slot_id},
        )
        result = _appointment_out(conn, appointment_id)
    return result
