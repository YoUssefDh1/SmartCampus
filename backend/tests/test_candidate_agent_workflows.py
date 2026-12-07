from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.session import get_dict_connection
from app.main import app
from app.services import chat_service
from tests.conftest import requires_db
from tests.helpers import CURRENT_YEAR

client = TestClient(app, raise_server_exceptions=False)
API = "/api/v1"


@pytest.fixture
def fake_chat_llm(monkeypatch):
    calls = []

    async def generate(messages):
        calls.append(messages)
        return "Réponse test."

    monkeypatch.setattr(chat_service, "generate_reply", generate)
    monkeypatch.setattr(chat_service, "get_settings", lambda: Settings(rag_enabled=False))
    return calls


def _chat(candidate, message: str, session_id: str | None = None) -> dict:
    payload = {"message": message}
    if session_id:
        payload["session_id"] = session_id
    response = client.post(f"{API}/chat/message", headers=candidate["headers"], json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def _submit_preregistration(candidate, program_id: str) -> str:
    draft = client.post(
        f"{API}/preregistrations",
        headers=candidate["headers"],
        json={
            "program_id": program_id,
            "academic_year": CURRENT_YEAR,
            "phone": "+216 20 000 000",
            "school_level": "Cycle préparatoire",
        },
    )
    assert draft.status_code == 201, draft.text
    submitted = client.post(
        f"{API}/preregistrations/drafts/{draft.json()['id']}/submit",
        headers=candidate["headers"],
        json={"data_processing_consent": True},
    )
    assert submitted.status_code == 201, submitted.text
    return submitted.json()["id"]


@requires_db
def test_candidate_chat_collects_and_confirms_before_submitting(candidate, fake_chat_llm):
    first = _chat(candidate, "Je veux faire une préinscription en génie informatique à l'IIT.")
    conversation_id = first["session_id"]
    assert first["messages_remaining"] is None
    assert first["pending_action"] is None
    assert "année universitaire" in fake_chat_llm[-1][0]["content"]

    completed = _chat(
        candidate,
        "Pour 2026-2027, mon téléphone est +216 20 123 456 et mon niveau est cycle préparatoire.",
        conversation_id,
    )
    assert completed["pending_action"]["tool"] == "soumettre_preinscription"
    assert "NOT done it yet" in fake_chat_llm[-1][0]["content"]
    with get_dict_connection() as conn:
        assert conn.execute(
            "SELECT count(*) AS n FROM preregistration WHERE candidate_id = %s",
            (candidate["id"],),
        ).fetchone()["n"] == 0
        assert conn.execute(
            "SELECT count(*) AS n FROM preregistration_draft WHERE candidate_id = %s",
            (candidate["id"],),
        ).fetchone()["n"] == 0

    submitted = _chat(candidate, "Oui, je confirme", conversation_id)
    assert submitted["tools_used"] == ["soumettre_preinscription"]
    assert submitted["pending_action"] is None
    assert "Préinscription soumise" in fake_chat_llm[-1][0]["content"]
    with get_dict_connection() as conn:
        row = conn.execute(
            "SELECT academic_year, phone, school_level, status FROM preregistration "
            "WHERE candidate_id = %s",
            (candidate["id"],),
        ).fetchone()
    assert row == {
        "academic_year": "2026-2027",
        "phone": "+216 20 123 456",
        "school_level": "Cycle préparatoire",
        "status": "submitted",
    }


@requires_db
def test_candidate_chat_reserves_a_slot_only_after_the_recap_is_confirmed(
    candidate, make_account, fake_chat_llm
):
    with get_dict_connection() as conn:
        program = conn.execute(
            "SELECT id FROM program WHERE code = 'ING-INFO' AND is_active"
        ).fetchone()
    assert program
    preregistration_id = _submit_preregistration(candidate, str(program["id"]))

    interviewer = make_account("interviewer")
    slot_start = datetime.now(timezone.utc) + timedelta(days=4)
    slot_response = client.post(
        f"{API}/appointments/slots",
        headers={
            "X-Dev-Role": "interviewer",
            "X-Dev-User-Id": interviewer.id,
        },
        json={
            "starts_at": slot_start.isoformat(),
            "ends_at": (slot_start + timedelta(hours=1)).isoformat(),
            "location_or_link": "Salle 2",
        },
    )
    assert slot_response.status_code == 201, slot_response.text
    slot_id = slot_response.json()["id"]
    try:
        listed = _chat(candidate, "Je veux prendre un rendez-vous.")
        conversation_id = listed["session_id"]
        assert "1." in fake_chat_llm[-1][0]["content"]
        assert "Salle 2" in fake_chat_llm[-1][0]["content"]

        proposed = _chat(candidate, "le premier", conversation_id)
        assert proposed["pending_action"]["tool"] == "reserver_rendezvous"
        with get_dict_connection() as conn:
            assert conn.execute(
                "SELECT count(*) AS n FROM interview WHERE preregistration_id = %s",
                (preregistration_id,),
            ).fetchone()["n"] == 0

        reserved = _chat(candidate, "oui", conversation_id)
        assert reserved["tools_used"] == ["reserver_rendezvous"]
        with get_dict_connection() as conn:
            row = conn.execute(
                "SELECT status, slot_id FROM interview WHERE preregistration_id = %s",
                (preregistration_id,),
            ).fetchone()
        assert row == {"status": "proposed", "slot_id": UUID(slot_id)}
    finally:
        with get_dict_connection() as conn:
            conn.execute("DELETE FROM interview WHERE slot_id = %s", (slot_id,))
            conn.execute("DELETE FROM interview_slot WHERE id = %s", (slot_id,))
