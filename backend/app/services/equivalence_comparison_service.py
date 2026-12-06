"""Explainable, indicative comparisons between candidate records and official curricula."""

import math
import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any
from uuid import UUID

import psycopg

from app.core.errors import ForbiddenError, NotFoundError, UnprocessableError
from app.core.security import Actor, Role
from app.schemas.equivalence_comparison import (
    ComparisonDimensions,
    EquivalenceComparisonResult,
    MatchedSubject,
    MissingOfficialSubject,
)

_MATCH_THRESHOLD = 50.0
_DIMENSION_WEIGHTS = {
    "name": 0.30,
    "content": 0.25,
    "competencies": 0.20,
    "credits": 0.15,
    "hours": 0.10,
}
_STOP_WORDS = frozenset({
    "a", "au", "aux", "avec", "ce", "ces", "dans", "de", "des", "du", "en", "et", "la", "le",
    "les", "leur", "leurs", "ou", "par", "pour", "sur", "un", "une", "the", "of", "and", "in",
    "to", "with", "for", "on", "from",
})
_TOKEN = re.compile(r"[a-z0-9]+")
_HOUR_VALUE = re.compile(r"(?<!\w)(\d+(?:[.,]\d+)?)\s*(?:heures?|hours?|h)(?!\w)", re.I)
_LABELED_HOURS = re.compile(
    r"(?:volume\s+horaire|(?:total\s+)?hours?)\s*[:=]\s*(\d+(?:[.,]\d+)?)",
    re.I,
)
_CONTENT_SECTION = re.compile(
    r"(?:contenu|content|programme(?:\s+d[eé]taill[eé])?)\s*[:=]\s*([^.\n;]+)",
    re.I,
)
_COMPETENCY_SECTION = re.compile(
    r"(?:comp[eé]tences?(?:\s+vis[eé]es)?|objectifs?|skills|learning\s+(?:outcomes?|objectives?))"
    r"\s*[:=]\s*([^.\n;]+)",
    re.I,
)


def _candidate_id(actor: Actor) -> UUID:
    if actor.role != Role.CANDIDATE or actor.user_id is None:
        raise ForbiddenError("Un compte candidat authentifié est requis.")
    return actor.user_id


def _tokens(value: str) -> set[str]:
    normalized = unicodedata.normalize("NFKD", value).casefold()
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    return {token for token in _TOKEN.findall(normalized) if len(token) > 1 and token not in _STOP_WORDS}


def _text_similarity(left: str | None, right: str | None) -> float | None:
    if not left or not right or not left.strip() or not right.strip():
        return None
    left_tokens, right_tokens = _tokens(left), _tokens(right)
    overlap = (
        2 * len(left_tokens & right_tokens) / (len(left_tokens) + len(right_tokens))
        if left_tokens or right_tokens else 0.0
    )
    left_normalized = " ".join(sorted(left_tokens))
    right_normalized = " ".join(sorted(right_tokens))
    sequence = SequenceMatcher(None, left_normalized, right_normalized).ratio()
    return 0.65 * overlap + 0.35 * sequence


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None
    number = float(value)
    return number if math.isfinite(number) and number >= 0 else None


def _hours(description: str | None) -> float | None:
    if not description:
        return None
    match = _LABELED_HOURS.search(description) or _HOUR_VALUE.search(description)
    return _number(match.group(1).replace(",", ".")) if match else None


def _competencies(description: str | None) -> str | None:
    if not description:
        return None
    match = _COMPETENCY_SECTION.search(description)
    return match.group(1).strip() if match else None


def _content(description: str | None) -> str | None:
    if not description:
        return None
    match = _CONTENT_SECTION.search(description)
    return match.group(1).strip() if match else description


def _description_data(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "course_name": data.get("course_name") if isinstance(data.get("course_name"), str) else "",
        "content": data.get("content") if isinstance(data.get("content"), str) else "",
        "competencies": " ".join(
            value.strip() for key in ("objectives", "competencies", "skills")
            if isinstance((value := data.get(key)), str) and value.strip()
        ),
        "description": data.get("description") if isinstance(data.get("description"), str) else "",
        "credits": _number(data.get("credits")),
        "hours": _number(data.get("hours")),
    }


def _candidate_subjects(documents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    subjects_by_name: dict[str, dict[str, Any]] = {}
    descriptions: list[dict[str, Any]] = []
    for document in documents:
        data = document["extracted_data"]
        if not isinstance(data, dict):
            continue
        if document["doc_type"] == "transcript":
            entries = data.get("subjects")
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                name = entry.get("name")
                if not isinstance(name, str) or not name.strip():
                    continue
                key = " ".join(sorted(_tokens(name)))
                if not key:
                    continue
                subjects_by_name.setdefault(key, {
                    "name": name.strip(),
                    "credits": _number(entry.get("credits")),
                    "hours": None,
                    "content": "",
                    "competencies": "",
                })
        elif document["doc_type"] == "subject_description":
            descriptor = _description_data(data)
            if descriptor["course_name"]:
                descriptions.append(descriptor)

    subjects = list(subjects_by_name.values())
    for subject in subjects:
        best_descriptor = None
        best_score = 0.0
        for descriptor in descriptions:
            score = _text_similarity(subject["name"], descriptor["course_name"]) or 0.0
            if score >= 0.6 and score > best_score:
                best_descriptor, best_score = descriptor, score
        if best_descriptor:
            if subject["credits"] is None:
                subject["credits"] = best_descriptor["credits"]
            subject["hours"] = best_descriptor["hours"]
            subject["content"] = best_descriptor["content"] or best_descriptor["description"]
            subject["competencies"] = best_descriptor["competencies"]
    return subjects


def _pair_score(candidate: dict[str, Any], official: dict[str, Any]) -> tuple[float, dict[str, float | None]]:
    scores: dict[str, float | None] = {
        "name": _text_similarity(candidate["name"], official["name"]),
        "content": _text_similarity(candidate["content"], _content(official["description"])),
        "competencies": _text_similarity(
            candidate["competencies"], _competencies(official["description"])
        ),
        "credits": None,
        "hours": None,
    }
    if candidate["credits"] is not None and official["credits"] is not None:
        scores["credits"] = max(
            0.0, 1.0 - abs(candidate["credits"] - official["credits"])
            / max(candidate["credits"], official["credits"], 1.0)
        )
    if candidate["hours"] is not None and official["hours"] is not None:
        scores["hours"] = max(
            0.0, 1.0 - abs(candidate["hours"] - official["hours"])
            / max(candidate["hours"], official["hours"], 1.0)
        )
    available = [(name, score) for name, score in scores.items() if score is not None]
    weighted_score = sum(_DIMENSION_WEIGHTS[name] * score for name, score in available) / sum(
        _DIMENSION_WEIGHTS[name] for name, _score in available
    )
    return weighted_score, scores


def compare_candidate_curriculum(
    conn: psycopg.Connection, actor: Actor, program_id: UUID, curriculum_id: UUID
) -> EquivalenceComparisonResult:
    candidate_id = _candidate_id(actor)
    program = conn.execute(
        """
        SELECT p.id AS program_id, p.name AS program_name, c.id AS curriculum_id,
               c.academic_year, c.version AS curriculum_version, s.name AS specialty_name
          FROM program p
          JOIN curriculum c ON c.program_id = p.id AND c.id = %s AND c.is_active
          LEFT JOIN specialty s ON s.id = c.specialty_id
         WHERE p.id = %s AND p.cycle = 'engineering' AND p.is_active
        """,
        (curriculum_id, program_id),
    ).fetchone()
    if not program:
        raise NotFoundError("Formation d'ingénieur ou programme pédagogique actif introuvable.")

    official_rows = conn.execute(
        """
        SELECT sb.code, sb.name, sb.description, cs.credits, cs.is_mandatory
          FROM curriculum_subject cs
          JOIN subject sb ON sb.id = cs.subject_id
         WHERE cs.curriculum_id = %s
         ORDER BY cs.study_year, cs.semester, sb.name
        """,
        (curriculum_id,),
    ).fetchall()
    if not official_rows:
        raise UnprocessableError("Le programme pédagogique sélectionné ne contient aucune matière.")

    documents = conn.execute(
        """
        SELECT doc_type, extracted_data
          FROM candidate_document
         WHERE candidate_id = %s AND doc_type IN ('transcript', 'subject_description')
         ORDER BY created_at DESC, id
        """,
        (candidate_id,),
    ).fetchall()
    candidates = _candidate_subjects(documents)
    if not candidates:
        raise UnprocessableError("Déposez ou corrigez un relevé contenant au moins une matière avant la comparaison.")

    official = [
        {
            "code": row["code"],
            "name": row["name"],
            "description": row["description"] or "",
            "credits": _number(row["credits"]),
            "hours": _hours(row["description"]),
            "is_mandatory": row["is_mandatory"],
        }
        for row in official_rows
    ]

    possible_pairs: list[tuple[float, int, int, dict[str, float | None]]] = []
    for candidate_index, candidate in enumerate(candidates):
        for official_index, official_subject in enumerate(official):
            score, dimensions = _pair_score(candidate, official_subject)
            content_score = max(dimensions["content"] or 0.0, dimensions["competencies"] or 0.0)
            if score * 100 >= _MATCH_THRESHOLD and (
                (dimensions["name"] or 0.0) >= 0.35 or content_score >= 0.5
            ):
                possible_pairs.append((score, candidate_index, official_index, dimensions))
    possible_pairs.sort(key=lambda pair: (-pair[0], pair[2], pair[1]))

    candidate_used: set[int] = set()
    official_used: set[int] = set()
    matched: list[MatchedSubject] = []
    for score, candidate_index, official_index, dimensions in possible_pairs:
        if candidate_index in candidate_used or official_index in official_used:
            continue
        candidate_used.add(candidate_index)
        official_used.add(official_index)
        candidate_subject = candidates[candidate_index]
        official_subject = official[official_index]
        matched.append(MatchedSubject(
            candidate_subject_name=candidate_subject["name"],
            official_subject_name=official_subject["name"],
            official_subject_code=official_subject["code"],
            score_percent=round(score * 100, 1),
            dimensions=ComparisonDimensions(**{
                key: round(value * 100, 1) if value is not None else None
                for key, value in dimensions.items()
            }),
            candidate_credits=candidate_subject["credits"],
            official_credits=official_subject["credits"],
            candidate_hours=candidate_subject["hours"],
            official_hours=official_subject["hours"],
        ))

    missing = [
        MissingOfficialSubject(
            name=item["name"], code=item["code"], credits=item["credits"],
            hours=item["hours"], is_mandatory=item["is_mandatory"],
        )
        for index, item in enumerate(official) if index not in official_used
    ]
    denominator = sum(item["credits"] if item["credits"] is not None else 1.0 for item in official)
    indicator = sum(
        matched_item.score_percent * (
            matched_item.official_credits if matched_item.official_credits is not None else 1.0
        )
        for matched_item in matched
    ) / denominator if denominator else 0.0

    used_dimensions = {"name"}
    for matched_item in matched:
        for name in ("content", "competencies", "credits", "hours"):
            if getattr(matched_item.dimensions, name) is not None:
                used_dimensions.add(name)
    dimensions_order = ("name", "content", "competencies", "credits", "hours")
    warnings = []
    if not any(item["content"] or item["competencies"] for item in candidates):
        warnings.append("Aucun descriptif candidat exploitable n'est associé aux matières.")
    if any(item["hours"] is None for item in official):
        warnings.append("Les volumes horaires officiels sont absents pour certaines matières.")
    if any(_competencies(item["description"]) is None for item in official):
        warnings.append("Les compétences officielles ne sont pas structurées pour certaines matières.")

    return EquivalenceComparisonResult(
        **program,
        indicator_percent=round(indicator, 1),
        matching_threshold_percent=_MATCH_THRESHOLD,
        candidate_subjects_count=len(candidates),
        official_subjects_count=len(official),
        matched_subjects_count=len(matched),
        missing_subjects_count=len(missing),
        matched_subjects=matched,
        missing_subjects=missing,
        unmatched_candidate_subjects=[
            item["name"] for index, item in enumerate(candidates) if index not in candidate_used
        ],
        dimensions_used=[name for name in dimensions_order if name in used_dimensions],
        warnings=warnings,
        method=(
            "Correspondance lexicale déterministe par matière (nom 30 %, contenu 25 %, "
            "compétences 20 %, crédits 15 %, heures 10 % ; poids redistribués si une donnée "
            "n'est pas disponible). Les matières officielles non appariées comptent 0 %. "
            "Le taux global est pondéré par les crédits officiels (1 par matière sans crédits). "
            "Une correspondance est retenue à partir de 50 % avec un recouvrement de nom "
            "ou de contenu/compétences. Résultat indicatif, à valider par un responsable."
        ),
    )
