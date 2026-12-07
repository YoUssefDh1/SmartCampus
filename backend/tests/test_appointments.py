from datetime import datetime, timedelta, timezone

import pytest

from tests.helpers import API, CURRENT_YEAR, CANDIDATE, assert_error, make_program

pytestmark = pytest.mark.usefixtures("catalog_cleanup")


@pytest.fixture
def interviewer_account(make_account, db):
    account = make_account("interviewer")
    yield account
    db.execute(
        "DELETE FROM interview WHERE slot_id IN "
        "(SELECT id FROM interview_slot WHERE interviewer_id = %s)",
        (account.id,),
    )
    db.execute("DELETE FROM interview_slot WHERE interviewer_id = %s", (account.id,))


def interviewer_headers(account) -> dict[str, str]:
    return {
        "X-Dev-Role": "interviewer",
        "X-Dev-User-Id": str(account.id),
    }


def create_slot(client, interviewer, start: datetime):
    return client.post(
        f"{API}/appointments/slots",
        headers=interviewer_headers(interviewer),
        json={
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(hours=1)).isoformat(),
            "location_or_link": "Salle 2 / https://meet.example.test",
        },
    )


def submit_preregistration(client, headers, program_id: str) -> str:
    draft = client.post(
        f"{API}/preregistrations",
        headers=headers,
        json={
            "program_id": program_id,
            "academic_year": CURRENT_YEAR,
            "phone": "+216 20 000 000",
            "school_level": "Cycle préparatoire",
        },
    )
    assert draft.status_code == 201, draft.text
    response = client.post(
        f"{API}/preregistrations/drafts/{draft.json()['id']}/submit",
        headers=headers,
        json={"data_processing_consent": True},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_interviewer_can_record_future_slots_and_overlaps_are_rejected(
    client, candidate, interviewer_account
):
    start = datetime.now(timezone.utc) + timedelta(days=2)
    created = create_slot(client, interviewer_account, start)
    assert created.status_code == 201, created.text
    slot = created.json()
    assert slot["is_available"] is True
    assert slot["interviewer_id"] == str(interviewer_account.id)

    interviewer_list = client.get(
        f"{API}/appointments/slots",
        headers=interviewer_headers(interviewer_account),
    )
    assert interviewer_list.status_code == 200
    assert interviewer_list.json()["total"] == 1

    candidate_list = client.get(f"{API}/appointments/slots", headers=candidate["headers"])
    assert candidate_list.status_code == 200
    assert candidate_list.json()["items"][0]["id"] == slot["id"]

    assert_error(
        create_slot(client, interviewer_account, start + timedelta(minutes=30)),
        409,
        "CONFLICT",
    )
    assert_error(
        client.post(
            f"{API}/appointments/slots",
            headers=candidate["headers"],
            json={
                "starts_at": start.isoformat(),
                "ends_at": (start + timedelta(hours=1)).isoformat(),
            },
        ),
        403,
        "FORBIDDEN",
    )


def test_booking_blocks_slot_until_cancelled_and_candidate_can_confirm(
    client, candidate, interviewer_account, make_account
):
    program = make_program(client, cycle="engineering")
    preregistration_id = submit_preregistration(client, candidate["headers"], program["id"])
    start = datetime.now(timezone.utc) + timedelta(days=3)
    slot_response = create_slot(client, interviewer_account, start)
    assert slot_response.status_code == 201, slot_response.text
    slot_id = slot_response.json()["id"]

    booked = client.post(
        f"{API}/appointments",
        headers=candidate["headers"],
        json={"preregistration_id": preregistration_id, "slot_id": slot_id},
    )
    assert booked.status_code == 201, booked.text
    appointment = booked.json()
    assert appointment["status"] == "proposed"

    second_account = make_account("candidate")
    second_login = client.post(
        f"{API}/auth/login",
        json={"email": second_account.email, "password": "SecurePassword123!"},
    )
    assert second_login.status_code == 200, second_login.text
    second_headers = {"Authorization": f"Bearer {second_login.json()['access_token']}"}
    second_preregistration = submit_preregistration(client, second_headers, program["id"])

    assert_error(
        client.post(
            f"{API}/appointments",
            headers=second_headers,
            json={"preregistration_id": second_preregistration, "slot_id": slot_id},
        ),
        409,
        "CONFLICT",
    )
    available_slots = client.get(f"{API}/appointments/slots", headers=candidate["headers"])
    assert available_slots.status_code == 200
    assert available_slots.json()["total"] == 0

    confirmed = client.patch(
        f"{API}/appointments/{appointment['id']}",
        headers=candidate["headers"],
        json={"status": "confirmed"},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "confirmed"
    assert confirmed.json()["confirmed_at"] is not None

    second_appointments = client.get(f"{API}/appointments", headers=second_headers)
    assert second_appointments.status_code == 200
    assert second_appointments.json()["total"] == 0
    assert_error(
        client.patch(
            f"{API}/appointments/{appointment['id']}",
            headers=second_headers,
            json={"status": "confirmed"},
        ),
        403,
        "FORBIDDEN",
    )

    interviewer_appointments = client.get(
        f"{API}/appointments",
        headers=interviewer_headers(interviewer_account),
    )
    assert interviewer_appointments.status_code == 200
    assert interviewer_appointments.json()["items"][0]["id"] == appointment["id"]

    cancelled = client.patch(
        f"{API}/appointments/{appointment['id']}",
        headers=candidate["headers"],
        json={"status": "cancelled"},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    available_again = client.get(f"{API}/appointments/slots", headers=candidate["headers"])
    assert available_again.status_code == 200
    assert available_again.json()["total"] == 1
    application = client.get(f"{API}/preregistrations/me", headers=candidate["headers"])
    assert application.status_code == 200
    assert application.json()["items"][0]["status"] == "submitted"


def test_slot_requires_timezone_and_positive_duration(client, interviewer_account):
    start = datetime.now(timezone.utc) + timedelta(days=1)
    headers = interviewer_headers(interviewer_account)
    assert_error(
        client.post(
            f"{API}/appointments/slots",
            headers=headers,
            json={"starts_at": "2026-12-10T10:00:00", "ends_at": "2026-12-10T11:00:00"},
        ),
        422,
        "VALIDATION_ERROR",
    )
    assert_error(
        client.post(
            f"{API}/appointments/slots",
            headers=headers,
            json={
                "starts_at": start.isoformat(),
                "ends_at": start.isoformat(),
            },
        ),
        422,
        "VALIDATION_ERROR",
    )


def test_interviewer_edits_and_deletes_a_free_slot_but_not_a_booked_one(
    client, candidate, interviewer_account
):
    headers = interviewer_headers(interviewer_account)
    start = datetime.now(timezone.utc) + timedelta(days=4)
    slot = create_slot(client, interviewer_account, start).json()

    moved = client.patch(
        f"{API}/appointments/slots/{slot['id']}",
        headers=headers,
        json={
            "starts_at": (start + timedelta(hours=2)).isoformat(),
            "ends_at": (start + timedelta(hours=3)).isoformat(),
            "location_or_link": "Salle 5",
        },
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["location_or_link"] == "Salle 5"
    assert_error(
        client.patch(f"{API}/appointments/slots/{slot['id']}", headers=candidate["headers"],
                     json={"location_or_link": "Salle 6"}),
        403, "FORBIDDEN",
    )

    program = make_program(client, cycle="engineering")
    preregistration_id = submit_preregistration(client, candidate["headers"], program["id"])
    booked = client.post(f"{API}/appointments", headers=candidate["headers"],
                         json={"preregistration_id": preregistration_id, "slot_id": slot["id"]})
    assert booked.status_code == 201, booked.text
    assert_error(client.delete(f"{API}/appointments/slots/{slot['id']}", headers=headers), 409, "CONFLICT")

    free = create_slot(client, interviewer_account, start + timedelta(days=1)).json()
    deleted = client.delete(f"{API}/appointments/slots/{free['id']}", headers=headers)
    assert deleted.status_code == 204, deleted.text


def test_interviewer_cancels_with_a_reason_and_records_the_outcome(
    client, candidate, interviewer_account, db
):
    headers = interviewer_headers(interviewer_account)
    program = make_program(client, cycle="engineering")
    preregistration_id = submit_preregistration(client, candidate["headers"], program["id"])
    start = datetime.now(timezone.utc) + timedelta(days=5)
    slot = create_slot(client, interviewer_account, start).json()
    appointment = client.post(f"{API}/appointments", headers=candidate["headers"],
                              json={"preregistration_id": preregistration_id, "slot_id": slot["id"]}).json()

    dossier = client.get(f"{API}/appointments/{appointment['id']}/dossier", headers=headers)
    assert dossier.status_code == 200, dossier.text
    assert dossier.json()["school_level"] == "Cycle préparatoire"
    assert_error(client.get(f"{API}/appointments/{appointment['id']}/dossier", headers=candidate["headers"]),
                 403, "FORBIDDEN")

    assert_error(client.patch(f"{API}/appointments/{appointment['id']}", headers=headers,
                              json={"status": "confirmed", "reason": "x"}), 422, "VALIDATION_ERROR")
    cancelled = client.patch(f"{API}/appointments/{appointment['id']}", headers=headers,
                             json={"status": "cancelled", "reason": "Indisponible ce jour-là."})
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["cancellation_reason"] == "Indisponible ce jour-là."

    second_slot = create_slot(client, interviewer_account, start + timedelta(days=1)).json()
    second = client.post(f"{API}/appointments", headers=candidate["headers"],
                         json={"preregistration_id": preregistration_id, "slot_id": second_slot["id"]}).json()
    client.patch(f"{API}/appointments/{second['id']}", headers=candidate["headers"], json={"status": "confirmed"})
    assert_error(client.patch(f"{API}/appointments/{second['id']}", headers=headers, json={"status": "completed"}),
                 409, "CONFLICT")

    # L'entretien a eu lieu : on recule le créneau dans le passé.
    db.execute("UPDATE interview_slot SET starts_at = now() - interval '2 hours', "
               "ends_at = now() - interval '1 hour' WHERE id = %s", (second_slot["id"],))
    assert_error(client.patch(f"{API}/appointments/{second['id']}", headers=candidate["headers"],
                              json={"status": "completed"}), 403, "FORBIDDEN")
    done = client.patch(f"{API}/appointments/{second['id']}", headers=headers, json={"status": "no_show"})
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "no_show"

    # Erreur de clic : l'intervieweur revient sur l'issue puis rend son avis.
    undone = client.post(f"{API}/appointments/{second['id']}/undo-outcome", headers=headers)
    assert undone.status_code == 200, undone.text
    assert undone.json()["status"] == "confirmed"
    assert_error(client.patch(f"{API}/appointments/{second['id']}", headers=headers,
                              json={"status": "completed"}), 422, "VALIDATION_ERROR")
    completed = client.patch(f"{API}/appointments/{second['id']}", headers=headers,
                             json={"status": "completed", "assessment": "favorable", "comment": "Motivé."})
    assert completed.status_code == 200, completed.text
    assert completed.json()["assessment"] == "favorable"
    # Le candidat ne voit jamais l'avis.
    mine = client.get(f"{API}/appointments", headers=candidate["headers"]).json()["items"]
    assert all(item["assessment"] is None and item["assessment_comment"] is None for item in mine)
    db.execute("UPDATE interview SET outcome_at = now() - interval '1 hour' WHERE id = %s", (second["id"],))
    assert_error(client.post(f"{API}/appointments/{second['id']}/undo-outcome", headers=headers),
                 409, "CONFLICT")
