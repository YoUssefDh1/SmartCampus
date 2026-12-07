"""Tests SA-76 : préinscription et rendez-vous guidés par l'agent dans le chat.

Les étapes d'un parcours sont écrites par le Backend (sans LLM) : les tests vérifient
la réponse reçue par le candidat, ce qui est enregistré en base, et que le LLM n'est
appelé que pour les vraies questions d'information.
"""
from datetime import datetime, timedelta, timezone
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.agents import action_guard, tools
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


def _chat(headers: dict, message: str, session_id: str | None = None) -> dict:
    payload = {"message": message}
    if session_id:
        payload["session_id"] = session_id
    response = client.post(f"{API}/chat/message", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def _count(table: str, candidate_id: str) -> int:
    with get_dict_connection() as conn:
        return conn.execute(f"SELECT count(*) AS n FROM {table} WHERE candidate_id = %s",
                            (candidate_id,)).fetchone()["n"]


def _program_id(code: str) -> str:
    with get_dict_connection() as conn:
        return str(conn.execute("SELECT id FROM program WHERE code = %s AND is_active", (code,)).fetchone()["id"])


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


@pytest.fixture
def open_slot(make_account):
    """Un créneau d'entretien libre dans quatre jours, supprimé en fin de test."""
    interviewer = make_account("interviewer")
    start = datetime.now(timezone.utc) + timedelta(days=4)
    response = client.post(
        f"{API}/appointments/slots",
        headers={"X-Dev-Role": "interviewer", "X-Dev-User-Id": interviewer.id},
        json={"starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=1)).isoformat(),
              "location_or_link": "Salle 2"},
    )
    assert response.status_code == 201, response.text
    slot_id = response.json()["id"]
    yield slot_id
    with get_dict_connection() as conn:
        conn.execute("DELETE FROM interview WHERE slot_id = %s", (slot_id,))
        conn.execute("DELETE FROM interview_slot WHERE id = %s", (slot_id,))


# --------------------------------------------------------------------------- lecture des réponses (sans base)

@pytest.mark.parametrize("message", [
    "non", "annuler", "no need thank you", "laisse tomber", "Non merci", "je ne veux plus",
    "never mind", "stop", "ma nhebch",
])
def test_stop_phrases_end_the_workflow(message):
    assert action_guard.wants_to_stop(message)


@pytest.mark.parametrize("message", ["2026-2027", "22 123 456", "bac", "Cycle préparatoire à l'IIT", "oui"])
def test_ordinary_answers_do_not_stop_the_workflow(message):
    assert not action_guard.wants_to_stop(message)


@pytest.mark.parametrize("message, answer", [
    ("actually oui", "yes"), ("en fait oui", "yes"), ("finalement oui merci", "yes"), ("si", "yes"),
    ("mais non", "no"), ("en fait non", "no"), ("oui mais quels sont les frais", None),
])
def test_confirmation_ignores_linking_words(message, answer):
    assert action_guard.read_confirmation(message) == answer


def test_no_to_the_optional_average_skips_it():
    state = {tools.PREREGISTRATION_STATE: {"awaiting": "declared_average"}}
    assert tools.skips_optional_question(state, "non")
    assert tools.skips_optional_question(state, "passer")
    assert not tools.skips_optional_question({}, "non")


def test_bare_answers_are_read_for_the_question_asked():
    assert tools._parse_year("2027", awaiting=True) == ("2027-2028", False)
    assert tools._parse_year("2026/27", awaiting=False) == ("2026-2027", False)
    assert tools._parse_year("2026-2028", awaiting=False) == (None, True)
    assert tools._parse_phone("22 123 456", awaiting=True) == ("22 123 456", False)
    assert tools._parse_phone("22 123 456", awaiting=False) == (None, False)  # sans question : il faut le mot
    assert tools._parse_phone("123", awaiting=True) == (None, True)
    assert tools._parse_level("bac", awaiting=True) == "Baccalauréat"
    assert tools._parse_level("l'ai fini ma baccalauréat", awaiting=True) == "Baccalauréat"
    assert tools._parse_level("Niveau d'études  est baccalauréat", awaiting=False) == "Baccalauréat"
    assert tools._parse_level("2e année licence informatique", awaiting=True) == "2e année licence informatique"
    assert tools._parse_level("what else", awaiting=True) is None
    assert tools._parse_level("ok", awaiting=True) is None
    assert tools._parse_average("14,5", awaiting=True) == (14.5, False, False)
    assert tools._parse_average("25/20", awaiting=True) == (None, False, True)
    assert tools._parse_average("passer", awaiting=True) == (None, True, False)


def test_leaked_prompt_is_removed_from_the_reply():
    leaked = (
        "Pour vous aider, dites-moi la formation.\n\n"
        "Visitor profile extracted so far (may be incomplete). It is internal context: never quote it.\n\n"
        "<profile_draft>\n{\"interests\": []}\n</profile_draft>\n\n"
        "I will respond in English, even though the sources are in French."
    )
    assert chat_service._clean_reply(leaked, []) == "Pour vous aider, dites-moi la formation."


# --------------------------------------------------------------------------- préinscription

@requires_db
def test_candidate_preregistration_is_guided_step_by_step(candidate, fake_chat_llm):
    headers = candidate["headers"]
    first = _chat(headers, "Je veux me préinscrire.")
    conversation = first["session_id"]
    assert first["messages_remaining"] is None
    assert "Pour quelle formation" in first["reply"]
    assert "Cycle Préparatoire aux Grandes Écoles d'Ingénieurs (MP1 / MP2) — Institut International de Technologie" in first["reply"]
    assert "Licence Nationale en Gestion — International School of Business" in first["reply"]
    assert first["sources"] == []

    # La formation désignée par le nom complet de l'école (cas réel du test manuel).
    step = _chat(headers, "Cycle Préparatoire a l'institut international de technologie", conversation)
    assert "formation « Cycle Préparatoire aux Grandes Écoles" in step["reply"]
    assert "Pour quelle année universitaire" in step["reply"]

    step = _chat(headers, "2027", conversation)
    assert "année 2027-2028" in step["reply"] and "téléphone" in step["reply"]
    step = _chat(headers, "123", conversation)
    assert "ne semble pas valide" in step["reply"]
    step = _chat(headers, "22 123 456", conversation)
    assert "niveau d'études" in step["reply"]
    step = _chat(headers, "bac", conversation)
    assert "moyenne" in step["reply"]
    recap = _chat(headers, "non", conversation)  # « non » à la moyenne facultative = je passe
    assert "Voici le récapitulatif" in recap["reply"]
    assert "- Téléphone : 22 123 456" in recap["reply"]
    assert "- Niveau d'études : Baccalauréat" in recap["reply"]
    assert "non communiquée" in recap["reply"]
    assert "Répondez « oui » pour confirmer" in recap["reply"]
    assert recap["pending_action"]["tool"] == "soumettre_preinscription"
    assert _count("preregistration", candidate["id"]) == 0
    assert _count("preregistration_draft", candidate["id"]) == 0

    done = _chat(headers, "Oui, je confirme", conversation)
    assert done["tools_used"] == ["soumettre_preinscription"]
    assert "a bien été envoyée" in done["reply"]
    assert fake_chat_llm == []  # tout le parcours est écrit par le Backend
    with get_dict_connection() as conn:
        row = conn.execute(
            "SELECT academic_year, phone, school_level, declared_average, status FROM preregistration "
            "WHERE candidate_id = %s", (candidate["id"],),
        ).fetchone()
        draft = conn.execute("SELECT profile_draft FROM conversation WHERE id = %s", (conversation,)).fetchone()
    assert row == {"academic_year": "2027-2028", "phone": "22 123 456", "school_level": "Baccalauréat",
                   "declared_average": None, "status": "submitted"}
    assert tools.PREREGISTRATION_ACTIVE not in draft["profile_draft"]


@requires_db
def test_everything_given_at_once_goes_straight_to_the_recap(candidate, fake_chat_llm):
    headers = candidate["headers"]
    first = _chat(headers, "Je veux faire une préinscription en génie informatique à l'IIT.")
    assert "Pour quelle année universitaire" in first["reply"]
    recap = _chat(
        headers,
        "Pour 2026-2027, mon téléphone est +216 20 123 456, je suis en cycle préparatoire, moyenne 14,5.",
        first["session_id"],
    )
    assert recap["pending_action"]["tool"] == "soumettre_preinscription"
    assert "- Formation : Cycle Ingénieur en Génie Informatique" in recap["reply"]
    assert "- Moyenne déclarée : 14,5/20" in recap["reply"]

    # Correction après le récapitulatif : un nouveau récapitulatif remplace l'ancien.
    corrected = _chat(headers, "mon téléphone est +216 55 000 111", first["session_id"])
    assert "- Téléphone : +216 55 000 111" in corrected["reply"]
    assert corrected["pending_action"]["id"] != recap["pending_action"]["id"]


@requires_db
def test_the_user_conversation_from_the_manual_test(candidate, fake_chat_llm):
    """Rejoue la conversation du test manuel : plus de réponse à côté, « no need » annule."""
    headers = candidate["headers"]
    first = _chat(headers, "Je veux me préinscrire.")
    conversation = first["session_id"]
    vague = _chat(headers, "what else", conversation)  # langue incertaine : on garde celle du parcours
    assert "Je n'ai pas reconnu cette formation" in vague["reply"]
    assert "Pour quelle formation" in vague["reply"]
    stopped = _chat(headers, "no need thank you", conversation)
    assert "cancelled" in stopped["reply"] and "nothing was saved" in stopped["reply"]
    assert "profile_draft" not in stopped["reply"]
    assert fake_chat_llm == []
    with get_dict_connection() as conn:
        draft = conn.execute("SELECT profile_draft FROM conversation WHERE id = %s", (conversation,)).fetchone()
    assert not set(tools.WORKFLOW_KEYS) & set(draft["profile_draft"])
    assert _count("preregistration", candidate["id"]) == 0


@requires_db
def test_refusing_the_recap_saves_nothing(candidate, fake_chat_llm):
    headers = candidate["headers"]
    first = _chat(headers, "Je veux m'inscrire en génie informatique")
    recap = _chat(headers, "2026-2027, téléphone 20 123 456, je suis en licence, moyenne 12",
                  first["session_id"])
    assert recap["pending_action"]
    refused = _chat(headers, "non", first["session_id"])
    assert "rien n'a été enregistré" in refused["reply"]
    assert _count("preregistration", candidate["id"]) == 0
    assert _count("preregistration_draft", candidate["id"]) == 0
    other = _chat(headers, "Quelles formations proposez-vous ?", first["session_id"])
    again = _chat(headers, "oui", first["session_id"])  # autre message entre-temps : plus rien à reprendre
    assert other["tools_used"] != ["soumettre_preinscription"]
    assert again["tools_used"] == []
    assert _count("preregistration", candidate["id"]) == 0


@requires_db
def test_changing_your_mind_right_after_refusing_sends_it(candidate, fake_chat_llm):
    """Cas du test manuel : « non » au récapitulatif, puis « actually oui »."""
    headers = candidate["headers"]
    first = _chat(headers, "Je veux m'inscrire en génie informatique")
    _chat(headers, "2027-2028, téléphone 58 625 031, j'ai fini mon baccalauréat, moyenne 14.43",
          first["session_id"])
    refused = _chat(headers, "non", first["session_id"])
    assert "répondez simplement « oui »" in refused["reply"]
    resumed = _chat(headers, "actually oui", first["session_id"])
    assert resumed["tools_used"] == ["soumettre_preinscription"]
    assert resumed["reply"].startswith("Très bien, je reprends. C'est fait")
    assert fake_chat_llm == []
    with get_dict_connection() as conn:
        row = conn.execute("SELECT school_level, declared_average FROM preregistration WHERE candidate_id = %s",
                           (candidate["id"],)).fetchone()
    assert row["school_level"] == "Baccalauréat" and float(row["declared_average"]) == 14.43


@requires_db
def test_a_question_in_the_middle_is_answered_then_the_workflow_resumes(candidate, fake_chat_llm):
    headers = candidate["headers"]
    first = _chat(headers, "Je veux m'inscrire en génie informatique")
    answer = _chat(headers, "Quels sont les frais ?", first["session_id"])
    assert answer["tools_used"] == ["frais_scolarite"]
    assert answer["reply"].startswith("Réponse test.")
    assert "Pour reprendre votre préinscription : Pour quelle année universitaire" in answer["reply"]
    step = _chat(headers, "2026-2027", first["session_id"])
    assert "téléphone" in step["reply"]


# --------------------------------------------------------------------------- visiteur

@requires_db
def test_a_guest_is_asked_to_log_in(guest, fake_chat_llm):
    wants = _chat(guest.headers, "Je veux faire une préinscription")
    assert "connectez-vous d'abord avec votre compte candidat" in wants["reply"]
    assert wants["pending_action"] is None
    assert fake_chat_llm == []
    asks = _chat(guest.headers, "Comment s'inscrire en génie informatique ?")
    assert asks["reply"].startswith("Réponse test.")
    assert "connectez-vous avec votre compte candidat" in asks["reply"]
    booking = _chat(guest.headers, "Je veux prendre un rendez-vous")
    assert "réserver un entretien" in booking["reply"] and "connectez-vous" in booking["reply"]


# --------------------------------------------------------------------------- rendez-vous

@requires_db
def test_appointment_needs_a_preregistration_first(candidate, fake_chat_llm):
    reply = _chat(candidate["headers"], "Je veux prendre un rendez-vous.")
    assert "il faut d'abord envoyer une préinscription" in reply["reply"]
    assert reply["pending_action"] is None


@requires_db
def test_candidate_chat_reserves_a_slot_only_after_the_recap_is_confirmed(candidate, open_slot, fake_chat_llm):
    preregistration_id = _submit_preregistration(candidate, _program_id("ING-INFO"))
    headers = candidate["headers"]
    listed = _chat(headers, "Je veux prendre un rendez-vous.")
    conversation = listed["session_id"]
    assert "1. " in listed["reply"] and "Salle 2" in listed["reply"]
    assert "heure de Tunis" in listed["reply"]

    unclear = _chat(headers, "le 99", conversation)
    assert "Je n'ai pas compris votre choix" in unclear["reply"]
    proposed = _chat(headers, "le premier", conversation)
    assert proposed["pending_action"]["tool"] == "reserver_rendezvous"
    assert "Vous avez choisi l'entretien du" in proposed["reply"]
    with get_dict_connection() as conn:
        assert conn.execute("SELECT count(*) AS n FROM interview WHERE preregistration_id = %s",
                            (preregistration_id,)).fetchone()["n"] == 0

    reserved = _chat(headers, "oui", conversation)
    assert reserved["tools_used"] == ["reserver_rendezvous"]
    assert "C'est réservé" in reserved["reply"] and "« proposé »" in reserved["reply"]
    assert fake_chat_llm == []
    with get_dict_connection() as conn:
        row = conn.execute("SELECT status, slot_id FROM interview WHERE preregistration_id = %s",
                           (preregistration_id,)).fetchone()
    assert row == {"status": "proposed", "slot_id": UUID(open_slot)}

    again = _chat(headers, "Je veux prendre un rendez-vous.", conversation)
    assert "déjà un rendez-vous en cours" in again["reply"]


@requires_db
def test_a_slot_taken_meanwhile_is_explained(candidate, make_account, open_slot, fake_chat_llm):
    _submit_preregistration(candidate, _program_id("ING-INFO"))
    headers = candidate["headers"]
    listed = _chat(headers, "Je veux prendre un rendez-vous.")
    proposed = _chat(headers, "1", listed["session_id"])
    assert proposed["pending_action"]

    # Un autre candidat réserve le même créneau avant le « oui ».
    other = make_account("candidate")
    other_headers = {"X-Dev-Role": "candidate", "X-Dev-User-Id": other.id}
    draft = client.post(f"{API}/preregistrations", headers=other_headers, json={
        "program_id": _program_id("ING-INFO"), "academic_year": CURRENT_YEAR,
        "phone": "+216 20 000 001", "school_level": "Licence"}).json()
    other_prereg = client.post(f"{API}/preregistrations/drafts/{draft['id']}/submit", headers=other_headers,
                               json={"data_processing_consent": True}).json()
    taken = client.post(f"{API}/appointments", headers=other_headers,
                        json={"preregistration_id": other_prereg["id"], "slot_id": open_slot})
    assert taken.status_code == 201, taken.text

    failed = _chat(headers, "oui", listed["session_id"])
    assert "Je n'ai pas pu réserver ce créneau" in failed["reply"]
    assert "Rien n'a été enregistré" in failed["reply"]
