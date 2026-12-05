import asyncio
from contextlib import nullcontext

from app.core.config import Settings
from app.schemas.chat import ChatRequest
from app.services import chat_service
from app.services.rag_service import RetrievedChunk


def _configure_chat(monkeypatch, history, settings=None):
    retrieval_queries = []
    model_calls = []
    settings = settings or Settings(rag_enabled=True)

    async def fake_retrieve(query, *, settings):
        retrieval_queries.append(query)
        return [
            RetrievedChunk(
                source_id="source-1",
                title="Plan d'études - Génie Informatique",
                origin="iit-genie-informatique-curriculum.md",
                page=None,
                content="GLID, SDIA et ARSI.",
                similarity=0.82,
            )
        ]

    async def fake_generate_reply(messages):
        model_calls.append(messages)
        return "Réponse test."

    monkeypatch.setattr(chat_service, "get_settings", lambda: settings)
    monkeypatch.setattr(chat_service, "get_dict_connection", lambda: nullcontext(object()))
    monkeypatch.setattr(chat_service, "check_guest_message_allowed", lambda *_args: None)
    monkeypatch.setattr(
        chat_service.memory_service,
        "get_or_create_conversation",
        lambda *_args, **_kwargs: {"id": "conversation-id"},
    )
    monkeypatch.setattr(chat_service.memory_service, "save_message", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        chat_service.memory_service,
        "update_profile_draft",
        lambda *_args: {},
    )
    monkeypatch.setattr(
        chat_service.memory_service,
        "get_recent_context",
        lambda *_args: (history, {}),
    )
    monkeypatch.setattr(chat_service, "retrieve", fake_retrieve)
    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)
    return retrieval_queries, model_calls


def test_history_recall_skips_retrieval_and_keeps_conversation(monkeypatch):
    message = "Quel était le deuxième parcours que tu as cité ?"
    history = [
        {"role": "user", "content": "Quels sont les parcours de spécialisation ?"},
        {
            "role": "assistant",
            "content": (
                "1. Génie Logiciel et Informatique Décisionnelle (GLID)\n"
                "2. Science des Données et Intelligence Artificielle (SDIA)\n"
                "3. Administration Réseaux et Sécurité Informatique (ARSI)\n"
                "Source [1] : Plan d'études."
            ),
            "sources": [
                {
                    "source_id": "source-1",
                    "title": "Plan d'études - Génie Informatique",
                    "origin": "iit-genie-informatique-curriculum.md",
                    "page": None,
                }
            ],
        },
        {"role": "user", "content": message},
    ]
    retrieval_queries, model_calls = _configure_chat(monkeypatch, history)

    response = asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert retrieval_queries == []
    assert response.sources == []
    assert response.reply == (
        "Le deuxième parcours que j'ai cité était : "
        "Science des Données et Intelligence Artificielle (SDIA)"
    )
    assert model_calls == []


def test_history_citation_recall_skips_retrieval(monkeypatch):
    message = "Quel document as-tu cité comme source dans ta réponse précédente ?"
    history = [
        {
            "role": "assistant",
            "content": "J'ai cité la source [3].",
            "sources": [
                {
                    "source_id": f"source-{index}",
                    "title": title,
                    "origin": f"document-{index}.md",
                    "page": None,
                }
                for index, title in enumerate(
                    ("Brochure", "Admission", "Plan d'études - Génie Informatique"),
                    start=1,
                )
            ],
        },
        {"role": "user", "content": message},
    ]
    retrieval_queries, model_calls = _configure_chat(monkeypatch, history)

    response = asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert retrieval_queries == []
    assert response.sources == []
    assert response.reply == (
        "Dans ma réponse précédente, j'ai cité : "
        "[3] Plan d'études - Génie Informatique."
    )
    assert model_calls == []


def test_first_answer_citation_recall_does_not_expose_metadata(monkeypatch):
    message = "Quel document as-tu cité dans ta première réponse ?"
    history = [
        {
            "role": "assistant",
            "content": "Les parcours sont GLID, SDIA et ARSI. Source [3].",
            "sources": [
                {"title": "Brochure", "origin": "brochure.md"},
                {"title": "Admission", "origin": "admission.md"},
                {
                    "title": "Plan d'études - Génie Informatique",
                    "origin": "curriculum.md",
                },
            ],
        },
        {"role": "user", "content": "Quel était le deuxième parcours ?"},
        {"role": "assistant", "content": "Le deuxième était SDIA.", "sources": []},
        {"role": "user", "content": message},
    ]
    retrieval_queries, model_calls = _configure_chat(monkeypatch, history)

    response = asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert retrieval_queries == []
    assert response.reply == (
        "Dans ma première réponse, j'ai cité : "
        "[3] Plan d'études - Génie Informatique."
    )
    assert "Internal metadata" not in response.reply
    assert model_calls == []


def test_factual_followup_still_uses_retrieval(monkeypatch):
    message = "Parmi ces parcours, lequel concerne l'intelligence artificielle ?"
    history = [
        {"role": "assistant", "content": "Les parcours sont GLID, SDIA et ARSI."},
        {"role": "user", "content": message},
    ]
    retrieval_queries, _ = _configure_chat(monkeypatch, history)

    response = asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert retrieval_queries == [message]
    assert len(response.sources) == 1


def test_new_ordinal_question_is_not_treated_as_history_recall(monkeypatch):
    message = "Quel est le deuxième parcours disponible dans ce programme ?"
    history = [
        {"role": "assistant", "content": "1. GLID\n2. SDIA\n3. ARSI"},
        {"role": "user", "content": message},
    ]
    retrieval_queries, model_calls = _configure_chat(monkeypatch, history)

    response = asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert retrieval_queries == [message]
    assert len(model_calls) == 1
    assert len(response.sources) == 1


def _record_rewrites(monkeypatch, rewritten):
    rewrite_calls = []

    async def fake_rewrite(message, history, *, settings):
        rewrite_calls.append((message, history))
        return rewritten

    monkeypatch.setattr(chat_service, "rewrite_search_query", fake_rewrite)
    return rewrite_calls


def test_arabizi_question_is_searched_with_french_rewrite(monkeypatch):
    message = "chneya les conditions bech nod5ol l genie informatique?"
    rewritten = "Quelles sont les conditions d'admission en génie informatique ?"
    retrieval_queries, model_calls = _configure_chat(
        monkeypatch, [{"role": "user", "content": message}]
    )
    rewrite_calls = _record_rewrites(monkeypatch, rewritten)

    response = asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert rewrite_calls == [(message, [])]
    assert retrieval_queries == [[message, rewritten]]
    assert len(response.sources) == 1
    system_prompt = model_calls[0][0]["content"]
    assert f"<interpreted_request>{rewritten}</interpreted_request>" in system_prompt
    assert "reply in clear, simple French" in system_prompt
    assert model_calls[0][-1] == {"role": "user", "content": message}


def test_followup_rewrite_receives_previous_turns(monkeypatch):
    message = "w el frais mte3ha?"
    history = [
        {"role": "user", "content": "Parle-moi du génie civil à l'IIT"},
        {"role": "assistant", "content": "Le génie civil forme des ingénieurs..."},
        {"role": "user", "content": message},
    ]
    retrieval_queries, _ = _configure_chat(monkeypatch, history)
    rewrite_calls = _record_rewrites(
        monkeypatch, "Quels sont les frais de scolarité du génie civil à l'IIT ?"
    )

    asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert rewrite_calls == [(message, history[:-1])]
    assert retrieval_queries[0][0] == message


def test_standalone_french_question_skips_rewrite(monkeypatch):
    message = "Quelles sont les conditions d'admission en génie civil ?"
    retrieval_queries, model_calls = _configure_chat(
        monkeypatch, [{"role": "user", "content": message}]
    )
    rewrite_calls = _record_rewrites(monkeypatch, "ne doit pas servir")

    asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert rewrite_calls == []
    assert retrieval_queries == [message]
    assert "<interpreted_request>" not in model_calls[0][0]["content"]
    assert "Reply in French." in model_calls[0][0]["content"]


def test_failed_rewrite_falls_back_to_original_message(monkeypatch):
    message = "9adech yetkallef el master finance?"
    retrieval_queries, model_calls = _configure_chat(
        monkeypatch, [{"role": "user", "content": message}]
    )
    _record_rewrites(monkeypatch, None)

    asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert retrieval_queries == [message]
    assert "<interpreted_request>" not in model_calls[0][0]["content"]


def test_rewrite_can_be_disabled(monkeypatch):
    message = "chneya el master eli fel ISB?"
    retrieval_queries, _ = _configure_chat(
        monkeypatch,
        [{"role": "user", "content": message}],
        settings=Settings(rag_enabled=True, rag_query_rewrite=False),
    )
    rewrite_calls = _record_rewrites(monkeypatch, "ne doit pas servir")

    asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert rewrite_calls == []
    assert retrieval_queries == [message]


def test_english_question_gets_english_instruction_last(monkeypatch):
    message = "What languages do I need for the ISB MBA?"
    history = [
        {"role": "user", "content": "Quels sont les débouchés de la licence Big Data ?"},
        {"role": "assistant", "content": "Les débouchés sont Data Scientist, Data Analyst..."},
        {"role": "user", "content": message},
    ]
    _, model_calls = _configure_chat(monkeypatch, history)

    response = asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    system_prompt = model_calls[0][0]["content"]
    assert response.language == "en"
    assert system_prompt.rstrip().endswith(
        "translate the facts, keep program names as written in the sources."
    )
    assert system_prompt.index("<retrieved_sources>") < system_prompt.index("Reply in English")


def test_tunisian_arabic_reply_language_follows_setting(monkeypatch):
    message = "شنوة شروط القبول في IIT؟"
    for reply_in_dialect, expected in (
        (False, "reply in clear, simple French"),
        (True, "Reply in the same language and script as the student"),
    ):
        _, model_calls = _configure_chat(
            monkeypatch,
            [{"role": "user", "content": message}],
            settings=Settings(rag_enabled=True, llm_reply_in_dialect=reply_in_dialect),
        )
        asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))
        assert expected in model_calls[0][0]["content"]


def _source(content):
    return RetrievedChunk(
        source_id="s", title="t", origin="o.md", page=None, content=content, similarity=0.8
    )


def test_clean_reply_drops_invented_urls_and_source_metadata():
    reply = (
        "Les frais sont de 778 DT [1].\n"
        "\n"
        "[1] Source : Admission — Génie Informatique (IIT) ; file : a.md ; page : n/a\n"
        "Consultez https://iit.tn/frais/ pour plus d'informations.\n"
        "Le formulaire est sur https://isb.tn/candidature.\n"
    )
    sources = [_source("Formulaire : https://isb.tn/candidature")]

    assert chat_service._clean_reply(reply, sources) == (
        "Les frais sont de 778 DT [1].\n\nLe formulaire est sur https://isb.tn/candidature."
    )


def test_clean_reply_keeps_reply_it_would_empty():
    reply = "https://iit.tn/"

    assert chat_service._clean_reply(reply, []) == reply
