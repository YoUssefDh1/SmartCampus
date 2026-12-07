"""Outils métier de l'agent (SA-62).

Chaque outil enveloppe une fonction qui existe déjà dans le Backend (catalogue
officiel, relais humain). L'agent choisit l'outil (`tool_selection.py`), le Backend
l'exécute ici, puis le résultat est donné au LLM sous forme de texte pour qu'il
rédige la suite de la réponse.

Règle : les chiffres officiels (frais, conditions, programme) viennent toujours de
la base (vues v_official_*, via programs_service), jamais du modèle.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from app.schemas.catalog import CYCLE_LABELS
from app.services import programs_service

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


@dataclass(frozen=True)
class ToolResult:
    name: str
    kind: str
    text: str
    next_action: str


EVERYONE = frozenset({"guest", "candidate"})


@dataclass(frozen=True)
class Tool:
    name: str
    description: str  # lue par le LLM quand il choisit l'outil
    arguments: str    # forme des arguments attendue du LLM
    kind: str         # « catalog » (lecture des données officielles) ou « action » (écrit en base)
    next_action: str  # valeur de message.next_action quand l'outil est utilisé
    run: Callable[[psycopg.Connection, dict, ToolContext], str]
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
    # Une future préinscription s'ajoutera ici en action réservée aux candidats :
    #   Tool("creer_preinscription", …, "action", "start_preregistration", …,
    #        allowed_roles=frozenset({"candidate"}), confirmation_fr="créer votre préinscription en …")
)}

PROGRAM_TOOLS = {"fiche_formation", "frais_scolarite", "conditions_admission", "programme_etudes"}


def execute(call: ToolCall, conn: psycopg.Connection, context: ToolContext) -> ToolResult:
    tool = TOOLS.get(call.name)
    if tool is None:
        raise ToolError(f"Outil inconnu : {call.name}")
    text = tool.run(conn, call.arguments, context).strip()
    if len(text) > MAX_TOOL_TEXT:
        text = text[:MAX_TOOL_TEXT].rstrip() + "\n(résultat raccourci)"
    return ToolResult(name=tool.name, kind=tool.kind, text=text, next_action=tool.next_action)
