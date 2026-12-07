"""Outils métier de l'agent (SA-62).

Chaque outil enveloppe une fonction qui existe déjà dans le Backend (catalogue
officiel, relais humain). L'agent choisit l'outil (`tool_selection.py`), le Backend
l'exécute ici, puis le résultat est donné au LLM sous forme de texte pour qu'il
rédige la suite de la réponse.

Règle : les chiffres officiels (frais, conditions, programme) viennent toujours de
la base (vues v_official_*, via programs_service), jamais du modèle.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb
from pydantic import ValidationError

from app.schemas.appointment import AppointmentCreate
from app.schemas.catalog import CYCLE_LABELS
from app.core.security import Actor, Role
from app.schemas.preregistration import (
    PreregistrationDraftInput,
    PreregistrationSubmitRequest,
)
from app.services import appointment_service, preregistration_service, programs_service

MAX_LISTED_PROGRAMS = 10
MAX_COMPARED_PROGRAMS = 3
MAX_SUBJECTS = 60
MAX_TOOL_TEXT = 3500

FEE_LABELS = {
    "tuition": "Frais de scolarité",
    "registration": "Frais d'inscription",
    "application": "Frais de dossier",
    "other": "Autres frais",
}
PAYMENT_METHOD_LABELS = {
    "cash": "espèces",
    "bank_transfer": "virement",
    "check": "chèque",
    "card": "carte bancaire",
    "online": "paiement en ligne",
}
REQUIREMENT_KIND_LABELS = {
    "bac_series": "Série du bac",
    "minimum_average": "Moyenne minimale",
    "prior_diploma": "Diplôme requis",
    "entrance_exam": "Concours ou test d'entrée",
    "document": "Pièce à fournir",
    "skill": "Compétence",
    "other": "Autre condition",
}


class ToolError(Exception):
    """Appel d'outil invalide (outil inconnu, argument manquant ou mal formé)."""


@dataclass(frozen=True)
class CatalogProgram:
    """Formation active du catalogue, telle que l'agent la connaît pour la reconnaître."""

    id: UUID
    code: str
    name: str
    school: str


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)
    selected_by: str = "rules"  # « rules » (mots-clés) ou « llm » (choix du modèle)


@dataclass(frozen=True)
class ToolContext:
    conversation_id: str | None
    message: str
    actor_role: str = "guest"            # qui demande : « guest » (visiteur) ou « candidate »
    guest_session_id: str | None = None  # session propriétaire de la conversation (SA-63)
    candidate_id: str | None = None
    history: list[dict[str, Any]] = field(default_factory=list)
    workflow_state: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ToolResult:
    name: str
    kind: str
    text: str
    next_action: str
    action_arguments: dict[str, Any] | None = None
    confirmation_summary: str | None = None


EVERYONE = frozenset({"guest", "candidate"})


@dataclass(frozen=True)
class Tool:
    name: str
    description: str  # lue par le LLM quand il choisit l'outil
    arguments: str    # forme des arguments attendue du LLM
    kind: str         # « catalog », « workflow » (lecture/collecte) ou « action » (écrit en base)
    next_action: str  # valeur de message.next_action quand l'outil est utilisé
    run: Callable[[psycopg.Connection, dict, ToolContext], str | ToolResult]
    # SA-63 : rôles autorisés, et phrase montrée à l'étudiant avant une action (« je vais … »).
    allowed_roles: frozenset[str] = EVERYONE
    confirmation_fr: str = ""
    confirmation_en: str = ""

    @property
    def requires_confirmation(self) -> bool:
        """Tout outil qui modifie des données attend un « oui » explicite de l'étudiant."""
        return self.kind == "action"

    def summary(self, language: str) -> str:
        return self.confirmation_en if language == "en" and self.confirmation_en else self.confirmation_fr


# --------------------------------------------------------------------------- mise en forme

def _money(amount: float | None, currency: str | None) -> str:
    if amount is None:
        return "montant non précisé"
    whole, _, cents = f"{amount:.2f}".partition(".")
    text = f"{int(whole):,}".replace(",", " ")
    if cents != "00":
        text = f"{text},{cents}"
    return f"{text} {currency or ''}".strip()


def _cycle(code: str | None) -> str:
    return CYCLE_LABELS.get(code or "", code or "non précisé")


def _duration(years: int | None) -> str:
    return f"{years} an{'s' if years and years > 1 else ''}" if years else "durée non précisée"


def _fee_lines(fees) -> list[str]:
    lines = []
    for fee in fees:
        year = fee.academic_year + (f", année d'étude {fee.study_year}" if fee.study_year else "")
        line = f"- {FEE_LABELS.get(fee.fee_type, fee.fee_type)} ({year}) : {_money(fee.amount, fee.currency)}"
        if fee.description:
            line += f" — {fee.description}"
        lines.append(line)
    return lines


def _plan_lines(plan) -> list[str]:
    methods = ", ".join(PAYMENT_METHOD_LABELS.get(m, m) for m in plan.payment_methods) or "non précisés"
    line = f"- Modalité « {plan.name} » ({plan.academic_year}) : moyens de paiement {methods}"
    if plan.discount_percent:
        line += f" ; remise {plan.discount_percent:g} %"
    if plan.conditions:
        line += f" ; conditions : {plan.conditions}"
    lines = [line]
    for item in plan.installments:
        share = (f"{item.percentage:g} %" if item.percentage is not None
                 else _money(item.amount, plan.currency))
        due = item.due_description or (item.due_date.isoformat() if item.due_date else "échéance non précisée")
        lines.append(f"  • {item.label} : {share} — {due}")
    return lines


def _requirement_lines(requirements) -> list[str]:
    lines = []
    for req in requirements:
        category = "Admission" if req.category == "admission" else "Prérequis"
        line = f"- {category} — {REQUIREMENT_KIND_LABELS.get(req.kind, req.kind)} : {req.description}"
        details = []
        if req.min_average is not None:
            details.append(f"moyenne minimale {req.min_average:g}/20")
        if req.accepted_bac_series:
            details.append("séries du bac acceptées : " + ", ".join(req.accepted_bac_series))
        if req.required_program_name:
            details.append(f"formation requise : {req.required_program_name}")
        details.append("obligatoire" if req.is_mandatory else "facultatif")
        lines.append(f"{line} ({'; '.join(details)})")
    return lines


def _program_id(arguments: dict) -> UUID:
    try:
        return UUID(str(arguments["program_id"]))
    except (KeyError, ValueError) as exc:
        raise ToolError("Argument program_id manquant ou invalide.") from exc


def _program_line(program) -> str:
    line = (f"- {program.name} — {program.school} (code {program.code}) : {_cycle(program.cycle)}, "
            f"{_duration(program.duration_years)}, langues : {', '.join(program.teaching_languages) or 'non précisées'}")
    if program.tuition_from is not None:
        line += f" ; frais de scolarité officiels à partir de {_money(program.tuition_from, program.tuition_currency)}"
    return line


# --------------------------------------------------------------------------- outils du catalogue

def search_programs(conn: psycopg.Connection, arguments: dict, _context: ToolContext) -> str:
    query = (arguments.get("query") or "").strip()[:100] or None
    school = (arguments.get("school") or "").strip().upper()[:10] or None
    page = programs_service.list_programs(conn, q=query, school=school, size=MAX_LISTED_PROGRAMS)
    lines = []
    if query and not page.items:
        # Aucun résultat pour ce mot-clé : on montre quand même les formations du catalogue.
        lines.append(f"Aucune formation du catalogue ne correspond à « {query} ».")
        page = programs_service.list_programs(conn, school=school, size=MAX_LISTED_PROGRAMS)
        if page.items:
            lines.append("Formations disponibles dans le catalogue :")
    if not page.items:
        return "\n".join(lines) or "Le catalogue ne contient aucune formation active pour cette recherche."
    if not lines:
        lines.append(f"Formations trouvées dans le catalogue officiel ({page.total}) :")
    for program in page.items:
        lines.append(_program_line(program))
        if program.description:
            lines.append(f"  {program.description}")
    return "\n".join(lines)


def program_sheet(conn: psycopg.Connection, arguments: dict, _context: ToolContext) -> str:
    detail = programs_service.get_program_detail(conn, _program_id(arguments))
    lines = [
        f"Formation : {detail.name} — {detail.institution_name} ({detail.school}), code {detail.code}",
        f"Niveau : {_cycle(detail.cycle)} ; diplôme : {detail.degree or 'non précisé'} ; "
        f"durée : {_duration(detail.duration_years)} ; langues d'enseignement : "
        f"{', '.join(detail.teaching_languages) or 'non précisées'}",
    ]
    if detail.description:
        lines.append(f"Description : {detail.description}")
    if detail.career_outcomes:
        lines.append(f"Débouchés : {detail.career_outcomes}")
    if detail.specialties:
        lines.append("Spécialités : " + " ; ".join(s.name for s in detail.specialties))
    if detail.tuition_fees:
        lines += ["Frais officiels :", *_fee_lines(detail.tuition_fees)]
    if detail.admission_requirements:
        lines += ["Conditions officielles :", *_requirement_lines(detail.admission_requirements)]
    if detail.payment_plans:
        lines.append("Modalités de paiement : " + " ; ".join(plan.name for plan in detail.payment_plans))
    return "\n".join(lines)


def tuition(conn: psycopg.Connection, arguments: dict, _context: ToolContext) -> str:
    result = programs_service.get_tuition(conn, _program_id(arguments))
    lines = [f"Frais officiels de « {result.program_name} » ({result.school}) :"]
    lines += _fee_lines(result.fees) or ["- Aucun frais officiel publié et valide aujourd'hui."]
    if result.payment_plans:
        lines.append("Modalités de paiement :")
        for plan in result.payment_plans:
            lines += _plan_lines(plan)
    return "\n".join(lines)


def admission(conn: psycopg.Connection, arguments: dict, _context: ToolContext) -> str:
    result = programs_service.get_admission(conn, _program_id(arguments))
    lines = [f"Conditions officielles pour « {result.program_name} » ({result.school}) :"]
    lines += _requirement_lines(result.requirements) or ["- Aucune condition officielle publiée et valide aujourd'hui."]
    return "\n".join(lines)


def curriculum(conn: psycopg.Connection, arguments: dict, _context: ToolContext) -> str:
    result = programs_service.get_curriculum(conn, _program_id(arguments))
    if not result.curricula:
        return f"Aucun programme d'études publié pour « {result.program_name} » ({result.school})."
    lines = [f"Programme d'études de « {result.program_name} » ({result.school}) :"]
    shown = 0
    for cur in result.curricula:
        title = f"Programme {cur.academic_year} (version {cur.version})"
        if cur.specialty_name:
            title += f" — spécialité {cur.specialty_name}"
        lines.append(f"{title} : {cur.total_credits} crédits au total")
        by_period: dict[tuple[int, int], list[str]] = defaultdict(list)
        for subject in cur.subjects:
            if shown >= MAX_SUBJECTS:
                break
            credits = f" ({subject.credits} ECTS)" if subject.credits else ""
            optional = "" if subject.is_mandatory else ", optionnelle"
            by_period[(subject.study_year, subject.semester)].append(f"{subject.subject_name}{credits}{optional}")
            shown += 1
        for (year, semester), names in sorted(by_period.items()):
            lines.append(f"- Année {year}, semestre {semester} : " + " ; ".join(names))
    if shown >= MAX_SUBJECTS:
        lines.append("(liste raccourcie)")
    return "\n".join(lines)


def compare_programs(conn: psycopg.Connection, arguments: dict, _context: ToolContext) -> str:
    raw_ids = arguments.get("program_ids") or []
    if not isinstance(raw_ids, list) or len(raw_ids) < 2:
        raise ToolError("Il faut au moins deux formations à comparer.")
    blocks = []
    for raw_id in raw_ids[:MAX_COMPARED_PROGRAMS]:
        detail = programs_service.get_program_detail(conn, _program_id({"program_id": raw_id}))
        lines = [
            f"### {detail.name} — {detail.school} (code {detail.code})",
            f"Niveau : {_cycle(detail.cycle)} ; durée : {_duration(detail.duration_years)} ; "
            f"langues : {', '.join(detail.teaching_languages) or 'non précisées'}",
        ]
        tuition_fees = [fee for fee in detail.tuition_fees if fee.fee_type == "tuition"]
        lines += _fee_lines(tuition_fees) or ["- Frais de scolarité : non publiés"]
        lines += _requirement_lines(detail.admission_requirements[:3])
        if detail.career_outcomes:
            lines.append(f"Débouchés : {detail.career_outcomes}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


# --------------------------------------------------------------------------- outil d'action

def request_human(conn: psycopg.Connection, _arguments: dict, context: ToolContext) -> str:
    """Ouvre un relais vers un humain (table handover), une seule fois par conversation."""
    if not context.conversation_id:
        raise ToolError("Conversation inconnue : relais impossible.")
    open_request = conn.execute(
        "SELECT id FROM handover WHERE conversation_id = %s AND status IN ('open', 'assigned') LIMIT 1",
        (context.conversation_id,),
    ).fetchone()
    if open_request:
        return "Une demande de relais est déjà ouverte pour cette conversation : l'équipe de l'école la traitera."
    conn.execute(
        "INSERT INTO handover (reason, conversation_id, context) VALUES ('user_request', %s, %s)",
        (context.conversation_id, Jsonb({"source": "chat", "message": context.message[:500]})),
    )
    return "Demande de relais enregistrée : un membre de l'équipe de l'école reprendra cette conversation."


def _candidate_actor(context: ToolContext) -> Actor:
    if context.actor_role != "candidate" or not context.candidate_id:
        raise ToolError("Connectez-vous avec un compte candidat pour continuer.")
    return Actor(UUID(context.candidate_id), Role.CANDIDATE)


def _set_workflow_state(conn: psycopg.Connection, context: ToolContext, key: str, enabled: bool) -> None:
    if not context.conversation_id:
        return
    if enabled:
        conn.execute(
            "UPDATE conversation SET profile_draft = jsonb_set(profile_draft, %s, 'true'::jsonb, true) "
            "WHERE id = %s",
            ([key], context.conversation_id),
        )
    else:
        conn.execute(
            "UPDATE conversation SET profile_draft = profile_draft - %s WHERE id = %s",
            (key, context.conversation_id),
        )


def _set_preregistration_state(
    conn: psycopg.Connection, context: ToolContext, values: dict[str, Any]
) -> None:
    if not context.conversation_id:
        return
    conn.execute(
        "UPDATE conversation SET profile_draft = jsonb_set("
        "jsonb_set(profile_draft, '{preregistration_workflow_active}', 'true'::jsonb, true), "
        "'{agent_preregistration}', %s::jsonb, true) WHERE id = %s",
        (Jsonb(values), context.conversation_id),
    )


def _clear_workflow_state(conn: psycopg.Connection, context: ToolContext, key: str) -> None:
    if not context.conversation_id:
        return
    conn.execute(
        "UPDATE conversation SET profile_draft = profile_draft - %s WHERE id = %s",
        (key, context.conversation_id),
    )
    if key == "preregistration_workflow_active":
        conn.execute(
            "UPDATE conversation SET profile_draft = profile_draft - 'agent_preregistration' WHERE id = %s",
            (context.conversation_id,),
        )


def _academic_year(messages: list[str]) -> str | None:
    for message in reversed(messages):
        match = re.search(r"\b(20\d{2})\s*[-/]\s*(20\d{2}|\d{2})\b", message)
        if match:
            start = int(match.group(1))
            end = match.group(2)
            end_year = int(end) if len(end) == 4 else (start // 100) * 100 + int(end)
            if end_year == start + 1:
                return f"{start}-{end_year}"
    return None


def _candidate_phone(messages: list[str]) -> str | None:
    pattern = re.compile(
        r"(?:t[eé]l[eé]phone|t[eé]l\b|num[eé]ro|phone|mobile)\D{0,20}?"
        r"(\+?\d[\d\s().-]{6,}\d)",
        re.IGNORECASE,
    )
    for message in reversed(messages):
        match = pattern.search(message)
        if match:
            phone = re.sub(r"\s+", " ", match.group(1)).strip()
            if 8 <= sum(char.isdigit() for char in phone) <= 15:
                return phone
    return None


def _school_level(messages: list[str]) -> str | None:
    levels = (
        (r"baccalaur[eé]at|\bbac\b|terminale", "Baccalauréat"),
        (r"cycle pr[eé]paratoire|\bpr[eé]pa\b", "Cycle préparatoire"),
        (r"\blicence\b|\bbachelor\b", "Licence"),
        (r"\bmaster\b|mast[eè]re", "Master"),
        (r"cycle ing[eé]nieur|niveau ing[eé]nieur", "Cycle ingénieur"),
    )
    for message in reversed(messages):
        normalized = re.sub(r"\s+", " ", message.casefold())
        has_context = re.search(
            r"\b(?:mon niveau|niveau actuel|je suis|j'étudie|j etudie|je prépare|"
            r"je prepare|currently|my level)\b",
            normalized,
        )
        for pattern, label in levels:
            if re.search(pattern, normalized) and (
                has_context or re.fullmatch(rf"\s*(?:en\s+)?(?:{pattern})\s*[.!]?\s*", normalized)
            ):
                return label
    return None


def prepare_preregistration(
    conn: psycopg.Connection, _arguments: dict, context: ToolContext
) -> ToolResult:
    actor = _candidate_actor(context)
    _set_workflow_state(conn, context, "appointment_workflow_active", False)
    messages = [context.message]
    previous = context.workflow_state.get("agent_preregistration")
    previous = previous if isinstance(previous, dict) else {}
    from app.agents.tool_selection import match_programs, normalize

    program_page = programs_service.list_programs(conn, size=100)
    matches = match_programs(messages, [
        CatalogProgram(id=program.id, code=program.code, name=program.name, school=program.school)
        for program in program_page.items
    ])
    program = matches[0] if matches else None
    ambiguous_program = False
    if len(matches) > 1:
        from app.agents.tool_selection import scored_matches
        scores = scored_matches(messages, [
            CatalogProgram(id=item.id, code=item.code, name=item.name, school=item.school)
            for item in program_page.items
        ])
        if len(scores) > 1 and scores[0][0] == scores[1][0]:
            program = None
            ambiguous_program = True
    if program is None and not ambiguous_program and previous.get("program_id"):
        row = conn.execute(
            """
            SELECT p.id, p.code, p.name, i.code AS school
              FROM program p JOIN institution i ON i.id = p.institution_id
             WHERE p.id = %s AND p.is_active
            """,
            (previous["program_id"],),
        ).fetchone()
        if row:
            program = CatalogProgram(
                id=row["id"], code=row["code"], name=row["name"], school=row["school"],
            )

    specialty_id = None
    if program:
        detail = programs_service.get_program_detail(conn, program.id)
        mentioned_specialties = [
            specialty for specialty in detail.specialties
            if normalize(specialty.name) in normalize(context.message)
        ]
        if len(mentioned_specialties) == 1:
            specialty_id = str(mentioned_specialties[0].id)
        elif str(previous.get("program_id") or "") == str(program.id):
            specialty_id = previous.get("specialty_id")

    year = _academic_year(messages) or previous.get("academic_year")
    phone = _candidate_phone(messages) or previous.get("phone")
    level = _school_level(messages) or previous.get("school_level")
    average = previous.get("declared_average")
    match = re.search(
        r"(?:moyenne|average)\D{0,15}(\d{1,2}(?:[.,]\d{1,2})?)",
        context.message,
        re.IGNORECASE,
    )
    if match:
        value = float(match.group(1).replace(",", "."))
        if 0 <= value <= 20:
            average = value
    missing = [
        (program is None, "la formation souhaitée (avec son établissement)"),
        (year is None, "l'année universitaire au format 2026-2027"),
        (phone is None, "votre numéro de téléphone"),
        (level is None, "votre niveau d'études actuel"),
    ]
    next_missing = next((label for absent, label in missing if absent), None)
    if next_missing:
        _set_preregistration_state(conn, context, {
            "program_id": str(program.id) if program else None,
            "specialty_id": specialty_id,
            "academic_year": year,
            "phone": phone,
            "school_level": level,
            "declared_average": average,
        })
        prompt = (
            f"Pour préparer votre préinscription, il me manque {next_missing}. "
            "Posez une seule question courte pour recueillir cette information. "
            "N'enregistrez encore aucune donnée."
        )
        return ToolResult(
            "preparer_preinscription", "workflow", prompt, "start_preregistration"
        )

    args = {
        "program_id": str(program.id),
        "program_name": program.name,
        "specialty_id": specialty_id,
        "academic_year": year,
        "phone": phone,
        "school_level": level,
        "declared_average": average,
    }
    _set_preregistration_state(conn, context, {
        "program_id": str(program.id),
        "specialty_id": specialty_id,
        "academic_year": year,
        "phone": phone,
        "school_level": level,
        "declared_average": average,
    })
    account = conn.execute(
        "SELECT first_name, last_name, email FROM app_user WHERE id = %s AND role = 'candidate'",
        (actor.user_id,),
    ).fetchone()
    if not account:
        raise ToolError("Le compte candidat est introuvable.")
    candidate_name = f"{account['first_name']} {account['last_name']}".strip()
    summary = (
        f"soumettre votre préinscription au nom de {candidate_name} ({account['email']}) "
        f"à « {program.name} »"
    )
    specialty_name = None
    if specialty_id:
        specialty_name = next(
            (specialty.name for specialty in detail.specialties if str(specialty.id) == specialty_id),
            None,
        )
    if specialty_name:
        summary += f", spécialité « {specialty_name} »"
    summary += f" pour {year}, avec le téléphone {phone} et le niveau {level}"
    if average is not None:
        summary += f" (moyenne déclarée : {average:g}/20)"
    summary += ", en utilisant le nom et l'adresse e-mail de votre compte et en consentant au traitement des données"
    return ToolResult(
        "preparer_preinscription",
        "workflow",
        "Récapitulatif à présenter au candidat : "
        f"nom {candidate_name}, e-mail {account['email']}, formation « {program.name} », "
        f"année {year}, téléphone {phone}, niveau {level}"
        + (f", spécialité « {specialty_name} »" if specialty_name else "")
        + (f", moyenne déclarée {average:g}/20." if average is not None else ".")
        + " Le nom et l'adresse e-mail proviennent de son compte candidat. "
        "Présentez les champs fidèlement, puis laissez le backend ajouter la demande de confirmation.",
        "start_preregistration",
        action_arguments=args,
        confirmation_summary=summary,
    )


def submit_preregistration(
    conn: psycopg.Connection, arguments: dict, context: ToolContext
) -> str:
    actor = _candidate_actor(context)
    try:
        data = PreregistrationDraftInput.model_validate({
            key: arguments.get(key)
            for key in (
                "program_id", "specialty_id", "academic_year", "phone", "school_level",
                "declared_average",
            )
        })
    except ValidationError as exc:
        raise ToolError("Les informations de préinscription sont invalides.") from exc
    draft = preregistration_service.create_draft(conn, actor, data)
    submitted = preregistration_service.submit_draft(
        conn, actor, draft.id,
        PreregistrationSubmitRequest(data_processing_consent=True),
    )
    _clear_workflow_state(conn, context, "preregistration_workflow_active")
    return f"Préinscription soumise pour « {submitted.program_name} » ({submitted.academic_year})."


def list_candidate_slots(
    conn: psycopg.Connection, _arguments: dict, context: ToolContext
) -> ToolResult:
    actor = _candidate_actor(context)
    registrations = preregistration_service.list_mine(conn, actor, size=100)
    eligible = [
        item for item in registrations.items
        if item.status in {"submitted", "qcm_completed", "validated", "interview_scheduled"}
    ]
    if not eligible:
        return ToolResult(
            "lister_creneaux", "workflow",
            "Aucune préinscription admissible n'est disponible. Le candidat doit d'abord soumettre "
            "sa préinscription avant de réserver un entretien.",
            "start_preregistration",
        )

    appointment_page = appointment_service.list_appointments(conn, actor, size=100)
    booked_ids = {
        item.preregistration_id for item in appointment_page.items
        if item.status in {"proposed", "confirmed"}
    }
    preregistration = next((item for item in eligible if item.id not in booked_ids), None)
    if preregistration is None:
        return ToolResult(
            "lister_creneaux", "workflow",
            "Toutes les préinscriptions admissibles ont déjà un rendez-vous actif.",
            "start_preregistration",
        )

    _clear_workflow_state(conn, context, "preregistration_workflow_active")
    page = appointment_service.list_slots(conn, actor, size=50)
    if not page.items:
        _set_workflow_state(conn, context, "appointment_workflow_active", False)
        return ToolResult(
            "lister_creneaux", "workflow",
            "Aucun créneau futur n'est actuellement disponible. Invitez le candidat à réessayer plus tard.",
            "start_preregistration",
        )
    _set_workflow_state(conn, context, "appointment_workflow_active", True)
    lines = [
        f"{index}. {slot.starts_at:%d/%m/%Y à %H:%M} — {slot.interviewer_name}"
        + (f" — {slot.location_or_link}" if slot.location_or_link else "")
        for index, slot in enumerate(page.items, 1)
    ]
    lines.append(
        "Demandez au candidat de choisir un numéro. Aucun rendez-vous n'est encore réservé."
    )
    return ToolResult(
        "lister_creneaux", "workflow",
        f"Préinscription concernée : « {preregistration.program_name} ».\n"
        + "\n".join(lines),
        "start_preregistration",
    )


def prepare_appointment(
    conn: psycopg.Connection, _arguments: dict, context: ToolContext
) -> ToolResult:
    actor = _candidate_actor(context)
    selection = re.search(r"\b(?:slot\s*)?(\d+)(?:er|e|eme|ème)?\b", context.message.casefold())
    if selection:
        slot_number = int(selection.group(1))
    else:
        from app.agents.tool_selection import normalize
        normalized = normalize(context.message)
        words_to_numbers = {"premier": 1, "premiere": 1, "first": 1, "deuxieme": 2,
                            "seconde": 2, "second": 2, "third": 3, "troisieme": 3}
        slot_number = next(
            (number for word, number in words_to_numbers.items()
             if re.search(rf"\b{word}\b", normalized)),
            0,
        )
    page = appointment_service.list_slots(conn, actor, size=50)
    registrations = preregistration_service.list_mine(conn, actor, size=100)
    appointment_page = appointment_service.list_appointments(conn, actor, size=100)
    booked_ids = {
        item.preregistration_id for item in appointment_page.items
        if item.status in {"proposed", "confirmed"}
    }
    preregistration = next((
        item for item in registrations.items
        if item.status in {"submitted", "qcm_completed", "validated", "interview_scheduled"}
        and item.id not in booked_ids
    ), None)
    if preregistration is None:
        _set_workflow_state(conn, context, "appointment_workflow_active", False)
        return ToolResult(
            "preparer_rendezvous", "workflow",
            "Aucune préinscription admissible sans rendez-vous actif n'est disponible.",
            "start_preregistration",
        )
    if not page.items:
        _set_workflow_state(conn, context, "appointment_workflow_active", False)
        return ToolResult(
            "preparer_rendezvous", "workflow",
            "Aucun créneau futur n'est encore disponible. Demandez au candidat de réessayer plus tard.",
            "start_preregistration",
        )
    if slot_number < 1 or slot_number > len(page.items):
        lines = [
            f"{index}. {slot.starts_at:%d/%m/%Y à %H:%M} — {slot.interviewer_name}"
            + (f" — {slot.location_or_link}" if slot.location_or_link else "")
            for index, slot in enumerate(page.items, 1)
        ]
        return ToolResult(
            "preparer_rendezvous", "workflow",
            "Le choix n'est pas clair ou le créneau choisi n'est plus disponible. "
            "Demandez au candidat de choisir un numéro parmi ces créneaux actualisés :\n"
            + "\n".join(lines),
            "start_preregistration",
        )
    slot = page.items[slot_number - 1]
    summary = (
        f"réserver le rendez-vous pour « {preregistration.program_name} » le "
        f"{slot.starts_at:%d/%m/%Y à %H:%M} avec {slot.interviewer_name}"
    )
    return ToolResult(
        "preparer_rendezvous",
        "workflow",
        f"Créneau choisi : {slot.starts_at:%d/%m/%Y à %H:%M}, "
        f"{slot.interviewer_name}"
        + (f", {slot.location_or_link}" if slot.location_or_link else "")
        + f", pour « {preregistration.program_name} ». Présentez ce récapitulatif fidèlement; "
        "ne réservez rien avant la confirmation explicite ajoutée par le backend.",
        "start_preregistration",
        action_arguments={
            "preregistration_id": str(preregistration.id),
            "slot_id": str(slot.id),
        },
        confirmation_summary=summary,
    )


def book_appointment(conn: psycopg.Connection, arguments: dict, context: ToolContext) -> str:
    actor = _candidate_actor(context)
    result = appointment_service.create_appointment(
        conn,
        actor,
        AppointmentCreate(
            preregistration_id=UUID(arguments["preregistration_id"]),
            slot_id=UUID(arguments["slot_id"]),
        ),
    )
    _set_workflow_state(conn, context, "appointment_workflow_active", False)
    return (
        f"Rendez-vous réservé pour le {result.starts_at:%d/%m/%Y à %H:%M} avec "
        f"{result.interviewer_name}. Son statut est « {result.status} »; le candidat "
        "peut le confirmer depuis son espace candidat."
    )


# --------------------------------------------------------------------------- registre

TOOLS: dict[str, Tool] = {tool.name: tool for tool in (
    Tool("rechercher_formations",
         "Lister les formations du catalogue, filtrées par domaine ou mot-clé et/ou par école.",
         '{"tool": "rechercher_formations", "query": "mot-clé ou null", "school": "code école ou null"}',
         "catalog", "explain_program", search_programs),
    Tool("fiche_formation",
         "Présenter une formation : niveau, durée, langues, débouchés, spécialités, frais et conditions.",
         '{"tool": "fiche_formation", "program_code": "CODE"}',
         "catalog", "explain_program", program_sheet),
    Tool("frais_scolarite",
         "Frais officiels d'une formation et modalités de paiement.",
         '{"tool": "frais_scolarite", "program_code": "CODE"}',
         "catalog", "explain_program", tuition),
    Tool("conditions_admission",
         "Conditions d'admission et prérequis officiels d'une formation.",
         '{"tool": "conditions_admission", "program_code": "CODE"}',
         "catalog", "explain_program", admission),
    Tool("programme_etudes",
         "Matières, semestres et crédits d'une formation.",
         '{"tool": "programme_etudes", "program_code": "CODE"}',
         "catalog", "explain_program", curriculum),
    Tool("comparer_formations",
         "Comparer deux ou trois formations (durée, langues, frais, conditions, débouchés).",
         '{"tool": "comparer_formations", "program_codes": ["CODE1", "CODE2"]}',
         "catalog", "compare_programs", compare_programs),
    Tool("relais_humain",
         "Transmettre la conversation à un membre de l'équipe quand l'étudiant demande une personne.",
         '{"tool": "relais_humain"}',
         "action", "handover_human", request_human,
         confirmation_fr="transmettre cette conversation à un membre de l'équipe de l'école",
         confirmation_en="pass this conversation to a member of the school team"),
    Tool("preparer_preinscription",
         "Recueillir progressivement les informations manquantes de préinscription et préparer un récapitulatif.",
         '{"tool": "preparer_preinscription"}',
         "workflow", "start_preregistration", prepare_preregistration,
         allowed_roles=frozenset({"candidate"})),
    Tool("soumettre_preinscription",
         "Soumettre les informations de préinscription déjà récapitulées et confirmées.",
         '{"tool": "soumettre_preinscription"}',
         "action", "start_preregistration", submit_preregistration,
         allowed_roles=frozenset({"candidate"})),
    Tool("lister_creneaux",
         "Afficher les créneaux futurs disponibles pour un candidat ayant soumis sa préinscription.",
         '{"tool": "lister_creneaux"}',
         "workflow", "start_preregistration", list_candidate_slots,
         allowed_roles=frozenset({"candidate"})),
    Tool("preparer_rendezvous",
         "Préparer une réservation après le choix explicite d'un créneau par le candidat.",
         '{"tool": "preparer_rendezvous"}',
         "workflow", "start_preregistration", prepare_appointment,
         allowed_roles=frozenset({"candidate"})),
    Tool("reserver_rendezvous",
         "Enregistrer la réservation du créneau récapitulé et confirmé par le candidat.",
         '{"tool": "reserver_rendezvous"}',
         "action", "start_preregistration", book_appointment,
         allowed_roles=frozenset({"candidate"})),
)}

PROGRAM_TOOLS = {"fiche_formation", "frais_scolarite", "conditions_admission", "programme_etudes"}


def execute(call: ToolCall, conn: psycopg.Connection, context: ToolContext) -> ToolResult:
    tool = TOOLS.get(call.name)
    if tool is None:
        raise ToolError(f"Outil inconnu : {call.name}")
    output = tool.run(conn, call.arguments, context)
    if isinstance(output, ToolResult):
        result = output
    else:
        result = ToolResult(name=tool.name, kind=tool.kind, text=output.strip(), next_action=tool.next_action)
    if len(result.text) > MAX_TOOL_TEXT:
        result.text = result.text[:MAX_TOOL_TEXT].rstrip() + "\n(résultat raccourci)"
    return result
