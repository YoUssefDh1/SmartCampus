"""Jeu d'évaluation RAG (SA-57) : structure, ancrage dans la base et calcul des métriques."""
import fnmatch
import re
from collections import Counter
from pathlib import Path

import pytest

from scripts import evaluate_rag

BACKEND_DIR = Path(__file__).resolve().parents[1]
KNOWLEDGE_BASE = BACKEND_DIR / "data" / "knowledge_base"
QUESTIONS = evaluate_rag.load_dataset()
KB_FILES = sorted(path.name for path in KNOWLEDGE_BASE.glob("*.md") if path.name.lower() != "readme.md")


def _expected_files(patterns: list[str]) -> list[str]:
    return [name for name in KB_FILES if any(fnmatch.fnmatch(name, pattern) for pattern in patterns)]


def test_dataset_structure_and_coverage():
    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) == len(set(ids)), "identifiants en double"
    assert len(QUESTIONS) >= 40

    per_category = Counter(q["categorie"] for q in QUESTIONS)
    assert set(per_category) == set(evaluate_rag.CATEGORIES)
    assert all(count >= 5 for count in per_category.values()), per_category
    assert {"IIT", "ISB"} <= {q["etablissement"] for q in QUESTIONS}

    for q in QUESTIONS:
        assert q["question"].strip().endswith("?"), q["id"]
        assert q["documents_requis"] in {"un", "tous"}, q["id"]
        if q["repondable"]:
            assert q["categorie"] != "hors_base", q["id"]
            assert q["documents_attendus"] and q["faits_attendus"], q["id"]
        else:
            assert q["categorie"] == "hors_base", q["id"]
            assert q["documents_attendus"] == [] and q["faits_attendus"] == [], q["id"]
        for pattern in q.get("motifs_interdits", []):
            re.compile(pattern)


@pytest.mark.parametrize("question", [q for q in QUESTIONS if q["repondable"]], ids=lambda q: q["id"])
def test_expected_documents_exist_and_contain_the_facts(question):
    for pattern in question["documents_attendus"]:
        assert _expected_files([pattern]), f"{question['id']} : aucun fichier ne correspond à {pattern}"

    corpus = " ".join(
        evaluate_rag.normalize((KNOWLEDGE_BASE / name).read_text(encoding="utf-8"))
        for name in _expected_files(question["documents_attendus"])
    )
    for fact in question["faits_attendus"]:
        assert evaluate_rag.fact_found(fact, corpus), f"{question['id']} : « {fact} » absent des documents attendus"


def test_normalize_removes_accents_markdown_and_spacing():
    assert evaluate_rag.normalize("**Frais :**  556 DT — Économie") == "frais : 556 dt — economie"


def test_score_retrieval_hit_rank_and_precision():
    question = {"repondable": True, "documents_attendus": ["a.md", "iit-*-admission.md"], "documents_requis": "un"}
    metrics = evaluate_rag.score_retrieval(question, ["x.md", "iit-genie-civil-admission.md", "x.md", "y.md"])

    assert metrics["files"] == ["x.md", "iit-genie-civil-admission.md", "y.md"]
    assert metrics["hit"] is True
    assert metrics["first_relevant_rank"] == 2
    assert metrics["reciprocal_rank"] == 0.5
    assert metrics["precision"] == pytest.approx(1 / 3)


def test_score_retrieval_all_required_documents():
    question = {"repondable": True, "documents_attendus": ["a.md", "b.md"], "documents_requis": "tous"}

    assert evaluate_rag.score_retrieval(question, ["a.md", "c.md"])["hit"] is False
    assert evaluate_rag.score_retrieval(question, ["b.md", "a.md"])["hit"] is True


def test_score_answer_facts_and_false_refusal():
    question = {"repondable": True, "faits_attendus": ["556", "800 €|800 euros"]}

    good = evaluate_rag.score_answer(question, "La 1re année coûte **556 DT**, plus 800 euros d'inscription.")
    partial = evaluate_rag.score_answer(question, "Les frais sont de 556 DT.")
    refusal = evaluate_rag.score_answer(question, "Je ne dispose pas de cette information, contactez l'IIT.")

    assert good["correct"] and good["fact_coverage"] == 1.0
    assert not partial["correct"] and partial["facts_missing"] == ["800 €|800 euros"]
    assert refusal["false_refusal"] is True


def test_score_answer_out_of_base_abstention_and_hallucination():
    question = {"repondable": False, "motifs_interdits": [r"\d[\d .,]*\s?(dt|tnd|eur|euros?|dinars?)\b"]}

    abstains = evaluate_rag.score_answer(question, "Cette information n'est pas indiquée dans mes sources.")
    invents = evaluate_rag.score_answer(question, "Le MBA coûte 9 000 DT par an.")

    assert abstains["correct"] and not abstains["hallucination"]
    assert invents["hallucination"] and not invents["correct"]


def test_summarize_counts_errors_and_rates():
    results = [
        {"categorie": "tarifs", "repondable": True, "latency_s": 2.0,
         "retrieval": {"hit": True, "reciprocal_rank": 1.0, "precision": 0.5, "sources_count": 2},
         "answer": {"fact_coverage": 1.0, "correct": True, "false_refusal": False, "abstained": False}},
        {"categorie": "hors_base", "repondable": False, "latency_s": 4.0,
         "retrieval": {"sources_count": 3},
         "answer": {"abstained": True, "hallucination": False, "correct": True}},
        {"categorie": "tarifs", "repondable": True, "error": "HTTP 503"},
    ]
    summary = evaluate_rag.summarize(results)

    assert summary["questions"] == 3 and summary["errors"] == 1
    assert summary["hit_at_k"] == 1.0 and summary["answer_accuracy"] == 1.0
    assert summary["abstention_rate"] == 1.0 and summary["hallucination_rate"] == 0.0
    assert summary["sources_on_out_of_base"] == 3.0
    assert summary["latency_p50_s"] == 3.0
