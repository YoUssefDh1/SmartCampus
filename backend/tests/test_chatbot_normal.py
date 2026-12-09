"""Tests "normaux" (hors RAG) du chatbot SmartCampus (SA-25, SA-26, SA-30).

Ces tests couvrent le comportement du chatbot sans dépendre du pipeline RAG :
- détection de langue (français, arabe tunisien, Arabizi, anglais, mixte, inconnu),
- extraction de profil (niveau d'études, centres d'intérêt, institutions cibles),
- salutations et questions hors champ,
- gestion des erreurs (message vide, non authentifié, indisponibilité du service),
- réponses multilingues,
- rappel de l'historique de conversation (sans recherche documentaire),
- nettoyage de la réponse (URLs inventées, métadonnées de sources).

Ils s'exécutent sans backend ni Ollama (mocks sur generate_reply / retrieve).
Lancer depuis `backend/` avec le venv activé :
    pytest tests/test_chatbot_normal.py -q
"""

import asyncio
from contextlib import nullcontext
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.agents.language import detect_language
from app.agents.profile import extract_profile_signals
from app.core.config import Settings
from app.main import app
from app.schemas.chat import ChatRequest
from app.services import chat_service
from app.services.rag_service import RetrievedChunk
from tests.conftest import GuestContext, requires_db


client = TestClient(app, raise_server_exceptions=False)


# --------------------------------------------------------------------------- détection de langue

def test_detect_french():
    assert detect_language("Bonjour, quelles sont les formations ?").language == "fr"
    assert detect_language("Je veux étudier l'informatique à l'IIT.").language == "fr"
    assert detect_language("Combien coûtent les études ?").language == "fr"


def test_detect_arabizi_pure():
    """Arabizi pur (mots tunisiens sans marqueurs français) => arabizi."""
    assert detect_language("9adech yetkallef el master finance?").language == "arabizi"
    assert detect_language("n7eb nod5ol l iit bch na9ra").language == "arabizi"


def test_detect_arabizi_mixed_with_french_is_mixed():
    """Arabizi + marqueurs français => mixed (les deux sont détectés)."""
    assert detect_language("chneya les conditions bech nod5ol l genie informatique?").language == "mixed"


def test_detect_tunisian_arabic_script():
    detection = detect_language("شنوة شروط القبول في IIT؟")
    assert detection.language == "tn-arabic"


def test_detect_english():
    assert detect_language("What are the admission requirements?").language == "en"
    assert detect_language("How much does the MBA cost?").language == "en"


def test_detect_mixed_french_arabic():
    detection = detect_language("Quelles sont les condiciones؟")
    assert detection.language == "mixed"


def test_detect_unknown_for_gibberish():
    assert detect_language("asdf qwerty zxcv").language == "unknown"


def test_detect_unknown_confidence_zero():
    detection = detect_language("asdf qwerty")
    assert detection.confidence == 0.0


# --------------------------------------------------------------------------- extraction de profil

def test_extract_profile_baccalaureat_informatique_iit():
    signals = extract_profile_signals("Bonjour, je prépare mon bac et je vise l'informatique à l'IIT")
    assert signals["education_level"] == "Baccalauréat"
    assert "Informatique" in signals["interests"]
    assert "IIT" in signals["target_institutions"]


def test_extract_profile_licence_gestion_isb():
    signals = extract_profile_signals("Je fais une licence en gestion et management à l'ISB")
    assert signals["education_level"] == "Licence"
    assert "Gestion" in signals["interests"]
    assert "ISB" in signals["target_institutions"]


def test_extract_profile_master_comptabilite():
    signals = extract_profile_signals("Master en comptabilité et finance")
    assert signals["education_level"] == "Master"
    assert "Gestion" in signals["interests"]


def test_extract_profile_cycle_ingenieur():
    signals = extract_profile_signals("Je suis en prépa, je veux faire le cycle ingénieur")
    assert signals["education_level"] == "Cycle Ingénieur"


def test_extract_profile_genie_civil():
    signals = extract_profile_signals("Études en génie civil et BTP")
    assert "Génie Civil" in signals["interests"]


def test_extract_profile_sciences_infirmieres_2i2s():
    signals = extract_profile_signals("Je voudrais devenir infirmière, la licence du 2I2S m'intéresse")
    assert "Santé" in signals["interests"]
    assert "2I2S" in signals["target_institutions"]


def test_extract_profile_architecture_isa():
    signals = extract_profile_signals("I want to study architecture at the International School of Architecture")
    assert "Architecture" in signals["interests"]
    assert "ISA" in signals["target_institutions"]


def test_extract_profile_empty():
    signals = extract_profile_signals("Bonjour")
    assert signals == {"interests": [], "target_institutions": []}


# --------------------------------------------------------------------------- tests API chat (mocks sur le LLM)

@requires_db
def test_chat_creates_session_and_returns_reply(guest: GuestContext, monkeypatch):
    calls = []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return "Bonjour ! Comment puis-je vous aider ?"

    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)

    response = client.post(
        "/api/v1/chat/message",
        json={"message": "Bonjour"},
        headers=guest.headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["reply"] == "Bonjour ! Comment puis-je vous aider ?"
    assert body["session_id"]
    assert body["language"] == "fr"
    assert body["sources"] == []
    assert calls[0][0]["role"] == "system"
    assert "Do not invent official admission rules" in calls[0][0]["content"]


@requires_db
def test_chat_carries_conversation_history(guest: GuestContext, monkeypatch):
    calls = []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return f"Réponse {len(calls)}"

    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)

    first = client.post(
        "/api/v1/chat/message", json={"message": "Bonjour"}, headers=guest.headers
    )
    assert first.status_code == 200
    session_id = first.json()["session_id"]

    second = client.post(
        "/api/v1/chat/message",
        json={"session_id": session_id, "message": "Je veux étudier l'informatique"},
        headers=guest.headers,
    )
    assert second.status_code == 200
    assert second.json()["session_id"] == session_id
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
def test_chat_rejects_blank_message(guest: GuestContext):
    response = client.post(
        "/api/v1/chat/message", json={"message": "   "}, headers=guest.headers
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@requires_db
def test_chat_returns_service_unavailable_when_llm_down(guest: GuestContext, monkeypatch):
    from app.core.errors import AIUnavailableError

    async def unavailable(_messages):
        raise AIUnavailableError("Ollama indisponible.")

    monkeypatch.setattr(chat_service, "generate_reply", unavailable)
    response = client.post(
        "/api/v1/chat/message", json={"message": "Bonjour"}, headers=guest.headers
    )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AI_UNAVAILABLE"


@requires_db
def test_chat_unknown_language_asks_clarification_in_french(guest: GuestContext, monkeypatch):
    calls = []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return "Pouvez-vous préciser votre question ?"

    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)
    response = client.post(
        "/api/v1/chat/message",
        json={"message": "asdf qwerty zxcv"},
        headers=guest.headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["language"] == "unknown"
    system_prompt = calls[-1][0]["content"]
    assert "Work out what they want" in system_prompt
    assert "rephrase in French" not in system_prompt


@requires_db
def test_chat_extracts_profile_draft_from_message(guest: GuestContext, monkeypatch):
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


# --------------------------------------------------------------------------- rappel d'historique (sans RAG)

def _configure_chat_no_rag(monkeypatch, history, language="fr"):
    """Configure les mocks pour un test de chat sans RAG (retrieve désactivé)."""
    model_calls = []

    async def fake_generate_reply(messages):
        model_calls.append(messages)
        return "Réponse test."

    monkeypatch.setattr(chat_service, "get_settings", lambda: Settings(rag_enabled=False))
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
    monkeypatch.setattr(chat_service, "retrieve", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)
    return model_calls


def test_history_recall_returns_previous_answer_without_llm(monkeypatch):
    """Une question de rappel d'historique ne fait pas appel au LLM ni au RAG."""
    message = "Quel était le deuxième parcours que tu as cité ?"
    history = [
        {"role": "user", "content": "Quels sont les parcours de spécialisation ?"},
        {
            "role": "assistant",
            "content": (
                "1. Génie Logiciel et Informatique Décisionnelle (GLID)\n"
                "2. Science des Données et Intelligence Artificielle (SDIA)\n"
                "3. Administration Réseaux et Sécurité Informatique (ARSI)"
            ),
        },
        {"role": "user", "content": message},
    ]
    model_calls = _configure_chat_no_rag(monkeypatch, history)

    response = asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert model_calls == []
    assert response.sources == []
    assert response.reply == (
        "Le deuxième parcours que j'ai cité était : "
        "Science des Données et Intelligence Artificielle (SDIA)"
    )


def test_history_recall_cites_previous_source_without_llm(monkeypatch):
    """Rappel de source citée précédemment : pas d'appel LLM, pas de RAG."""
    message = "Quel document as-tu cité comme source dans ta réponse précédente ?"
    history = [
        {
            "role": "assistant",
            "content": "J'ai cité la source [3].",
            "sources": [
                {"source_id": f"source-{i}", "title": t, "origin": f"doc-{i}.md", "page": None}
                for i, t in enumerate(("Brochure", "Admission", "Plan d'études - Génie Informatique"), start=1)
            ],
        },
        {"role": "user", "content": message},
    ]
    model_calls = _configure_chat_no_rag(monkeypatch, history)

    response = asyncio.run(chat_service.send_message(ChatRequest(message=message), "guest-id"))

    assert model_calls == []
    assert response.sources == []
    assert response.reply == (
        "Dans ma réponse précédente, j'ai cité : "
        "[3] Plan d'études - Génie Informatique."
    )


def test_factual_followup_without_retrieved_sources_still_calls_llm(monkeypatch):
    """Question factuelle sans source récupérée : le LLM est appelé, pas de sources."""
    calls = []

    async def fake_generate_reply(messages):
        calls.append(messages)
        return "Je n'ai pas trouvé de source officielle pour confirmer."

    monkeypatch.setattr(chat_service, "get_settings", lambda: Settings(rag_enabled=True))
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
        lambda *_args: ([], {}),
    )
    async def fake_retrieve(_queries, *, settings):
        return []
    monkeypatch.setattr(chat_service, "retrieve", fake_retrieve)
    monkeypatch.setattr(chat_service, "generate_reply", fake_generate_reply)

    response = asyncio.run(
        chat_service.send_message(ChatRequest(message="Quelle est la date d'admission ?"), "guest-id")
    )

    assert len(calls) == 1
    assert response.sources == []
    assert "No relevant official-document excerpts" in calls[0][0]["content"]


# --------------------------------------------------------------------------- nettoyage de la réponse (_clean_reply)

def test_clean_reply_removes_source_metadata_lines():
    reply = (
        "Les frais sont de 778 DT [1].\n"
        "\n"
        "[1] Source : Admission — Génie Informatique (IIT) ; file : a.md ; page : n/a\n"
        "Consultez https://iit.tn/frais/ pour plus d'infos.\n"
    )
    sources = [RetrievedChunk("s", "t", "o.md", None, "Formulaire : https://isb.tn/candidature", 0.8)]

    cleaned = chat_service._clean_reply(reply, sources)
    assert "[1] Source :" not in cleaned
    assert "file : a.md" not in cleaned
    assert "Les frais sont de 778 DT [1]." in cleaned


def test_clean_reply_removes_invented_urls():
    reply = ("Les frais sont de 778 DT [1].\n"
             "Le formulaire est sur https://invented-site.example.com/candidature.\n"
             "Merci pour votre compréhension.")
    sources = [RetrievedChunk("s", "t", "o.md", None, "Les frais sont de 778 DT.", 0.8)]

    cleaned = chat_service._clean_reply(reply, sources)
    assert "invented-site" not in cleaned
    assert "Les frais sont de 778 DT [1]." in cleaned
    assert "Merci pour votre compréhension." in cleaned


def test_clean_reply_keeps_url_present_in_sources():
    reply = "Consultez https://isb.tn/candidature pour le formulaire."
    sources = [RetrievedChunk("s", "t", "o.md", None, "https://isb.tn/candidature", 0.8)]

    cleaned = chat_service._clean_reply(reply, sources)
    assert "https://isb.tn/candidature" in cleaned


def test_clean_reply_returns_original_if_cleaning_empties_it():
    reply = "https://iit.tn/"
    assert chat_service._clean_reply(reply, []) == reply


# --------------------------------------------------------------------------- tests de directives de langue (sans appel LLM)

def test_french_language_directive():
    from app.agents.language import LanguageDetection
    from app.services import chat_service

    detection = LanguageDetection("fr", 0.85)
    directive = chat_service._language_directive(detection, reply_in_dialect=False)
    assert "Reply in French." in directive


def test_english_language_directive():
    from app.agents.language import LanguageDetection
    from app.services import chat_service

    detection = LanguageDetection("en", 0.85)
    directive = chat_service._language_directive(detection, reply_in_dialect=False)
    assert "Reply in English" in directive


def test_arabizi_replies_in_french_by_default():
    from app.agents.language import LanguageDetection
    from app.services import chat_service

    detection = LanguageDetection("arabizi", 0.85)
    directive = chat_service._language_directive(detection, reply_in_dialect=False)
    assert "reply in clear, simple French" in directive
    assert "Arabizi" not in directive or "Do not try to write" in directive


def test_unknown_language_directive():
    from app.agents.language import LanguageDetection
    from app.services import chat_service

    detection = LanguageDetection("unknown", 0.0)
    directive = chat_service._language_directive(detection, reply_in_dialect=False)
    assert "not identified with confidence" in directive


# --------------------------------------------------------------------------- profil : aucun signal ne doit jamais être affiché

def test_profile_directive_never_quoted_in_reply(monkeypatch):
    """Le profile_draft est du contexte interne : jamais affiqué à l'utilisateur."""
    from app.services import chat_service

    directive = chat_service._profile_directive(
        {"education_level": "Baccalauréat", "interests": ["Informatique"], "target_institutions": ["IIT"]}
    )
    assert "<profile_draft>" in directive
    assert "never quote or display it" in directive


def test_strip_prompt_leak_hides_a_stored_profile_block_from_the_history():
    stored = ("Voici les frais du cycle ingénieur.\n"
              "<profile_draft>{\"interest\": \"informatique\"}</profile_draft>\n"
              "Visitor profile extracted so far: internal context.")
    assert chat_service.strip_prompt_leak(stored) == "Voici les frais du cycle ingénieur."
