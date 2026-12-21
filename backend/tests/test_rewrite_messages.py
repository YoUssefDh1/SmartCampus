"""Format unique des messages de reformulation (chat = evaluation = entrainement LoRA)."""
import asyncio
import json
from pathlib import Path

import pytest

from app.agents import glossary, query_rewriter
from app.core.config import Settings
from app.core.errors import AIUnavailableError

REPO_ROOT = Path(__file__).resolve().parents[2]
TRAIN_CHAT = REPO_ROOT / "training" / "lora" / "data" / "train_chat.jsonl"
VALID_CHAT = REPO_ROOT / "training" / "lora" / "data" / "validation_chat.jsonl"


def test_messages_without_history_or_hint_are_exactly_the_documented_format():
    messages = query_rewriter.build_rewrite_messages("chneya el frais?", [])

    assert messages == [
        {"role": "system", "content": query_rewriter.REWRITE_PROMPT},
        {"role": "user", "content": "Message: chneya el frais?\nQuery:"},
    ]


def test_messages_with_history_use_student_and_assistant_labels():
    history = [
        {"role": "user", "content": "Je me renseigne sur Réseaux et Cybersécurité (IIT)."},
        {"role": "assistant", "content": "Que voulez-vous savoir ?"},
    ]

    content = query_rewriter.build_rewrite_messages("w el frais?", history)[1]["content"]

    assert content == (
        "Conversation so far:\n"
        "Student: Je me renseigne sur Réseaux et Cybersécurité (IIT).\n"
        "Assistant: Que voulez-vous savoir ?\n\n"
        "Message: w el frais?\nQuery:"
    )


def test_messages_include_the_tunisian_glossary_hint_before_the_message():
    message = "قداش المعاليم في الإجازة؟"
    hint = glossary.rewrite_hint(message)
    assert hint  # le glossaire reconnait au moins un mot

    content = query_rewriter.build_rewrite_messages(message, [])[1]["content"]

    assert content == hint + f"Message: {message}\nQuery:"


def test_rewrite_search_query_sends_exactly_build_rewrite_messages(monkeypatch):
    sent = []

    async def fake_generate_reply(messages, **kwargs):
        sent.append(messages)
        return "Quels sont les frais ?"

    monkeypatch.setattr(query_rewriter.llm_service, "generate_reply", fake_generate_reply)
    history = [{"role": "user", "content": "Parle-moi du génie civil"}]

    asyncio.run(query_rewriter.rewrite_search_query("9adech el frais?", history, settings=Settings()))

    assert sent == [query_rewriter.build_rewrite_messages("9adech el frais?", history)]


@pytest.mark.parametrize("rewrite_model", ["", "smartcampus-translator"])
def test_failure_of_the_rewrite_model_falls_back_to_the_original_message(monkeypatch, rewrite_model):
    async def failing(messages, **kwargs):
        raise AIUnavailableError("modele absent")

    monkeypatch.setattr(query_rewriter.llm_service, "generate_reply", failing)

    result = asyncio.run(query_rewriter.rewrite_search_query(
        "9adech el frais?", [], settings=Settings(rag_rewrite_model=rewrite_model)
    ))

    assert result is None  # None = la recherche utilise le message original


def _rows(path):
    with path.open(encoding="utf-8-sig") as handle:
        return [json.loads(line) for line in handle if line.strip()]


@pytest.mark.skipif(not TRAIN_CHAT.exists(), reason="donnees LoRA pas encore generees (prepare_data.py)")
@pytest.mark.parametrize("path", [TRAIN_CHAT, VALID_CHAT])
def test_lora_training_data_matches_current_backend_format(path):
    """Si le prompt ou le format change, ce test casse : il faut regenerer et re-entrainer."""
    source_dir = REPO_ROOT / "backend" / "data" / "translator_eval" / "a2_v2"
    source = {row["id"]: row for row in _rows(source_dir / path.name.replace("_chat", ""))}
    for row in _rows(path)[:200]:
        original = source[row["id"]]
        expected = query_rewriter.build_rewrite_messages(original["input"], original["history"])
        assert row["messages"][:2] == expected
        assert row["messages"][2] == {"role": "assistant", "content": original["output"]}
