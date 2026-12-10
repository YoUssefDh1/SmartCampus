"""Tests SA-63 : sécuriser l'exécution des actions de l'agent.

- Permissions vérifiées avant chaque outil (rôle, conversation qui appartient à l'utilisateur).
- Appels répétitifs limités (budget par session, action jamais refaite, double « oui »).
- Confirmation explicite avant toute action qui modifie des données.
"""
import asyncio
import dataclasses

import pytest
from fastapi.testclient import TestClient

from app.agents import action_guard, tool_selection, tools
from app.agents.action_guard import read_confirmation
from app.agents.tool_selection import Decision
from app.agents.tools import Tool, ToolCall, ToolContext
from app.core.config import Settings
from app.db.session import get_dict_connection
from app.main import app
from app.services import chat_service, tool_agent_service
from tests.conftest import GuestContext, requires_db

client = TestClient(app, raise_server_exceptions=False)
HANDOVER = "Je veux parler à un conseiller"


# --------------------------------------------------------------------------- confirmation explicite

@pytest.mark.parametrize("message", ["oui", "Oui, je confirme !", "ok merci", "OK", "yes", "Yes please",
                                     "d'accord", "ey", "na3am", "behi", "نعم", "إيه"])
def test_clear_yes(message):
    assert read_confirmation(message) == "yes"


@pytest.mark.parametrize("message", ["non", "Non merci", "annuler", "cancel", "no", "la", "لا"])
def test_clear_no(message):
    assert read_confirmation(message) == "no"


@pytest.mark.parametrize("message", ["oui mais combien ça coûte ?", "non je veux les frais", "peut-être",
                                     "Quels sont les frais ?", "", "?"])
def test_anything_else_is_not_a_confirmation(message):
    assert read_confirmation(message) is None


def test_confirmation_question_names_the_action_in_the_student_language():
    fr = action_guard.confirmation_question("transmettre cette conversation", "fr", 10)
    assert "je vais transmettre cette conversation" in fr and "« oui »" in fr and "10 minutes" in fr
    en = action_guard.confirmation_question("pass this conversation", "en", 10)
    assert "I will pass this conversation" in en and '"yes"' in en


def test_only_tools_that_change_data_need_a_confirmation():
    assert tools.TOOLS["relais_humain"].requires_confirmation
    assert tools.TOOLS["soumettre_preinscription"].requires_confirmation
    assert tools.TOOLS["reserver_rendezvous"].requires_confirmation
    assert not tools.TOOLS["preparer_preinscription"].requires_confirmation
    assert not tools.TOOLS["lister_creneaux"].requires_confirmation
    assert not any(tools.TOOLS[name].requires_confirmation
                   for name in ("rechercher_formations", "fiche_formation", "frais_scolarite",
                                "conditions_admission", "programme_etudes", "comparer_formations"))


# --------------------------------------------------------------------------- permissions

CANDIDATE_ONLY = Tool("creer_preinscription", "Créer une préinscription.", "{}", "action",
                      "start_preregistration", lambda conn, args, ctx: "Préinscription créée (test).",
                      allowed_roles=frozenset({"candidate"}),
                      confirmation_fr="créer votre préinscription (test)")


def test_role_is_checked_before_the_tool():
    with pytest.raises(action_guard.PermissionDenied) as denied:
        action_guard.check_permission(None, CANDIDATE_ONLY, ToolContext("c", "m", actor_role="guest"))
    assert denied.value.directive == action_guard.ROLE_DIRECTIVE


def test_an_action_needs_an_identified_conversation():
    with pytest.raises(action_guard.PermissionDenied):
        action_guard.check_permission(None, tools.TOOLS["relais_humain"], ToolContext(None, "m"))


# --------------------------------------------------------------------------- parcours dans le chat

def _chat(guest: GuestContext, message: str, session_id: str | None = None) -> dict:
    payload = {"message": message}
    if session_id:
        payload["session_id"] = session_id
    response = client.post("/api/v1/chat/message", headers=guest.headers, json=payload)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def fake_llm(monkeypatch):
    calls = []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return "Réponse test."

    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)
    monkeypatch.setattr(chat_service, "get_settings", lambda: Settings(rag_enabled=False))
    return calls


def _rows(sql: str, *params) -> list[dict]:
    with get_dict_connection() as conn:
        return conn.execute(sql, params).fetchall()


def _handovers(conversation_id: str) -> int:
    return len(_rows("SELECT id FROM handover WHERE conversation_id = %s", conversation_id))


def _pending_statuses(conversation_id: str) -> list[str]:
    return [r["status"] for r in _rows("SELECT status FROM agent_pending_action WHERE conversation_id = %s "
                                       "ORDER BY created_at", conversation_id)]


def _run_statuses(conversation_id: str) -> list[str]:
    return [r["status"] for r in _rows("SELECT status FROM agent_run WHERE conversation_id = %s "
                                       "ORDER BY created_at", conversation_id)]


@requires_db
def test_action_waits_for_yes_then_runs_once(guest: GuestContext, fake_llm):
    asked = _chat(guest, HANDOVER)
    conversation = asked["session_id"]
    assert asked["pending_action"]["tool"] == "relais_humain"
    assert asked["tools_used"] == [] and asked["next_action"] == "ask_question"
    assert asked["reply"].endswith("(cette demande expire dans 10 minutes).")
    assert "NOT done it yet" in fake_llm[0][0]["content"]
    assert _handovers(conversation) == 0  # rien n'est modifié avant le « oui »

    done = _chat(guest, "Oui, je confirme", conversation)
    assert done["tools_used"] == ["relais_humain"] and done["next_action"] == "handover_human"
    assert done["pending_action"] is None
    assert _handovers(conversation) == 1
    assert _pending_statuses(conversation) == ["confirmed"]

    again = _chat(guest, "oui", conversation)  # un second « oui » ne refait rien
    assert again["tools_used"] == []
    assert _handovers(conversation) == 1
    assert _run_statuses(conversation) == ["pending_confirmation", "success"]


@requires_db
def test_no_cancels_the_action(guest: GuestContext, fake_llm):
    conversation = _chat(guest, HANDOVER)["session_id"]
    cancelled = _chat(guest, "non merci", conversation)
    assert cancelled["tools_used"] == [] and cancelled["pending_action"] is None
    assert "declined the action" in fake_llm[-1][0]["content"]
    assert _handovers(conversation) == 0
    assert _pending_statuses(conversation) == ["cancelled"]
    assert _run_statuses(conversation) == ["pending_confirmation", "cancelled"]


@requires_db
def test_another_question_does_not_confirm(guest: GuestContext, fake_llm):
    conversation = _chat(guest, HANDOVER)["session_id"]
    other = _chat(guest, "Quels sont les frais du génie informatique ?", conversation)
    assert other["tools_used"] == ["frais_scolarite"]
    assert _handovers(conversation) == 0 and _pending_statuses(conversation) == ["pending"]
    assert _chat(guest, "oui", conversation)["tools_used"] == ["relais_humain"]


@requires_db
def test_an_expired_action_is_never_run(guest: GuestContext, fake_llm):
    conversation = _chat(guest, HANDOVER)["session_id"]
    with get_dict_connection() as conn:
        conn.execute("UPDATE agent_pending_action SET created_at = now() - interval '1 hour', "
                     "expires_at = now() - interval '1 minute' WHERE conversation_id = %s", (conversation,))
    late = _chat(guest, "oui", conversation)
    assert late["tools_used"] == []
    assert _handovers(conversation) == 0
    assert _pending_statuses(conversation) == ["expired"]


@requires_db
def test_a_done_action_is_not_repeated(guest: GuestContext, fake_llm):
    conversation = _chat(guest, HANDOVER)["session_id"]
    _chat(guest, "oui", conversation)
    repeat = _chat(guest, HANDOVER, conversation)
    assert repeat["pending_action"] is None
    assert "already carried out" in fake_llm[-1][0]["content"]
    assert _pending_statuses(conversation) == ["confirmed"]
    assert _run_statuses(conversation)[-1] == "limited"


@requires_db
def test_tool_budget_limits_repeated_calls(guest: GuestContext, monkeypatch, fake_llm):
    monkeypatch.setattr(chat_service, "get_settings",
                        lambda: Settings(rag_enabled=False, agent_tool_calls_per_window=2))

    async def must_not_be_called(*_args, **_kwargs):
        raise AssertionError("pas d'appel LLM quand le budget est dépassé")

    monkeypatch.setattr(tool_selection, "select_with_llm", must_not_be_called)
    question = "Quels sont les frais du génie informatique ?"
    conversation = _chat(guest, question)["session_id"]
    assert _chat(guest, question, conversation)["tools_used"] == ["frais_scolarite"]
    limited = _chat(guest, question, conversation)
    assert limited["tools_used"] == []
    assert "paused them" in fake_llm[-1][0]["content"]
    assert _chat(guest, "C'est quoi le mieux pour moi après le lycée ?", conversation)["tools_used"] == []
    assert _run_statuses(conversation) == ["success", "success", "limited"]


@requires_db
def test_budget_counts_every_conversation_of_the_session(guest: GuestContext, monkeypatch, fake_llm):
    monkeypatch.setattr(chat_service, "get_settings",
                        lambda: Settings(rag_enabled=False, agent_tool_calls_per_window=1))
    question = "Quels sont les frais du génie informatique ?"
    assert _chat(guest, question)["tools_used"] == ["frais_scolarite"]
    response = client.post("/api/v1/chat/message", headers=guest.headers,
                           json={"message": question, "new_conversation": True}).json()
    assert response["tools_used"] == []  # une nouvelle conversation ne remet pas le compteur à zéro


# --------------------------------------------------------------------------- permissions en situation

def _step(message: str, conversation_id: str, guest_session_id: str, **kwargs) -> tool_agent_service.ToolStep:
    return asyncio.run(tool_agent_service.run_tool_step(
        message=message, search_query=None, history=[], conversation_id=conversation_id,
        settings=Settings(), connect=get_dict_connection, guest_session_id=guest_session_id, **kwargs))


@requires_db
def test_action_on_another_session_conversation_is_denied(guest: GuestContext, other_guest: GuestContext,
                                                          fake_llm):
    conversation = _chat(guest, "Bonjour")["session_id"]
    step = _step(HANDOVER, conversation, other_guest.session_id)
    assert step.directive == action_guard.CONVERSATION_DIRECTIVE
    assert step.pending_action is None
    assert _pending_statuses(conversation) == [] and _run_statuses(conversation) == ["denied"]


@requires_db
def test_candidate_only_action_is_refused_to_a_guest_and_confirmed_by_a_candidate(guest: GuestContext,
                                                                                  monkeypatch, fake_llm):
    """Préparation de la future préinscription : action réservée aux candidats, avec confirmation."""
    conversation = _chat(guest, "Bonjour")["session_id"]
    ran = []
    tool = dataclasses.replace(CANDIDATE_ONLY, run=lambda conn, args, ctx: ran.append(args) or "Créée.")
    monkeypatch.setitem(tools.TOOLS, tool.name, tool)
    monkeypatch.setattr(tool_selection, "decide",
                        lambda *_args: Decision(call=ToolCall(tool.name, {"program_code": "MP-FIN"})))

    refused = _step("Je veux m'inscrire", conversation, guest.session_id, actor_role="guest")
    assert refused.directive == action_guard.ROLE_DIRECTIVE and ran == []

    proposed = _step("Je veux m'inscrire", conversation, guest.session_id, actor_role="candidate")
    assert proposed.pending_action["summary"] == "créer votre préinscription (test)" and ran == []
    done = _step("oui", conversation, guest.session_id, actor_role="candidate")
    assert done.tools_used == ["creer_preinscription"] and done.next_action == "start_preregistration"
    assert ran == [{"program_code": "MP-FIN"}]  # exactement les arguments confirmés
    assert _run_statuses(conversation) == ["denied", "pending_confirmation", "success"]
