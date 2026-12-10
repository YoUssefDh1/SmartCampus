"""Configuration de l'agent : outils métier et sources autorisés (migration 014).

- API /agent/config : lecture par école, droits (administrateur, responsable de l'école).
- Application : outil désactivé -> l'étape outils ne l'utilise pas ; sources désactivées ->
  la recherche ne renvoie plus leurs passages.
"""
import asyncio
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.agents import tool_selection
from app.agents.tool_selection import select_with_llm as real_select_with_llm
from app.core.config import Settings, get_settings
from app.db.session import get_connection, get_dict_connection
from app.main import app
from app.services import agent_config_service, chat_service, llm_service, rag_service
from tests.conftest import GuestContext, requires_db
from tests.helpers import ADMIN, CANDIDATE, DIRECTION, IIT, ISB

client = TestClient(app, raise_server_exceptions=False)
API = "/api/v1/agent/config"


@pytest.fixture
def agent_settings():
    """Garde la configuration réelle et la remet après le test (base partagée avec le dev)."""
    with get_dict_connection() as conn:
        saved = conn.execute("SELECT * FROM agent_setting").fetchall()
        conn.execute("DELETE FROM agent_setting")
    yield
    with get_dict_connection() as conn:
        conn.execute("DELETE FROM agent_setting")
        for row in saved:
            conn.execute(
                """INSERT INTO agent_setting (id, institution_id, disabled_tools, knowledge_base_enabled,
                                              uploaded_documents_enabled, updated_by_id, updated_at)
                   VALUES (%(id)s, %(institution_id)s, %(disabled_tools)s, %(knowledge_base_enabled)s,
                           %(uploaded_documents_enabled)s, %(updated_by_id)s, %(updated_at)s)""", row)


def _put(path, headers, **body):
    return client.put(f"{API}{path}", headers=headers, json={
        "disabled_tools": [], "knowledge_base_enabled": True, "uploaded_documents_enabled": True, **body})


# --------------------------------------------------------------------------- API et droits

@requires_db
def test_config_lists_tools_and_the_schools_the_user_may_see(agent_settings):
    admin = client.get(API, headers=ADMIN)
    assert admin.status_code == 200, admin.text
    body = admin.json()
    tools = {tool["name"]: tool for tool in body["tools"]}
    assert tools["frais_scolarite"]["school_scoped"] and tools["frais_scolarite"]["enabled"]
    assert not tools["relais_humain"]["school_scoped"]
    assert {school["school"] for school in body["schools"]} >= {"IIT", "ISB", "2I2S", "ISA"}
    assert body["global_settings"]["school"] is None

    manager = client.get(API, headers=IIT).json()
    assert [school["school"] for school in manager["schools"]] == ["IIT"]
    assert client.get(API, headers=DIRECTION).status_code == 200
    assert client.get(API, headers=CANDIDATE).status_code == 403


@requires_db
def test_only_the_admin_changes_the_global_settings(agent_settings):
    assert _put("/global", IIT, disabled_tools=["relais_humain"]).status_code == 403
    done = _put("/global", ADMIN, disabled_tools=["relais_humain"], uploaded_documents_enabled=False)
    assert done.status_code == 200, done.text
    tools = {tool["name"]: tool for tool in done.json()["tools"]}
    assert not tools["relais_humain"]["enabled"]
    assert done.json()["global_settings"]["uploaded_documents_enabled"] is False
    with get_dict_connection() as conn:
        assert conn.execute("SELECT 1 FROM audit_log WHERE action = 'agent_config.update' "
                            "ORDER BY id DESC LIMIT 1").fetchone()


@requires_db
def test_a_manager_sets_only_program_tools_of_their_own_school(agent_settings):
    assert _put("/schools/ISB", IIT, disabled_tools=["frais_scolarite"]).status_code == 403
    assert _put("/schools/IIT", IIT, disabled_tools=["relais_humain"]).status_code == 422  # outil global
    assert _put("/schools/IIT", IIT, disabled_tools=["outil_inconnu"]).status_code == 422
    assert _put("/schools/XYZ", ADMIN).status_code == 404

    done = _put("/schools/IIT", IIT, disabled_tools=["frais_scolarite"], knowledge_base_enabled=False)
    assert done.status_code == 200, done.text
    fees = next(tool for tool in done.json()["tools"] if tool["name"] == "frais_scolarite")
    assert fees["enabled"] and fees["disabled_for_schools"] == ["IIT"]

    with get_dict_connection() as conn:
        policy = agent_config_service.load_policy(conn)
    assert not policy.tool_allowed("frais_scolarite", {"IIT"})
    assert policy.tool_allowed("frais_scolarite", {"ISB"})
    assert policy.tool_allowed("conditions_admission", {"IIT"})


# --------------------------------------------------------------------------- sources

@requires_db
def test_sources_show_their_effective_state(agent_settings):
    before = client.get(f"{API}/sources", headers=IIT)
    assert before.status_code == 200, before.text
    files = [source for source in before.json() if source["kind"] == "knowledge_base"]
    if not files:
        pytest.skip("Index RAG vide : lancer l'ingestion du dossier.")
    assert {source["school"] for source in files} == {"IIT"}  # un responsable ne voit que son école
    assert all(source["allowed"] for source in files)

    _put("/schools/IIT", IIT, knowledge_base_enabled=False)
    after = [s for s in client.get(f"{API}/sources", headers=IIT).json() if s["kind"] == "knowledge_base"]
    assert not any(source["allowed"] for source in after)
    assert after[0]["reason"] == "Fiches officielles du dossier désactivées pour IIT."


@requires_db
def test_a_document_can_be_removed_from_the_agent_by_its_school_only(agent_settings, make_account):
    owner = make_account("iit_manager", "IIT")
    document_id = uuid.uuid4()
    with get_dict_connection() as conn:
        school = conn.execute("SELECT id FROM institution WHERE code = 'IIT'").fetchone()["id"]
        conn.execute(
            """INSERT INTO document_source (id, institution_id, title, doc_type, original_filename, status,
                                            created_by_id)
               VALUES (%s, %s, 'Guide test agent', 'other', 'guide-test-agent.pdf', 'draft', %s)""",
            (document_id, school, owner.id))
    try:
        assert client.put(f"{API}/sources/documents/{document_id}", headers=ISB,
                          json={"agent_enabled": False}).status_code == 403
        done = client.put(f"{API}/sources/documents/{document_id}", headers=IIT, json={"agent_enabled": False})
        assert done.status_code == 200, done.text
        assert done.json()["agent_enabled"] is False and done.json()["allowed"] is False
        assert done.json()["reason"] == "Document non publié (statut : draft)."
        missing = client.put(f"{API}/sources/documents/{uuid.uuid4()}", headers=IIT, json={"agent_enabled": True})
        assert missing.status_code == 404
    finally:
        with get_dict_connection() as conn:  # audit_log est append-only : ses lignes restent
            conn.execute("DELETE FROM document_source WHERE id = %s", (document_id,))


@requires_db
def test_search_skips_the_passages_of_a_disabled_school(agent_settings):
    settings = get_settings()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT embedding::text FROM rag_chunks WHERE document_id IS NULL AND source_path LIKE %s "
            "AND embedding_model = %s LIMIT 1", ("%iit-genie-civil%", settings.rag_embedding_model)).fetchone()
        if row is None:
            pytest.skip("Index RAG vide : lancer l'ingestion du dossier.")
        vector = json.loads(row[0])

        def schools_found():
            hits = rag_service._candidates(conn, vector, 40, -1, settings)
            return {hit.source_path.rsplit("/", 1)[-1].split("-", 1)[0] for hit in hits}

        assert "iit" in schools_found()
        _put("/schools/IIT", IIT, knowledge_base_enabled=False)
        assert "iit" not in schools_found()
        _put("/global", ADMIN, knowledge_base_enabled=False)
        assert schools_found() == set()


# --------------------------------------------------------------------------- outils

@requires_db
def test_disabled_program_tool_is_not_used_for_that_school(agent_settings, guest: GuestContext, monkeypatch):
    calls = []

    async def no_sources(_query, *, settings):
        return []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return "Contactez l'école."

    monkeypatch.setattr(chat_service, "retrieve", no_sources)
    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)
    _put("/schools/IIT", IIT, disabled_tools=["frais_scolarite"])

    body = client.post("/api/v1/chat/message", headers=guest.headers,
                       json={"message": "Quels sont les frais du génie informatique à l'IIT ?"}).json()
    assert body["tools_used"] == []
    assert "turned off the assistant service" in calls[-1][0]["content"]
    with get_dict_connection() as conn:
        run = conn.execute(
            "SELECT r.status, r.error FROM agent_run r JOIN conversation c ON c.id = r.conversation_id "
            "WHERE c.guest_session_id = %s ORDER BY r.created_at DESC LIMIT 1", (guest.session_id,)).fetchone()
    assert run["status"] == "denied" and "désactivé" in run["error"]

    # Les autres écoles gardent l'outil.
    body = client.post("/api/v1/chat/message", headers=guest.headers,
                       json={"message": "Quels sont les frais du MBA de l'ISB ?"}).json()
    assert body["tools_used"] == ["frais_scolarite"]


def test_the_llm_selector_never_sees_or_uses_a_disabled_tool(monkeypatch):
    prompts = []

    async def choose_disabled(messages, **_kwargs):
        prompts.append(messages[0]["content"])
        return '{"tool": "relais_humain"}'

    monkeypatch.setattr(llm_service, "generate_reply", choose_disabled)
    call = asyncio.run(real_select_with_llm("Je veux parler à quelqu'un", [], settings=Settings(),
                                            excluded=frozenset({"relais_humain"})))
    assert call is None
    assert "- relais_humain" not in prompts[0]
    assert "- frais_scolarite" in prompts[0]
    assert tool_selection.parse_selection('{"tool": "relais_humain"}', []) is not None  # sans configuration
