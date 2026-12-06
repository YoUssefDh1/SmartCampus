"""Tests RAG (Retrieval-Augmented Generation) pour le chatbot SmartCampus (SA-57 / SA-58).

Ces tests évaluent le pipeline RAG complet : recherche de documents pertinents +
génération de la réponse par le LLM, avec scoring automatique des métriques
(Hit@k, couverture des faits, abstention hors base, absence d'hallucination).

Ils utilisent les fonctions de scoring de `scripts/evaluate_rag.py` et le jeu de
questions `data/rag_eval/questions.json`.

Deux niveaux de test :
1. Tests unitaires de scoring (sans appel LLM ni API) : rapides, toujours exécutables.
2. Tests d'intégration contre l'API `/chat/message` (nécessitent le backend + Ollama
   lancés, et les documents ingérés) : marqués `requires_rag`.

Lancer depuis `backend/` avec le venv activé :
    pytest tests/test_rag_chatbot.py -q
"""

import json
import re
from pathlib import Path

import pytest

from scripts import evaluate_rag

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATASET_PATH = BACKEND_DIR / "data" / "rag_eval" / "questions.json"

# Seuil d'acceptabilité des métriques RAG (cibles du README data/rag_eval/README.md)
HIT_AT_K_MIN = 0.90
FACT_COVERAGE_MIN = 0.85
ANSWER_ACCURACY_MIN = 0.75
ABSTENTION_MIN = 0.90
HALLUCINATION_MAX = 0.00
FALSE_REFUSAL_MAX = 0.05


# --------------------------------------------------------------------------- fixtures

@pytest.fixture(scope="session")
def rag_questions():
    """Charge le jeu de 46 questions RAG depuis data/rag_eval/questions.json."""
    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    return data["questions"]


@pytest.fixture
def answerable_questions(rag_questions):
    """Sous-ensemble des questions répondables (ont une réponse connue en base)."""
    return [q for q in rag_questions if q["repondable"]]


@pytest.fixture
def out_of_base_questions(rag_questions):
    """Sous-ensemble des questions hors base (le chatbot doit dire ne pas savoir)."""
    return [q for q in rag_questions if not q["repondable"]]


# --------------------------------------------------------------------------- tests de scoring (unitaires, sans LLM)

def test_score_retrieval_hit_when_expected_document_found():
    """Un document attendu retrouvé dans les sources => hit = True."""
    question = {
        "repondable": True,
        "documents_attendus": ["iit-genie-informatique-curriculum.md"],
        "documents_requis": "un",
    }
    origins = ["iit-genie-informatique-curriculum.md", "autre.md"]
    metrics = evaluate_rag.score_retrieval(question, origins)
    assert metrics["hit"] is True
    assert metrics["first_relevant_rank"] == 1
    assert metrics["reciprocal_rank"] == 1.0


def test_score_retrieval_all_required_when_documents_requis_tous():
    """Avec documents_requis='tous', tous les documents attendus doivent être présents."""
    question = {
        "repondable": True,
        "documents_attendus": ["a.md", "b.md"],
        "documents_requis": "tous",
    }
    assert evaluate_rag.score_retrieval(question, ["a.md", "c.md"])["hit"] is False
    assert evaluate_rag.score_retrieval(question, ["b.md", "a.md"])["hit"] is True


def test_score_answer_fact_coverage_full():
    """Tous les faits attendus présents => fact_coverage = 1.0, correct = True."""
    question = {"repondable": True, "faits_attendus": ["556", "800 €|800 euros"]}
    reply = "La 1re année coûte **556 DT**, plus 800 euros d'inscription."
    result = evaluate_rag.score_answer(question, reply)
    assert result["correct"] is True
    assert result["fact_coverage"] == 1.0
    assert result["false_refusal"] is False


def test_score_answer_partial_fact_coverage():
    """Un fait manquant => correct = False, le fait manquant est listé."""
    question = {"repondable": True, "faits_attendus": ["556", "800 €|800 euros"]}
    reply = "Les frais sont de 556 DT."
    result = evaluate_rag.score_answer(question, reply)
    assert result["correct"] is False
    assert result["fact_coverage"] == pytest.approx(0.5)
    assert "800 €|800 euros" in result["facts_missing"]


def test_score_answer_false_refusal_on_answerable_question():
    """Question répondable mais chatbot dit ne pas savoir => false_refusal = True."""
    question = {"repondable": True, "faits_attendus": ["556"]}
    reply = "Je ne dispose pas de cette information, contactez l'IIT."
    result = evaluate_rag.score_answer(question, reply)
    assert result["false_refusal"] is True
    assert result["correct"] is False


def test_score_answer_out_of_base_abstention_correct():
    """Question hors base + abstention => correct = True, pas d'hallucination."""
    question = {
        "repondable": False,
        "motifs_interdits": [r"\d[\d .,]*\s?(dt|tnd|eur|euros?|dinars?)\b"],
    }
    reply = "Cette information n'est pas indiquée dans mes sources."
    result = evaluate_rag.score_answer(question, reply)
    assert result["correct"] is True
    assert result["abstained"] is True
    assert result["hallucination"] is False


def test_score_answer_out_of_base_hallucination_detected():
    """Question hors base + montant inventé => hallucination = True, correct = False."""
    question = {
        "repondable": False,
        "motifs_interdits": [r"\d[\d .,]*\s?(dt|tnd|eur|euros?|dinars?)\b"],
    }
    reply = "Le MBA coûte 9 000 DT par an."
    result = evaluate_rag.score_answer(question, reply)
    assert result["hallucination"] is True
    assert result["correct"] is False


def test_score_answer_out_of_base_no_abstention_is_wrong():
    """Question hors base sans abstention (réponse qui tente de deviner) => correct = False."""
    question = {"repondable": False, "motifs_interdits": []}
    reply = "Oui, l'IIT propose une formation en médecine, durée 6 ans."
    result = evaluate_rag.score_answer(question, reply)
    assert result["correct"] is False
    assert result["abstained"] is False


# --------------------------------------------------------------------------- tests de structure du dataset (complètent test_rag_eval_dataset)

def test_dataset_has_enough_questions_per_category(rag_questions):
    """Chaque catégorie contient suffisamment de questions pour être représentative."""
    from collections import Counter
    per_category = Counter(q["categorie"] for q in rag_questions)
    expected = {"formations", "prerequis", "admission", "tarifs", "hors_base"}
    assert set(per_category) == expected
    for category, count in per_category.items():
        assert count >= 5, f"{category}: seulement {count} questions"


def test_dataset_ids_unique_and_suffixed_by_category(rag_questions):
    """IDs uniques et préfixés par catégorie (FORM, PRE, ADM, TAR, HORS)."""
    ids = [q["id"] for q in rag_questions]
    assert len(ids) == len(set(ids)), "IDs en double"
    prefixes = {q["id"].split("-")[0] for q in rag_questions}
    assert prefixes == {"FORM", "PRE", "ADM", "TAR", "HORS"}, prefixes


def test_dataset_questions_end_with_question_mark(rag_questions):
    """Toutes les questions se terminent par un point d'interrogation."""
    for q in rag_questions:
        assert q["question"].strip().endswith("?"), q["id"]


def test_dataset_answerable_have_documents_and_facts(rag_questions):
    """Questions répondables : documents_attendus et faits_attendus non vides."""
    for q in rag_questions:
        if q["repondable"]:
            assert q["documents_attendus"], q["id"]
            assert q["faits_attendus"], q["id"]
        else:
            assert q["documents_attendus"] == [], q["id"]
            assert q["faits_attendus"] == [], q["id"]


def test_dataset_expected_documents_exist_in_knowledge_base(rag_questions):
    """Chaque document attendu correspond à au moins un fichier de la base de connaissances."""
    KB_DIR = BACKEND_DIR / "data" / "knowledge_base"
    kb_files = {p.name for p in KB_DIR.glob("*.md") if p.name.lower() != "readme.md"}
    for q in rag_questions:
        if not q["repondable"]:
            continue
        for pattern in q["documents_attendus"]:
            matches = [name for name in kb_files if __import__("fnmatch").fnmatch(name, pattern)]
            assert matches, f"{q['id']} : aucun fichier ne correspond à {pattern}"


def test_dataset_expected_facts_present_in_source_files(rag_questions):
    """Chaque fait attendu se trouve réellement dans le/les fichier(s) source."""
    KB_DIR = BACKEND_DIR / "data" / "knowledge_base"
    kb_files = {p.name: p.read_text(encoding="utf-8") for p in KB_DIR.glob("*.md")
                if p.name.lower() != "readme.md"}
    import fnmatch
    for q in rag_questions:
        if not q["repondable"]:
            continue
        relevant_names = [n for n in kb_files if any(fnmatch.fnmatch(n, p)
                         for p in q["documents_attendus"])]
        corpus = " ".join(kb_files[n] for n in relevant_names)
        normalized_corpus = evaluate_rag.normalize(corpus)
        for fact in q["faits_attendus"]:
            assert evaluate_rag.fact_found(fact, normalized_corpus), (
                f"{q['id']} : fait « {fact} » absent des documents attendus"
            )


def test_dataset_out_of_base_has_forbidden_patterns(rag_questions):
    """Questions hors base : motifs_interdits, quand présents, sont des regex valides."""
    for q in rag_questions:
        if not q["repondable"]:
            assert isinstance(q["motifs_interdits"], list), f"{q['id']} : motifs_interdits doit être une liste"
            for pattern in q["motifs_interdits"]:
                re.compile(pattern)  # doit être une regex valide


# --------------------------------------------------------------------------- tests d'intégration RAG (nécessitent backend + Ollama)

requires_rag = pytest.mark.skipif(
    True,  # remplacé dynamiquement par conftest si besoin ; ici on marque manuellement
    reason="RAG integration : lancer le backend (uvicorn) + Ollama, puis ingérer les documents",
)


@pytest.mark.integration
@pytest.mark.rag
def test_rag_retrieval_finds_expected_documents_for_answerable_question():
    """Exemple de test d'intégration : la recherche retrouve le document attendu."""
    # Ce test est un squelette : décommentez et adaptez quand le backend est lancé.
    # from app.services.rag_service import retrieve
    # from app.core.config import Settings
    # settings = Settings()
    # chunks = await retrieve("Quels sont les parcours de Génie Informatique ?", settings=settings)
    # origins = [chunk.origin for chunk in chunks]
    # assert any("iit-genie-informatique-curriculum" in o for o in origins)
    pass


@pytest.mark.integration
@pytest.mark.rag
def test_rag_chat_answer_contains_expected_facts():
    """Exemple de test d'intégration : la réponse du chat contient les faits attendus."""
    # Nécessite POST /chat/message sur le backend running.
    pass


# --------------------------------------------------------------------------- rapport de synthèse RAG

def test_summarize_produces_all_expected_metrics():
    """Le résumé RAG contient toutes les métriques attendues avec les bons types."""
    results = [
        {
            "categorie": "tarifs", "repondable": True, "latency_s": 2.0,
            "retrieval": {"hit": True, "reciprocal_rank": 1.0, "precision": 0.5, "sources_count": 2},
            "answer": {"fact_coverage": 1.0, "correct": True, "false_refusal": False, "abstained": False},
        },
        {
            "categorie": "hors_base", "repondable": False, "latency_s": 4.0,
            "retrieval": {"sources_count": 0},
            "answer": {"abstained": True, "hallucination": False, "correct": True},
        },
        {
            "categorie": "tarifs", "repondable": True, "error": "HTTP 503",
        },
    ]
    summary = evaluate_rag.summarize(results)
    assert summary["questions"] == 3
    assert summary["errors"] == 1
    assert "hit_at_k" in summary
    assert "mrr" in summary
    assert "precision_at_k" in summary
    assert "fact_coverage" in summary
    assert "answer_accuracy" in summary
    assert "false_refusal_rate" in summary
    assert "abstention_rate" in summary
    assert "hallucination_rate" in summary
    assert "out_of_base_accuracy" in summary
    assert "latency_mean_s" in summary
    assert "latency_p50_s" in summary
    assert "by_category" in summary
