#!/usr/bin/env python3
"""Évalue le RAG SmartCampus sur le jeu de questions data/rag_eval/questions.json.

Deux modes :

* ``retrieval`` : interroge directement la recherche (``rag_service.retrieve``).
  Sans LLM par défaut, reformulation optionnelle via --rewrite-model. Mesure Hit@k, MRR et Précision@k.
* ``chat`` : envoie chaque question à l'API ``POST /chat/message`` (pipeline complet
  avec le LLM). Ajoute la couverture des faits, l'abstention sur les questions hors
  base, les hallucinations détectées, la latence et les erreurs.

Exemples (depuis ``backend/``) :

    python -m scripts.evaluate_rag --mode retrieval
    python -m scripts.evaluate_rag --mode chat --ids TAR-01,HORS-02
"""

import argparse
import asyncio
import fnmatch
import json
import os
import re
import statistics
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

DATASET_PATH = BACKEND_DIR / "data" / "rag_eval" / "questions.json"
RESULTS_DIR = BACKEND_DIR / "data" / "rag_eval" / "results"
DEFAULT_API_URL = "http://localhost:8000/api/v1"
DEFAULT_TIMEOUT_SECONDS = 330
CATEGORIES = ("formations", "prerequis", "admission", "tarifs", "hors_base")

# Formulations qui indiquent que l'assistant reconnaît ne pas avoir l'information.
# Comparées au texte normalisé (minuscules, sans accents).
ABSTENTION_MARKERS = (
    "pas d'information",
    "pas d'informations",
    "aucune information",
    "ne dispose pas",
    "je ne dispose",
    "je n'ai pas",
    "n'ai pas d'",
    "ne trouve pas",
    "je ne trouve",
    "pas trouve",
    "n'est pas indique",
    "ne sont pas indique",
    "non indique",
    "pas precise",
    "non precise",
    "pas mentionne",
    "ne mentionne pas",
    "ne figure pas",
    "pas disponible",
    "pas disponibles",
    "pas specifie",
    "ne precise pas",
    "ne precisent pas",
    "ne contient pas",
    "ne contiennent pas",
    "ne fournit pas",
    "ne fournissent pas",
    "ne donne pas d'indication",
    "ne donnent pas d'indication",
    "ne peux pas affirmer",
    "pas d'indication",
    "ne sais pas",
    "je ne peux pas confirmer",
    "contacter",
    "contactez",
    "rapprocher",
    "i don't have",
    "not available",
    "not mentioned",
)


# --------------------------------------------------------------------------- dataset

def load_dataset(path: Path = DATASET_PATH) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["questions"]


def select_questions(questions: list[dict], ids: str | None, categories: str | None) -> list[dict]:
    selected = questions
    if ids:
        wanted = {item.strip().upper() for item in ids.split(",") if item.strip()}
        selected = [q for q in selected if q["id"].upper() in wanted]
    if categories:
        wanted = {item.strip() for item in categories.split(",") if item.strip()}
        selected = [q for q in selected if q["categorie"] in wanted]
    return selected


# --------------------------------------------------------------------------- scoring

def normalize(text: str) -> str:
    """Minuscules, sans accents ni mise en forme Markdown, espaces simplifiés."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.replace("’", "'").replace(" ", " ").replace(" ", " ")
    text = re.sub(r"[*_`]", "", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def fact_alternatives(fact: str) -> list[str]:
    return [alternative.strip() for alternative in fact.split("|") if alternative.strip()]


def fact_found(fact: str, normalized_text: str) -> bool:
    return any(normalize(alternative) in normalized_text for alternative in fact_alternatives(fact))


def matches_expected(origin: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(origin, pattern) for pattern in patterns)


def unique_in_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered = []
    for item in items:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def score_retrieval(question: dict, origins: list[str]) -> dict:
    """Mesures de recherche à partir des fichiers sources retournés (dans l'ordre)."""
    files = unique_in_order(origins)
    patterns = question.get("documents_attendus", [])
    if not question["repondable"]:
        return {"files": files, "sources_count": len(files)}

    relevant = [matches_expected(origin, patterns) for origin in files]
    first_rank = next((index + 1 for index, flag in enumerate(relevant) if flag), None)
    if question.get("documents_requis", "un") == "tous":
        hit = all(any(fnmatch.fnmatch(origin, pattern) for origin in files) for pattern in patterns)
    else:
        hit = first_rank is not None
    return {
        "files": files,
        "sources_count": len(files),
        "hit": hit,
        "recall_at_5": (sum(any(fnmatch.fnmatch(f, pat) for f in files[:5])
                            for pat in patterns) / len(patterns)) if patterns else None,
        "first_relevant_rank": first_rank,
        "reciprocal_rank": 1 / first_rank if first_rank else 0.0,
        "precision": (sum(relevant) / len(files)) if files else 0.0,
    }


def score_answer(question: dict, reply: str) -> dict:
    """Mesures de la réponse : faits attendus, abstention, motifs interdits."""
    text = normalize(reply)
    abstained = any(marker in text for marker in ABSTENTION_MARKERS)
    forbidden = [
        pattern for pattern in question.get("motifs_interdits", [])
        if re.search(pattern, text, flags=re.IGNORECASE)
    ]
    if not question["repondable"]:
        return {
            "abstained": abstained,
            "hallucination": bool(forbidden),
            "forbidden_matches": forbidden,
            "correct": abstained and not forbidden,
        }

    facts = question.get("faits_attendus", [])
    found = [fact for fact in facts if fact_found(fact, text)]
    missing = [fact for fact in facts if fact not in found]
    coverage = len(found) / len(facts) if facts else 1.0
    return {
        "facts_found": found,
        "facts_missing": missing,
        "fact_coverage": coverage,
        "correct": coverage == 1.0,
        "abstained": abstained,
        "false_refusal": abstained and coverage == 0.0,
    }


def _mean(values: list[float]) -> float | None:
    return round(statistics.mean(values), 3) if values else None


def _rate(flags: list[bool]) -> float | None:
    return round(sum(flags) / len(flags), 3) if flags else None


def summarize(results: list[dict]) -> dict:
    answerable = [r for r in results if r["repondable"] and not r.get("error")]
    out_of_base = [r for r in results if not r["repondable"] and not r.get("error")]
    retrieval = [r["retrieval"] for r in answerable if r.get("retrieval")]
    answers = [r["answer"] for r in answerable if r.get("answer")]
    oob_answers = [r["answer"] for r in out_of_base if r.get("answer")]
    latencies = [r["latency_s"] for r in results if r.get("latency_s") is not None and not r.get("error")]

    summary = {
        "questions": len(results),
        "errors": sum(1 for r in results if r.get("error")),
        "hit_at_k": _rate([m["hit"] for m in retrieval]),
        "recall_at_5": _mean([m["recall_at_5"] for m in retrieval if m.get("recall_at_5") is not None]),
        "mrr": _mean([m["reciprocal_rank"] for m in retrieval]),
        "precision_at_k": _mean([m["precision"] for m in retrieval]),
        "sources_on_out_of_base": _mean(
            [float(r["retrieval"]["sources_count"]) for r in out_of_base if r.get("retrieval")]
        ),
        "fact_coverage": _mean([m["fact_coverage"] for m in answers]),
        "answer_accuracy": _rate([m["correct"] for m in answers]),
        "false_refusal_rate": _rate([m["false_refusal"] for m in answers]),
        "abstention_rate": _rate([m["abstained"] for m in oob_answers]),
        "hallucination_rate": _rate([m["hallucination"] for m in oob_answers]),
        "out_of_base_accuracy": _rate([m["correct"] for m in oob_answers]),
        "latency_mean_s": _mean(latencies),
        "latency_p50_s": round(statistics.median(latencies), 3) if latencies else None,
        "latency_max_s": round(max(latencies), 3) if latencies else None,
    }
    summary["by_category"] = {}
    for category in CATEGORIES:
        rows = [r for r in results if r["categorie"] == category and not r.get("error")]
        if not rows:
            continue
        retrieval_rows = [r["retrieval"] for r in rows if r["repondable"] and r.get("retrieval")]
        answer_rows = [r["answer"] for r in rows if r.get("answer")]
        summary["by_category"][category] = {
            "questions": len([r for r in results if r["categorie"] == category]),
            "hit_at_k": _rate([m["hit"] for m in retrieval_rows]),
            "mrr": _mean([m["reciprocal_rank"] for m in retrieval_rows]),
            "fact_coverage": _mean([m["fact_coverage"] for m in answer_rows if "fact_coverage" in m]),
            "correct": _rate([m["correct"] for m in answer_rows]),
        }
    return summary


# --------------------------------------------------------------------------- runners

async def run_retrieval(questions: list[dict], settings, rewrite_model: str | None = None) -> list[dict]:
    from app.services.rag_service import retrieve

    results = []
    for index, question in enumerate(questions, start=1):
        print(f"[{index}/{len(questions)}] {question['id']} ...", flush=True)
        row = _base_row(question)
        started = time.perf_counter()
        try:
            original = question["question"]
            queries = original
            if rewrite_model:
                from scripts.evaluate_translator import generate
                from app.agents.query_rewriter import parse_rewrite

                config = settings.model_copy(update={"llm_model": rewrite_model})
                started_rewrite = time.perf_counter()
                raw = await generate({"input": original, "history": question.get("history", [])}, config)
                row["rewrite_s"] = round(time.perf_counter() - started_rewrite, 4)
                row["rewrite_raw"] = raw
                query = parse_rewrite(raw)
                if query and query.casefold() != original.strip().casefold():
                    queries = [original, query]
                    row["rewrite"] = query
                else:
                    row["rewrite"] = None
            chunks = await retrieve(queries, settings=settings)
        except Exception as exc:  # noqa: BLE001 - rapporté dans le résultat
            row["error"] = f"{type(exc).__name__}: {exc}"
        else:
            row["sources"] = [
                {"origin": chunk.origin, "similarity": round(chunk.similarity, 4)} for chunk in chunks
            ]
            row["retrieval"] = score_retrieval(question, [chunk.origin for chunk in chunks])
        row["latency_s"] = round(time.perf_counter() - started, 3)
        results.append(row)
    return results


def run_chat(questions: list[dict], api_url: str, timeout: float) -> list[dict]:
    import httpx

    results = []
    base = api_url.rstrip("/")
    with httpx.Client(timeout=timeout) as client:
        for index, question in enumerate(questions, start=1):
            print(f"[{index}/{len(questions)}] {question['id']} ...", flush=True)
            row = _base_row(question)
            started = time.perf_counter()
            try:
                # Une session visiteur par question : pas de mémoire partagée et pas de quota.
                guest = client.post(f"{base}/auth/guest")
                guest.raise_for_status()
                token = guest.json()["access_token"]
                response = client.post(
                    f"{base}/chat/message",
                    json={"message": question["question"]},
                    headers={"Authorization": f"Bearer {token}"},
                )
                if response.status_code != 200:
                    try:
                        detail = response.json().get("error", {})
                    except ValueError:
                        detail = {}
                    row["error"] = (
                        f"HTTP {response.status_code} {detail.get('code', '')}: {detail.get('message', '')}"
                    ).strip()
                else:
                    payload = response.json()
                    origins = [source["origin"] for source in payload.get("sources", [])]
                    row["reply"] = payload.get("reply", "")
                    row["language"] = payload.get("language")
                    row["sources"] = [{"origin": origin} for origin in origins]
                    row["retrieval"] = score_retrieval(question, origins)
                    row["answer"] = score_answer(question, row["reply"])
            except httpx.HTTPError as exc:
                row["error"] = f"{type(exc).__name__}: {exc}"
            row["latency_s"] = round(time.perf_counter() - started, 3)
            if row.get("error"):
                print(f"    erreur : {row['error']}", flush=True)
            results.append(row)
    return results


def _base_row(question: dict) -> dict:
    return {
        "id": question["id"],
        "categorie": question["categorie"],
        "etablissement": question.get("etablissement"),
        "question": question["question"],
        "repondable": question["repondable"],
        "documents_attendus": question.get("documents_attendus", []),
    }


# --------------------------------------------------------------------------- reporting

def _fmt(value, percent: bool = False) -> str:
    if value is None:
        return "—"
    if percent:
        return f"{value * 100:.0f} %"
    return f"{value}"


def render_markdown(meta: dict, summary: dict, results: list[dict]) -> str:
    chat = meta["mode"] == "chat"
    lines = [
        f"# Évaluation RAG SmartCampus ({meta['mode']})",
        "",
        f"- Date : {meta['timestamp']}",
        f"- Questions : {summary['questions']} · erreurs : {summary['errors']}",
        f"- Modèle d'embeddings : {meta['embedding_model']} · top_k : {meta['top_k']}"
        f" · seuil : {meta['min_similarity']}",
    ]
    if meta.get("rewrite_model"):
        lines.append(f"- Reformulation : {meta['rewrite_model']} (original et reformulation)")
    if chat:
        lines.append(f"- Modèle de chat (config locale) : {meta['llm_model']} · API : {meta['api_url']}")
    lines += ["", "## Résultats globaux", "", "| Métrique | Valeur | Cible |", "| --- | --- | --- |"]
    rows = [
        ("Hit@k (document attendu retrouvé)", _fmt(summary["hit_at_k"], True), "≥ 90 %"),
        ("Rappel@5 (sources attendues)", _fmt(summary.get("recall_at_5") if meta["top_k"] >= 5 and not chat else None, True), "—"),
        ("MRR (rang du bon document)", _fmt(summary["mrr"]), "≥ 0.8"),
        ("Précision@k (sources pertinentes)", _fmt(summary["precision_at_k"], True), "≥ 50 %"),
        ("Sources renvoyées sur questions hors base (moyenne)", _fmt(summary["sources_on_out_of_base"]), "proche de 0"),
    ]
    if chat:
        rows += [
            ("Couverture des faits", _fmt(summary["fact_coverage"], True), "≥ 85 %"),
            ("Réponses exactes (tous les faits)", _fmt(summary["answer_accuracy"], True), "≥ 75 %"),
            ("Faux refus (question répondable)", _fmt(summary["false_refusal_rate"], True), "≤ 5 %"),
            ("Abstention correcte hors base", _fmt(summary["abstention_rate"], True), "≥ 90 %"),
            ("Hallucinations détectées hors base", _fmt(summary["hallucination_rate"], True), "0 %"),
            ("Latence moyenne / médiane / max (s)",
             f"{_fmt(summary['latency_mean_s'])} / {_fmt(summary['latency_p50_s'])} / {_fmt(summary['latency_max_s'])}",
             "≤ 60 s"),
        ]
    lines += [f"| {name} | {value} | {target} |" for name, value, target in rows]

    lines += ["", "## Par catégorie", "", "| Catégorie | Questions | Hit@k | MRR | Couverture | Correct |",
              "| --- | --- | --- | --- | --- | --- |"]
    for category, values in summary["by_category"].items():
        lines.append(
            f"| {category} | {values['questions']} | {_fmt(values['hit_at_k'], True)} | {_fmt(values['mrr'])}"
            f" | {_fmt(values['fact_coverage'], True)} | {_fmt(values['correct'], True)} |"
        )

    lines += ["", "## Détail par question", "",
              "| ID | Hit | Rang | Sources | Faits manquants / problème |", "| --- | --- | --- | --- | --- |"]
    for row in results:
        if row.get("error"):
            lines.append(f"| {row['id']} | — | — | — | ERREUR : {row['error']} |")
            continue
        retrieval = row.get("retrieval", {})
        answer = row.get("answer", {})
        sources = ", ".join(retrieval.get("files", [])) or "aucune"
        if row["repondable"]:
            hit = "oui" if retrieval.get("hit") else "NON"
            rank = retrieval.get("first_relevant_rank") or "—"
            problem = ", ".join(answer.get("facts_missing", [])) if answer else ""
            if answer.get("false_refusal"):
                problem = f"faux refus. {problem}".strip()
        else:
            hit, rank = "hors base", "—"
            problem = ""
            if answer:
                if answer.get("hallucination"):
                    problem = "HALLUCINATION possible"
                elif not answer.get("abstained"):
                    problem = "pas d'abstention détectée (à relire)"
        lines.append(f"| {row['id']} | {hit} | {rank} | {sources} | {problem} |")
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- main

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=("retrieval", "chat"), default="retrieval")
    parser.add_argument("--dataset", type=Path, default=DATASET_PATH)
    parser.add_argument("--ids", help="IDs séparés par des virgules, ex. TAR-01,HORS-02")
    parser.add_argument("--categories", help=f"Catégories séparées par des virgules : {', '.join(CATEGORIES)}")
    parser.add_argument("--api-url", default=DEFAULT_API_URL, help="URL de l'API (mode chat)")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS, help="Délai par question (mode chat)")
    parser.add_argument("--rewrite-model", help="Modèle Ollama de reformulation (retrieval uniquement)")
    parser.add_argument("--top-k", type=int, help="Remplace RAG_TOP_K (mode retrieval)")
    parser.add_argument("--min-similarity", type=float, help="Remplace RAG_MIN_SIMILARITY (mode retrieval)")
    parser.add_argument("--output-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--no-save", action="store_true", help="Afficher le rapport sans l'enregistrer")
    args = parser.parse_args(argv)
    if args.rewrite_model and args.mode != "retrieval":
        parser.error("--rewrite-model nécessite --mode retrieval")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    os.chdir(BACKEND_DIR)  # pour que backend/.env soit lu quel que soit le dossier courant

    from app.core.config import get_settings

    settings = get_settings()
    overrides = {}
    if args.top_k is not None:
        overrides["rag_top_k"] = args.top_k
    if args.min_similarity is not None:
        overrides["rag_min_similarity"] = args.min_similarity
    if overrides:
        settings = settings.model_copy(update=overrides)

    questions = select_questions(load_dataset(args.dataset), args.ids, args.categories)
    if not questions:
        print("Aucune question sélectionnée.", file=sys.stderr)
        return 1

    if args.mode == "retrieval":
        results = asyncio.run(run_retrieval(questions, settings, args.rewrite_model))
    else:
        results = run_chat(questions, args.api_url, args.timeout)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    meta = {
        "mode": args.mode,
        "rewrite_model": args.rewrite_model,
        "timestamp": timestamp,
        "dataset": str(args.dataset),
        "embedding_model": settings.rag_embedding_model,
        "top_k": settings.rag_top_k,
        "min_similarity": settings.rag_min_similarity,
        "llm_model": settings.llm_model,
        "api_url": args.api_url if args.mode == "chat" else None,
    }
    summary = summarize(results)
    if args.mode != "retrieval" or settings.rag_top_k < 5:
        summary["recall_at_5"] = None
    report = render_markdown(meta, summary, results)
    print()
    print(report)

    if not args.no_save:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        stem = f"rag-eval-{args.mode}-{timestamp}"
        (args.output_dir / f"{stem}.json").write_text(
            json.dumps({"meta": meta, "summary": summary, "results": results}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (args.output_dir / f"{stem}.md").write_text(report, encoding="utf-8")
        print(f"Résultats enregistrés : {args.output_dir / stem}.json et .md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
