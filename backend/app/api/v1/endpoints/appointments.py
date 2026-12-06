"""Interview availability and candidate appointment routes."""

from datetime import datetime
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Query

from app.core.security import Actor, get_current_actor
from app.db.session import get_db
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentUpdate,
    InterviewSlotCreate,
    InterviewSlotOut,
)
from app.schemas.common import Page
from app.services import appointment_service as svc

router = APIRouter(prefix="/appointments", tags=["Rendez-vous"])


@router.post("/slots", response_model=InterviewSlotOut, status_code=201,
             summary="Enregistrer un créneau de disponibilité")
def create_slot(
    data: InterviewSlotCreate,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> InterviewSlotOut:
    return svc.create_slot(conn, actor, data)


@router.get("/slots", response_model=Page[InterviewSlotOut],
            summary="Consulter les créneaux futurs")
def list_slots(
    start_at: datetime | None = Query(None),
    end_at: datetime | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> Page[InterviewSlotOut]:
    return svc.list_slots(conn, actor, start_at=start_at, end_at=end_at, page=page, size=size)


@router.get("", response_model=Page[AppointmentOut], summary="Consulter ses rendez-vous")
def list_appointments(
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> Page[AppointmentOut]:
    return svc.list_appointments(conn, actor, page=page, size=size)


@router.post("", response_model=AppointmentOut, status_code=201,
             summary="Réserver un créneau et proposer un rendez-vous")
def create_appointment(
    data: AppointmentCreate,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> AppointmentOut:
    return svc.create_appointment(conn, actor, data)


@router.patch("/{appointment_id}", response_model=AppointmentOut,
              summary="Confirmer, déplacer ou annuler un rendez-vous")
def update_appointment(
    appointment_id: UUID,
    data: AppointmentUpdate,
    actor: Actor = Depends(get_current_actor),
    conn: psycopg.Connection = Depends(get_db),
) -> AppointmentOut:
    return svc.update_appointment(conn, actor, appointment_id, data)
