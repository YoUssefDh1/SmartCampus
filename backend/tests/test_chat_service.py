from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import AIUnavailableError
from app.main import app
from app.services import chat_service
from app.services.rag_service import RetrievedChunk
from tests.conftest import GuestContext, requires_db


client = TestClient(app, raise_server_exceptions=False)


@requires_db
def test_chat_creates_session_and_carries_history(guest: GuestContext, monkeypatch):
    calls = []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return f"Réponse {len(calls)}"

    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)

    first = client.post("/api/v1/chat/message", json={"message": "Bonjour"}, headers=guest.headers)
    assert first.status_code == 200, first.text
    first_body = first.json()
    assert first_body["reply"] == "Réponse 1"
    assert first_body["session_id"]
    assert first_body["sources"] == []
    assert calls[0][0]["role"] == "system"
    assert "Do not invent official admission rules" in calls[0][0]["content"]
    assert first_body["language"] == "fr"

    second = client.post(
        "/api/v1/chat/message",
        json={"session_id": first_body["session_id"], "message": "Je veux étudier l'informatique"},
        headers=guest.headers,
    )
    assert second.status_code == 200, second.text
    assert second.json()["session_id"] == first_body["session_id"]
    assert calls[1][-3:] == [
        {"role": "user", "content": "Bonjour"},
        {"role": "assistant", "content": "Réponse 1"},
        {"role": "user", "content": "Je veux étudier l'informatique"},
    ]


@requires_db
def test_chat_requires_guest_token():
    response = client.post("/api/v1/chat/message", json={"message": "Bonjour"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


@requires_db
def test_chat_rejects_blank_messages(guest: GuestContext):
    response = client.post("/api/v1/chat/message", json={"message": "   "}, headers=guest.headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@requires_db
def test_chat_returns_service_unavailable_error(guest: GuestContext, monkeypatch):
    async def unavailable(_messages):
        raise AIUnavailableError("Ollama indisponible.")

    monkeypatch.setattr(chat_service, "generate_reply", unavailable)
    response = client.post("/api/v1/chat/message", json={"message": "Bonjour"}, headers=guest.headers)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AI_UNAVAILABLE"


@requires_db
def test_chat_tries_to_understand_unrecognized_language(guest: GuestContext, monkeypatch):
    calls = []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return "Pouvez-vous préciser votre question ?"

    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)
    response = client.post("/api/v1/chat/message", json={"message": "asdf qwerty"},
                           headers=guest.headers)

    assert response.status_code == 200, response.text
    assert response.json()["language"] == "unknown"
    system_prompt = calls[-1][0]["content"]
    assert "Work out what they want" in system_prompt
    assert "rephrase in French" not in system_prompt


@requires_db
def test_chat_extracts_profile_draft(guest: GuestContext, monkeypatch):
    async def fake_generate_reply(_messages):
        return "Très bon choix."

    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)

    response = client.post(
        "/api/v1/chat/message",
        json={"message": "Bonjour, je prépare mon bac et je vise l'informatique à l'IIT"},
        headers=guest.headers,
    )
    assert response.status_code == 200, response.text
    profile = response.json()["profile_updates"]
    assert profile["detected_language"] == "fr"
    assert profile["education_level"] == "Baccalauréat"
    assert "Informatique" in profile["interests"]
    assert "IIT" in profile["target_institutions"]


@requires_db
def test_chat_uses_retrieved_context_and_returns_source(guest: GuestContext, monkeypatch):
    calls = []

    async def fake_retrieve(query, *, settings):
        assert query == "Quelles sont les conditions ?"
        assert settings.rag_enabled
        return [
            RetrievedChunk(
                source_id="source-1",
                title="Guide officiel",
                origin="guide.pdf",
                page=3,
                content="Conditions vérifiées.",
                similarity=0.82,
            )
        ]

    async def fake_generate_reply(messages):
        calls.append(messages)
        return "Selon le guide [1], voici les informations."

    monkeypatch.setattr(chat_service, "get_settings", lambda: Settings(rag_enabled=True))
    monkeypatch.setattr(chat_service, "retrieve", fake_retrieve)
    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)
    response = client.post(
        "/api/v1/chat/message",
        json={"message": "Quelles sont les conditions ?"},
        headers=guest.headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["sources"] == [{
        "source_id": "source-1",
        "title": "Guide officiel",
        "origin": "guide.pdf",
        "page": 3,
    }]
    assert "<excerpt>Conditions vérifiées.</excerpt>" in calls[0][0]["content"]


@requires_db
def test_chat_does_not_claim_official_facts_without_retrieved_sources(guest: GuestContext, monkeypatch):
    calls = []

    async def no_sources(_query, *, settings):
        assert settings.rag_enabled
        return []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return "Je n'ai pas trouvé de source officielle pour confirmer cette information."

    monkeypatch.setattr(chat_service, "get_settings", lambda: Settings(rag_enabled=True))
    monkeypatch.setattr(chat_service, "retrieve", no_sources)
    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)
    response = client.post(
        "/api/v1/chat/message",
        # Une déclaration, pas une question : elle passe par le modèle, sans fait officiel.
        json={"message": "Je voudrais connaître la date d'admission"},
        headers=guest.headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["sources"] == []
    assert "No relevant official-document excerpts were found" in calls[0][0]["content"]


def _no_sources_no_tool(monkeypatch, calls, reply="Je ne peux pas le confirmer."):
    from app.services import tool_agent_service

    async def no_sources(_query, *, settings):
        return []

    async def no_tool(**_kwargs):
        return tool_agent_service.ToolStep()

    async def fake_generate_reply(messages):
        calls.append(messages)
        return reply

    monkeypatch.setattr(chat_service, "get_settings",
                        lambda: Settings(rag_enabled=True, rag_query_rewrite=False))
    monkeypatch.setattr(chat_service, "retrieve", no_sources)
    monkeypatch.setattr(chat_service.tool_agent_service, "run_tool_step", no_tool)
    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)


@requires_db
def test_question_without_reliable_passage_gets_explicit_backend_answer(guest: GuestContext, monkeypatch):
    calls = []
    _no_sources_no_tool(monkeypatch, calls)
    response = client.post("/api/v1/chat/message",
                           json={"message": "L'IIT propose-t-il un foyer universitaire ?"},
                           headers=guest.headers)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["sources"] == []
    # Phrase fixe du Backend : le LLM n'est pas appelé, il ne peut rien inventer.
    assert body["reply"] == chat_service.no_source_sentence("fr")
    assert calls == []


@requires_db
def test_explicit_no_source_answer_follows_english(guest: GuestContext, monkeypatch):
    calls = []
    _no_sources_no_tool(monkeypatch, calls)
    response = client.post("/api/v1/chat/message",
                           json={"message": "Is there a gym on the IIT campus?"},
                           headers=guest.headers)

    assert response.status_code == 200, response.text
    assert response.json()["reply"] == chat_service.no_source_sentence("en")
    assert calls == []


@requires_db
def test_greeting_or_statement_without_sources_still_goes_to_the_model(guest: GuestContext, monkeypatch):
    calls = []
    _no_sources_no_tool(monkeypatch, calls, reply="Bonjour ! Comment puis-je vous aider ?")
    for message in ("Bonjour, merci", "J'ai eu 15 de moyenne au bac cette année"):
        response = client.post("/api/v1/chat/message", json={"message": message},
                               headers=guest.headers)
        assert response.status_code == 200, response.text
        assert response.json()["reply"] == "Bonjour ! Comment puis-je vous aider ?"
    assert len(calls) == 2
    assert "No relevant official-document excerpts were found" in calls[0][0]["content"]


@requires_db
def test_tool_directive_without_sources_still_goes_to_the_model(guest: GuestContext, monkeypatch):
    """Permission refusée, programme à préciser… : la consigne de l'outil demande le LLM."""
    from app.services import tool_agent_service

    calls = []
    _no_sources_no_tool(monkeypatch, calls, reply="Pour quel programme ?")

    async def directive_only(**_kwargs):
        return tool_agent_service.ToolStep(directive="\nAsk which program the student means.")

    monkeypatch.setattr(chat_service.tool_agent_service, "run_tool_step", directive_only)
    response = client.post("/api/v1/chat/message", json={"message": "Combien coûte la formation ?"},
                           headers=guest.headers)

    assert response.status_code == 200, response.text
    assert response.json()["reply"] == "Pour quel programme ?"
    assert "Ask which program the student means." in calls[0][0]["content"]


@requires_db
def test_wording_hint_alone_does_not_hide_the_missing_information(guest: GuestContext, monkeypatch):
    """« Combien coûte un loyer à Sfax ? », « Combien coûte la formation ? » : la règle des frais
    conseille de demander le programme, mais aucun passage n'est fiable. La réponse dit
    « non trouvé » et invite à préciser la formation, sans appeler le LLM."""
    from app.agents.tool_selection import CLARIFY_HINT
    from app.services import tool_agent_service

    calls = []
    _no_sources_no_tool(monkeypatch, calls)

    async def hint_only(**_kwargs):
        return tool_agent_service.ToolStep(hint=CLARIFY_HINT, program_question="Laquelle ?")

    monkeypatch.setattr(chat_service.tool_agent_service, "run_tool_step", hint_only)
    response = client.post("/api/v1/chat/message", json={"message": "Combien coûte la formation ?"},
                           headers=guest.headers)

    assert response.status_code == 200, response.text
    reply = response.json()["reply"]
    assert reply == chat_service.no_source_sentence("fr", ask_program=True)
    assert "précisez laquelle" in reply
    assert calls == []


def _chunk(origin: str, title: str) -> RetrievedChunk:
    return RetrievedChunk(source_id=origin, title=title, origin=origin, page=None,
                          content="Baccalauréat en sciences expérimentales.", similarity=0.6)


def _vague_program_question(monkeypatch, calls, sources):
    from app.agents.tool_selection import CLARIFY_HINT
    from app.services import tool_agent_service

    _no_sources_no_tool(monkeypatch, calls, reply="Réponse du modèle.")

    async def found(_query, *, settings):
        return sources

    async def clarify(**_kwargs):
        return tool_agent_service.ToolStep(hint=CLARIFY_HINT,
                                           program_question="Les conditions d'admission dépendent de la formation.")

    monkeypatch.setattr(chat_service, "retrieve", found)
    monkeypatch.setattr(chat_service.tool_agent_service, "run_tool_step", clarify)


@requires_db
def test_vague_program_question_with_only_program_pages_asks_which_program(guest: GuestContext, monkeypatch):
    """Les passages sont la fiche d'une formation prise au hasard : le Backend demande laquelle."""
    calls = []
    _vague_program_question(monkeypatch, calls, [
        _chunk("2i2s-licence-sciences-infirmieres-admission.md", "Admission — Licence Sciences Infirmieres (2I2S)"),
    ])
    response = client.post("/api/v1/chat/message", json={"message": "Quelles sont les conditions d'admission ?"},
                           headers=guest.headers)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["reply"] == "Les conditions d'admission dépendent de la formation."
    assert body["sources"] == []
    assert calls == []


@requires_db
def test_vague_program_question_answered_by_a_general_document_goes_to_the_model(guest: GuestContext,
                                                                                 monkeypatch):
    """« Les frais de l'IIT augmentent-ils ? » : les conditions générales répondent sans formation."""
    calls = []
    _vague_program_question(monkeypatch, calls, [
        _chunk("iit-frais-inscription-conditions-generales.md", "Conditions générales de frais — IIT"),
        _chunk("iit-genie-civil-admission.md", "Admission — Génie Civil (IIT)"),
    ])
    response = client.post("/api/v1/chat/message",
                           json={"message": "Les frais de l'IIT augmentent-ils chaque année ?"},
                           headers=guest.headers)

    assert response.status_code == 200, response.text
    assert response.json()["reply"] == "Réponse du modèle."
    assert len(response.json()["sources"]) == 2
    assert len(calls) == 1


def test_program_pages_are_told_apart_from_general_documents():
    from app.services.rag_service import is_program_page, program_page_name

    assert is_program_page(_chunk("iit-genie-civil-admission.md", "x"))
    assert program_page_name(_chunk("data/knowledge_base/iit-big-data-analyse-donnees-curriculum.md", "x")) \
        == "big data analyse donnees"
    assert not is_program_page(_chunk("iit-frais-inscription-conditions-generales.md", "x"))
    assert not is_program_page(_chunk("Guide officiel.pdf", "x"))


def test_program_named_only_in_the_retrieved_pages_is_not_asked_again():
    """« Big Data » n'est pas dans le catalogue : seules ses fiches le connaissent."""
    big_data = [_chunk("iit-big-data-analyse-donnees-brochure.md", "Brochure — Big Data (IIT)")]
    nursing = [_chunk("2i2s-licence-sciences-infirmieres-admission.md", "Admission — Infirmières (2I2S)")]
    unnamed = chat_service._only_unnamed_program_pages

    assert not unnamed(big_data, ["Quels métiers après la licence Big Data et Analyse de données ?", None])
    assert not unnamed(big_data, ["chnowa les conditions bech nod5ol l big data ?",
                                  "Quelles sont les conditions d'admission en big data ?"])
    assert unnamed(nursing, ["Quelles sont les conditions d'admission ?", None])
    assert not unnamed([*nursing, _chunk("Guide officiel.pdf", "Guide")],
                       ["Quelles sont les conditions d'admission ?", None])


def test_information_request_detection():
    assert chat_service._asks_for_information("Quels sont les frais du MBA ?")
    assert chat_service._asks_for_information("frais IIT ?")
    assert chat_service._asks_for_information("9adech el frais mta3 el informatique")
    assert chat_service._asks_for_information("fama foyer fel IIT")
    assert chat_service._asks_for_information("Bonjour, quels sont les frais du MBA")
    assert not chat_service._asks_for_information("Bonjour")
    assert not chat_service._asks_for_information("d'accord")
    assert not chat_service._asks_for_information("aslema ya3tik saha")
    assert not chat_service._asks_for_information("ok merci beaucoup")
    assert not chat_service._asks_for_information("Je m'appelle Sami et j'aime l'informatique")
