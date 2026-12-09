import asyncio

import pytest

from app.agents import query_rewriter
from app.core.config import Settings
from app.core.errors import AIUnavailableError
from app.services import rag_service
from app.services.rag_service import RetrievedChunk


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Quels sont les frais du génie civil ?", "Quels sont les frais du génie civil ?"),
        ("Query: Quels sont les frais ?", "Quels sont les frais ?"),
        ("Requête : « Quelles conditions ? »", "Quelles conditions ?"),
        ("\n\n\"Quelles conditions ?\"\nExplanation: ...", "Quelles conditions ?"),
        ("NONE", None),
        ("none.", None),
        ("   ", None),
        ("We are given a message in Tunisian Arabic and we need to convert it.", None),
        ("Okay, let's tackle this step by step.", None),
        ("<think>\nHmm", None),
        ("Quels " + "x" * 400, None),
    ],
)
def test_parse_rewrite(raw, expected):
    assert query_rewriter.parse_rewrite(raw) == expected


def _fake_llm(monkeypatch, output):
    calls = []

    async def fake_generate_reply(messages, **kwargs):
        calls.append((messages, kwargs))
        if isinstance(output, Exception):
            raise output
        return output

    monkeypatch.setattr(query_rewriter.llm_service, "generate_reply", fake_generate_reply)
    return calls


def test_rewrite_sends_history_and_uses_deterministic_short_generation(monkeypatch):
    calls = _fake_llm(monkeypatch, "Quels sont les frais du génie civil à l'IIT ?")
    history = [
        {"role": "user", "content": "Parle-moi du génie civil"},
        {"role": "assistant", "content": "x" * 1000},
    ]

    query = asyncio.run(query_rewriter.rewrite_search_query(
        "w el frais mte3ha?", history, settings=Settings()
    ))

    assert query == "Quels sont les frais du génie civil à l'IIT ?"
    messages, kwargs = calls[0]
    assert kwargs["temperature"] == 0
    assert kwargs["max_tokens"] == query_rewriter.REWRITE_MAX_TOKENS
    user_content = messages[1]["content"]
    assert "Student: Parle-moi du génie civil" in user_content
    assert "x" * (query_rewriter.HISTORY_MESSAGE_CHARS + 1) not in user_content
    assert user_content.endswith("Message: w el frais mte3ha?\nQuery:")


@pytest.mark.parametrize(
    ("rewrite_model", "expected_model"),
    [("", "mistral:latest"), ("gemma3:4b", "gemma3:4b")],
)
def test_rewrite_uses_dedicated_model_when_configured(monkeypatch, rewrite_model, expected_model):
    calls = _fake_llm(monkeypatch, "Quels sont les frais ?")

    asyncio.run(query_rewriter.rewrite_search_query(
        "9adech el frais?", [],
        settings=Settings(llm_model="mistral:latest", rag_rewrite_model=rewrite_model),
    ))

    assert calls[0][1]["settings"].llm_model == expected_model


def test_rewrite_returns_none_when_model_fails(monkeypatch):
    _fake_llm(monkeypatch, AIUnavailableError("down"))

    assert asyncio.run(query_rewriter.rewrite_search_query(
        "chneya el frais?", [], settings=Settings()
    )) is None


def test_rewrite_returns_none_when_unchanged(monkeypatch):
    _fake_llm(monkeypatch, "Quels sont les frais ?")

    assert asyncio.run(query_rewriter.rewrite_search_query(
        "quels sont les frais ?", [], settings=Settings()
    )) is None


def _chunk(source_id, content, similarity, origin="doc.md"):
    return RetrievedChunk(
        source_id=source_id, title=source_id, origin=origin, page=None,
        content=content, similarity=similarity,
    )


def test_merged_ranking_fuses_by_rank_and_deduplicates():
    shared = "Conditions d'admission en génie civil."
    original = [_chunk("raw-top", "Texte trouvé par le message.", 0.40), _chunk("civil", shared, 0.30)]
    rewrite = [
        _chunk("civil", shared, 0.80),
        _chunk("other", "Frais d'inscription.", 0.70),
        _chunk("third", "Autre passage.", 0.65),
    ]

    ranked = rag_service._merge_ranked(
        [("chneya chourout genie civil", original),
         ("Quelles sont les conditions d'admission en génie civil ?", rewrite)],
        top_k=4,
    )

    # Found by both queries first; then the original message's best result is
    # not buried under the rewrite's higher raw similarities.
    assert [chunk.source_id for chunk in ranked] == ["civil", "raw-top", "other", "third"]
    assert ranked[0].similarity == 0.80


def test_chunk_embedding_text_carries_document_heading():
    pages = [(0, "# Admission — Génie Informatique\n\nÉtablissement : IIT\n\n"
                 "## Dates et frais\n- Frais : 778 DT")]
    context = rag_service._document_context(pages, "iit-genie-informatique-admission")
    chunks = [
        rag_service.DocumentChunk("a.md", "a", 0, index, content, context=context)
        for index, content in enumerate(rag_service.chunk_text(pages[0][1], size=40, overlap=5))
    ]

    assert context == "# Admission — Génie Informatique"
    assert chunks[0].embedding_text() == chunks[0].content
    fees = next(chunk for chunk in chunks if "778 DT" in chunk.content)
    assert fees.embedding_text() == f"{context} — {fees.content}"


def test_document_context_falls_back_to_readable_title():
    pages = [(1, "Texte extrait d'un PDF sans titre Markdown.")]

    assert rag_service._document_context(pages, "iit-genie-civil-admission") == (
        rag_service._humanize_source_title("iit-genie-civil-admission")
    )


def test_retrieve_embeds_every_distinct_query(monkeypatch):
    embedded = []
    searched = []

    async def fake_embed(texts, *, settings):
        embedded.extend(texts)
        return [[float(index)] for index, _ in enumerate(texts)]

    def fake_search(vectors, queries, top_k, min_similarity, settings):
        searched.append((vectors, queries))
        return []

    monkeypatch.setattr(rag_service, "embed_texts", fake_embed)
    monkeypatch.setattr(rag_service, "_search", fake_search)

    asyncio.run(rag_service.retrieve(["q1", " q1 ", "q2", ""], settings=Settings()))

    assert len(embedded) == 2
    assert searched == [([[0.0], [1.0]], ["q1", "q2"])]


def _positioned(source, index, content, similarity=0.8, page=0):
    return RetrievedChunk(
        source_id=f"{source}-{index}", title=source, origin=f"{source}.md", page=page or None,
        content=content, similarity=similarity, source_path=f"{source}.md", page_key=page,
        chunk_index=index,
    )


def test_join_chunks_removes_overlap_between_consecutive_chunks():
    assert rag_service._join_chunks([
        "Liste : - Mathématiques - Informatique de précision et",
        "- Informatique de précision et appareils mobiles - Mathématiques et informatique",
    ]) == (
        "Liste : - Mathématiques - Informatique de précision et "
        "appareils mobiles - Mathématiques et informatique"
    )
    assert rag_service._join_chunks(["Premier.", "Second."]) == "Premier. Second."


def test_hits_are_expanded_with_their_neighbors_and_adjacent_hits_merged():
    hits = [
        _positioned("brochure", 3, "Modules : MLOps."),
        _positioned("admission", 1, "Licences : A, B", similarity=0.7),
        _positioned("brochure", 4, "Débouchés : Data Scientist.", similarity=0.6),
    ]
    neighbors = {
        ("brochure.md", 0): {2: "Organisation.", 3: "Modules : MLOps.",
                             4: "Débouchés : Data Scientist.", 5: "Contact."},
        ("admission.md", 0): {0: "Titre.", 1: "Licences : A, B", 2: "C, D."},
    }

    expanded = rag_service._expand_with_neighbors(hits, neighbors, radius=1)

    assert [chunk.source_id for chunk in expanded] == ["brochure-3", "admission-1"]
    assert expanded[0].content == (
        "Organisation. Modules : MLOps. Débouchés : Data Scientist. Contact."
    )
    assert expanded[1].content == "Titre. Licences : A, B C, D."


def test_passages_of_the_same_document_become_one_source():
    """Deux passages éloignés de la même fiche : un seul numéro [n] et une seule source affichée."""
    hits = [
        _positioned("brochure", 2, "Objectif : former des architectes."),
        _positioned("admission", 1, "Pièces du dossier.", similarity=0.7),
        _positioned("brochure", 9, "Débouchés : urbaniste.", similarity=0.6),
        _positioned("guide", 1, "Page un.", page=1),
        _positioned("guide", 4, "Page deux.", page=2),
    ]

    merged = rag_service._merge_same_document(hits)

    assert [chunk.source_id for chunk in merged] == ["brochure-2", "admission-1", "guide-1", "guide-4"]
    assert merged[0].content == "Objectif : former des architectes.\n[…]\nDébouchés : urbaniste."
    assert merged[1] == hits[1]
    # Pages différentes d'un PDF : l'interface affiche « p. 1 » et « p. 2 », elles restent séparées.
    assert [chunk.page for chunk in merged[2:]] == [1, 2]


def test_expansion_keeps_hits_without_position():
    hit = _chunk("legacy", "Texte.", 0.5)

    assert rag_service._expand_with_neighbors([hit], {}, radius=1) == [hit]
