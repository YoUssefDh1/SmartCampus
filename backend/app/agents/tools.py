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
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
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
MAX_OVERVIEW_PROGRAMS = 40      # « aucun résultat » : tout le catalogue, une ligne par formation
MAX_DESCRIPTION_CHARS = 220     # les présentations officielles sont longues : l'agent en lit le début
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
    institution_name: str = ""  # « Institut International de Technologie » : reconnu comme l'école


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
    language: str = "fr"                 # langue des messages écrits par le Backend (« fr » ou « en »)


@dataclass(frozen=True)
class ToolResult:
    name: str
    kind: str
    text: str
    next_action: str
    action_arguments: dict[str, Any] | None = None
    confirmation_summary: str | None = None
    # SA-76 : réponse écrite par le Backend, envoyée telle quelle au candidat (sans LLM).
    reply: str | None = None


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


TUITION_NOT_PUBLISHED = (
    "- Frais de scolarité : NON PUBLIÉS dans le catalogue officiel (à demander à l'école). Le coût de la "
    "formation n'est donc pas connu : les montants ci-dessous sont seulement des frais d'inscription ou de "
    "dossier."
)


def _official_fee_lines(fees) -> list[str]:
    """Frais publiés ; si seuls des frais d'inscription ou de dossier le sont, on le dit clairement :
    sinon le modèle présente « 800 TND de frais d'inscription » comme le prix de la formation."""
    lines = _fee_lines(fees)
    if lines and not any(fee.fee_type == "tuition" for fee in fees):
        lines.insert(0, TUITION_NOT_PUBLISHED)  # en tête : le modèle suit surtout la première ligne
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

NO_MATCHING_PROGRAM = "Aucune formation du catalogue ne correspond"


_CYCLE_EN = {"preparatory": "Preparatory cycle", "engineering": "Engineering cycle", "bachelor": "Bachelor's degree",
             "master": "Master's degree", "other": "Other"}
_TEACHING_LANGUAGES = {"fr": ("français", "French"), "en": ("anglais", "English"), "ar": ("arabe", "Arabic")}


def _list_item(program, english: bool) -> str:
    """« - Bachelor in Business Administration (BBA) : Licence, 3 ans, en anglais ; frais … »
    Le nom est celui du catalogue, jamais traduit."""
    code = str(getattr(program.cycle, "value", program.cycle))
    cycle = _CYCLE_EN.get(code, code) if english else _cycle(code)
    details = [cycle]
    if program.duration_years:
        details.append(f"{program.duration_years} year{'s' if program.duration_years > 1 else ''}" if english
                       else _duration(program.duration_years))
    languages = [_TEACHING_LANGUAGES.get(code, (code, code))[1 if english else 0]
                 for code in program.teaching_languages]
    if languages:
        details.append(("taught in " if english else "en ") + (" / ".join(languages)))
    name = program.name if f"({program.code})" in program.name else f"{program.name} ({program.code})"
    line = f"- {name} : {', '.join(details)}"
    if program.tuition_from is not None:
        amount = _money(program.tuition_from, program.tuition_currency)
        line += f" ; tuition from {amount}" if english else f" ; frais de scolarité à partir de {amount}"
    return line


def program_list_reply(items, *, query: str | None, school: str | None, no_match: bool, total: int,
                       language: str) -> str:
    """Réponse écrite par le Backend à « quelles formations propose l'ISB ? » : la liste exacte du
    catalogue (noms officiels, aucune formation oubliée ni ajoutée), regroupée par école."""
    english = language == "en"
    if no_match:
        # « Avez-vous une formation en astronomie ? » : la réponse est non. Toute la liste n'y
        # répond pas ; l'étudiant peut la demander.
        if school:
            return (f"{school} has no program matching “{query}” in the official catalog. I can list "
                    f"the programs offered by {school}, or look for another field." if english
                    else f"{school} ne propose aucune formation correspondant à « {query} » dans le catalogue "
                         f"officiel. Je peux vous donner la liste des formations de {school}, ou chercher un "
                         "autre domaine.")
        return (f"None of our programs matches “{query}” in the official catalog. I can list all our "
                "programs, or look for another field." if english
                else f"Aucune de nos formations ne correspond à « {query} » dans le catalogue officiel. Je "
                     "peux vous donner la liste de nos formations, ou chercher un autre domaine.")
    lines = []
    if query:
        lines.append(f"Programs related to “{query}” ({total}):" if english
                     else f"Formations en lien avec « {query} » ({total}) :")
    else:
        lines.append(f"Our programs ({total}):" if english else f"Nos formations ({total}) :")
    by_school: dict[str, list] = {}
    for program in items:
        by_school.setdefault(program.school, []).append(program)
    for code, programs in by_school.items():
        name = programs[0].institution_name
        lines.append(f"\n{code}" + (f" — {name}" if name else "") + " :")
        lines += [_list_item(program, english) for program in programs]
    if total > len(items):
        lines.append(f"\n({len(items)} of {total} programs shown.)" if english
                     else f"\n({len(items)} formations affichées sur {total}.)")
    lines.append("\nI can give you the details, fees or admission requirements of any of these programs." if english
                 else "\nJe peux vous donner la fiche, les frais ou les conditions d'admission de l'une de ces "
                      "formations.")
    if school and not query:
        lines[0] = (f"Programs offered by {school} ({total}):" if english
                    else f"Formations proposées par {school} ({total}) :")
    return "\n".join(lines)


def search_programs(conn: psycopg.Connection, arguments: dict, context: ToolContext) -> ToolResult:
    query = (arguments.get("query") or "").strip()[:100] or None
    school = (arguments.get("school") or "").strip().upper()[:10] or None
    # Toutes les formations trouvées, pas seulement les premières : « les formations de l'ISB »
    # doit donner la liste complète. Les présentations ne sont ajoutées que si la liste est courte.
    page = programs_service.list_programs(conn, q=query, school=school, size=MAX_OVERVIEW_PROGRAMS)
    lines = []
    overview = page.total > MAX_LISTED_PROGRAMS
    no_match = bool(query and not page.items)
    if no_match:
        # Aucun résultat pour ce mot-clé : on montre quand même tout le catalogue (sans les présentations).
        lines.append(f"{NO_MATCHING_PROGRAM} à « {query} ».")
        page = programs_service.list_programs(conn, school=school, size=MAX_OVERVIEW_PROGRAMS)
        overview = True
        if page.items:
            lines.append("Formations disponibles dans le catalogue :")
    if not page.items:
        text = "\n".join(lines) or "Le catalogue ne contient aucune formation active pour cette recherche."
        return ToolResult("rechercher_formations", "catalog", text, "explain_program")
    if not lines:
        lines.append(f"Formations trouvées dans le catalogue officiel ({page.total}) :")
    for program in page.items:
        lines.append(_program_line(program))
        if program.description and not overview:
            lines.append(f"  {_shorten(program.description, MAX_DESCRIPTION_CHARS)}")
    if page.total > len(page.items):
        lines.append(f"(Liste partielle : {len(page.items)} formations affichées sur {page.total}. "
                     "Le dire à l'étudiant et lui proposer de préciser l'école ou le domaine.)")
    # `text` va au LLM quand la question demande plus qu'une liste ; `reply` est la liste écrite
    # par le Backend, utilisée quand l'étudiant demande simplement quelles formations existent.
    reply = program_list_reply(page.items, query=query, school=school, no_match=no_match, total=page.total,
                               language=context.language)
    return ToolResult("rechercher_formations", "catalog", "\n".join(lines), "explain_program", reply=reply)


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def program_sheet(conn: psycopg.Connection, arguments: dict, _context: ToolContext) -> str:
    detail = programs_service.get_program_detail(conn, _program_id(arguments))
    lines = [
        f"Formation : {detail.name} — {detail.institution_name} ({detail.school}), code {detail.code}",
        f"Niveau : {_cycle(detail.cycle)} ; diplôme : {detail.degree or 'non précisé'} ; "
        f"durée : {_duration(detail.duration_years)} ; langues d'enseignement : "
        f"{', '.join(detail.teaching_languages) or 'non précisées'}",
    ]
    # Données officielles d'abord, textes longs ensuite : si le résultat dépasse MAX_TOOL_TEXT,
    # seule la fin de la présentation est coupée, jamais les frais ni les conditions.
    if detail.specialties:
        lines.append("Spécialités : " + " ; ".join(s.name for s in detail.specialties))
    if detail.tuition_fees:
        lines += ["Frais officiels :", *_official_fee_lines(detail.tuition_fees)]
    else:
        lines.append("Frais officiels : aucun frais publié et valide aujourd'hui.")
    if detail.admission_requirements:
        lines += ["Conditions officielles :", *_requirement_lines(detail.admission_requirements)]
    if detail.payment_plans:
        lines.append("Modalités de paiement : " + " ; ".join(plan.name for plan in detail.payment_plans))
    if detail.description:
        lines.append(f"Description : {detail.description}")
    if detail.career_outcomes:
        lines.append(f"Débouchés : {detail.career_outcomes}")
    return "\n".join(lines)


def no_fees_reply(program_name: str, school: str, language: str) -> str:
    """Réponse écrite par le Backend quand rien n'est publié : le modèle, lui, a déjà inventé des
    montants et d'autres formations de l'école pour « aider à planifier le budget »."""
    if language == "en":
        return (f"No fees are published for “{program_name}” ({school}) in the official catalog: neither "
                f"tuition nor registration fees. To find out the cost, please contact {school} directly.\n\n"
                "I can give you the details or the admission requirements of this program.")
    return (f"Aucun frais n'est publié pour « {program_name} » ({school}) dans le catalogue officiel : ni frais "
            f"de scolarité, ni frais d'inscription. Pour connaître le coût, contactez directement {school}.\n\n"
            "Je peux vous donner la fiche ou les conditions d'admission de cette formation.")


def tuition(conn: psycopg.Connection, arguments: dict, context: ToolContext) -> str | ToolResult:
    result = programs_service.get_tuition(conn, _program_id(arguments))
    lines = [f"Frais officiels de « {result.program_name} » ({result.school}) :"]
    fee_lines = _official_fee_lines(result.fees)
    if not fee_lines and not result.payment_plans:
        lines.append("- Aucun frais officiel publié et valide aujourd'hui.")
        return ToolResult("frais_scolarite", "catalog", "\n".join(lines), "explain_program",
                          reply=no_fees_reply(result.program_name, result.school, context.language))
    lines += fee_lines or ["- Aucun frais officiel publié et valide aujourd'hui."]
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


# --------------------------------------------------------------------------- parcours guidés (SA-76)
#
# La préinscription et la réservation d'un entretien se font en plusieurs messages.
# Ces étapes ne passent PAS par le LLM : le Backend écrit lui-même chaque question,
# le récapitulatif et le résultat (ToolResult.reply). Un petit modèle local oublie
# sinon la consigne, répond à côté avec les documents du RAG ou recopie son prompt.
# Ce qui a déjà été recueilli est gardé dans conversation.profile_draft.

PREREGISTRATION_ACTIVE = "preregistration_workflow_active"
APPOINTMENT_ACTIVE = "appointment_workflow_active"
PREREGISTRATION_STATE = "agent_preregistration"
APPOINTMENT_STATE = "agent_appointment"
# Orientation (agents/orientation.py) : questions sur le profil, puis recommandations.
ORIENTATION_ACTIVE = "orientation_workflow_active"
ORIENTATION_STATE = "agent_orientation"
# Action refusée au récapitulatif, gardée quelques minutes : « en fait oui » la reprend.
CANCELLED_ACTION = "agent_cancelled_action"
WORKFLOW_KEYS = (PREREGISTRATION_ACTIVE, APPOINTMENT_ACTIVE, PREREGISTRATION_STATE, APPOINTMENT_STATE,
                 ORIENTATION_ACTIVE, ORIENTATION_STATE, CANCELLED_ACTION)

ELIGIBLE_PREREGISTRATION_STATUSES = {"submitted", "qcm_completed", "validated", "interview_scheduled"}
MAX_LISTED_SLOTS = 10
TUNIS = timezone(timedelta(hours=1))  # heure de Tunis (UTC+1, pas d'heure d'été)
APPOINTMENT_STATUS_LABELS = {
    "fr": {"proposed": "proposé", "confirmed": "confirmé"},
    "en": {"proposed": "proposed", "confirmed": "confirmed"},
}


def _say(context: ToolContext, fr: str, en: str) -> str:
    return en if context.language == "en" else fr


def _when(context: ToolContext, moment: datetime) -> str:
    local = moment.astimezone(TUNIS)
    return _say(context, f"{local:%d/%m/%Y à %Hh%M}", f"{local:%d/%m/%Y at %H:%M}")


def _set_workflow_state(conn: psycopg.Connection, context: ToolContext, key: str, enabled: bool) -> None:
    if not context.conversation_id:
        return
    if enabled:
        conn.execute(
            "UPDATE conversation SET profile_draft = jsonb_set(coalesce(profile_draft, '{}'::jsonb), %s, "
            "'true'::jsonb, true) WHERE id = %s",
            ([key], context.conversation_id),
        )
    else:
        _clear_workflow_state(conn, context, key)


def _save_workflow(conn: psycopg.Connection, context: ToolContext, active_key: str, state_key: str,
                   values: dict[str, Any]) -> None:
    """Parcours actif + valeurs recueillies, dans le profile_draft de la conversation."""
    if not context.conversation_id:
        return
    conn.execute(
        "UPDATE conversation SET profile_draft = jsonb_set(jsonb_set(coalesce(profile_draft, '{}'::jsonb), "
        "%s, 'true'::jsonb, true), %s, %s::jsonb, true) WHERE id = %s",
        ([active_key], [state_key], Jsonb(values), context.conversation_id),
    )


def _clear_workflow_state(conn: psycopg.Connection, context: ToolContext, key: str) -> None:
    if not context.conversation_id:
        return
    state_key = {PREREGISTRATION_ACTIVE: PREREGISTRATION_STATE, APPOINTMENT_ACTIVE: APPOINTMENT_STATE,
                 ORIENTATION_ACTIVE: ORIENTATION_STATE}.get(key)
    conn.execute(
        "UPDATE conversation SET profile_draft = profile_draft - %s - %s WHERE id = %s",
        (key, state_key or key, context.conversation_id),
    )


def deactivate(conn: psycopg.Connection, context: ToolContext, *keys: str) -> None:
    """Met un parcours en pause sans perdre ce qui a été recueilli : un seul parcours actif."""
    if context.conversation_id and keys:
        conn.execute("UPDATE conversation SET profile_draft = profile_draft - %s::text[] WHERE id = %s",
                     (list(keys), context.conversation_id))


def remember_cancelled_action(conn: psycopg.Connection, context: ToolContext, tool: str,
                              arguments: dict[str, Any], summary: str) -> None:
    if not context.conversation_id:
        return
    conn.execute(
        "UPDATE conversation SET profile_draft = jsonb_set(coalesce(profile_draft, '{}'::jsonb), %s, "
        "jsonb_build_object('tool', %s::text, 'arguments', %s::jsonb, 'summary', %s::text, "
        "'cancelled_at', now()), true) WHERE id = %s",
        ([CANCELLED_ACTION], tool, Jsonb(arguments), summary, context.conversation_id),
    )


def forget_cancelled_action(conn: psycopg.Connection, context: ToolContext) -> None:
    if context.conversation_id:
        conn.execute("UPDATE conversation SET profile_draft = profile_draft - %s WHERE id = %s",
                     (CANCELLED_ACTION, context.conversation_id))


def recently_cancelled_action(workflow_state: dict, minutes: int) -> dict[str, Any] | None:
    """Action refusée il y a moins de `minutes` minutes, ou None."""
    cancelled = workflow_state.get(CANCELLED_ACTION)
    if not isinstance(cancelled, dict) or cancelled.get("tool") not in TOOLS:
        return None
    try:
        at = datetime.fromisoformat(str(cancelled.get("cancelled_at")))
    except ValueError:
        return None
    if at.tzinfo is None or datetime.now(timezone.utc) - at > timedelta(minutes=minutes):
        return None
    return cancelled


def _state(context: ToolContext, key: str) -> dict[str, Any]:
    value = context.workflow_state.get(key)
    return dict(value) if isinstance(value, dict) else {}


def workflow_language(workflow_state: dict, detected: str) -> str:
    """Langue des messages du parcours : celle du message s'il est clair, sinon celle du parcours.

    « 2026-2027 », « bac » ou « 2 » ne disent rien de la langue : on garde celle du début."""
    if detected in {"fr", "en"}:
        return detected
    for key in (PREREGISTRATION_STATE, APPOINTMENT_STATE, ORIENTATION_STATE):
        state = workflow_state.get(key)
        if isinstance(state, dict) and state.get("language") in {"fr", "en"}:
            return state["language"]
    return "fr"


# --------------------------------------------------------------------------- lecture des réponses

_YEAR_RANGE = re.compile(r"\b(20\d{2})\s*[-/–]\s*(20\d{2}|\d{2})\b")
_SINGLE_YEAR = re.compile(r"^\D{0,30}?\b(20\d{2})\b\D{0,20}$")
_PHONE = re.compile(r"\+?\d[\d\s().-]{6,}\d")
_PHONE_KEYWORD = re.compile(r"t[eé]l|num[eé]ro|phone|mobile|portable|gsm", re.IGNORECASE)
_NUMBER = r"(\d{1,2}(?:[.,]\d{1,2})?)"
_AVERAGE_KEYWORD = re.compile(rf"(?:moyenne|average|moy)\D{{0,15}}{_NUMBER}", re.IGNORECASE)
_BARE_AVERAGE = re.compile(rf"^\D{{0,25}}?{_NUMBER}\s*(?:/\s*20)?\D{{0,10}}$")
_SKIP_AVERAGE = re.compile(
    r"^(?:non|no|nope|passer|passe|skip|pass|aucune|none|pas de moyenne|je ne sais pas|je sais pas|"
    r"je prefere ne pas|je ne prefere pas|pas maintenant|plus tard|i don t know|rather not|la|laa)$"
)
_LEVEL_CONTEXT = re.compile(
    r"\b(?:mon niveau|niveau|je suis|j etudie|je prepare|je fais|actuellement|j ai fini|j ai termine|"
    r"j ai eu|j ai obtenu|je viens d avoir|diplome d?|currently|my level|i am|i m|i finished|i have|i got)\b"
)
_LEVELS = (
    (r"\bbac(?:calaureat)?\b|\bterminale\b|high school", "Baccalauréat"),
    (r"cycle preparatoire|\bprepa\b|preparatory", "Cycle préparatoire"),
    (r"\blicence\b|\bbachelor\b|undergraduate", "Licence"),
    (r"\bmastere?\b|\bmaster s?\b", "Master"),
    (r"cycle ingenieur|\bingenieur\b|engineering", "Cycle ingénieur"),
)
_QUESTION_START = re.compile(
    r"^(?:what|why|how|which|when|who|quoi|que|qu|quel\w*|comment|pourquoi|combien|est ce|c est quoi|"
    r"chnowa|chneya|kifech|9adech)\b"
)
_FILLER = re.compile(
    r"^(?:ok|okay|oui|yes|non|no|merci|thanks|thank you|d accord|bonjour|bonsoir|hello|salut|hi|rien|"
    r"je sais pas|je ne sais pas|aucune idee|i don t know|what else|autre chose|et alors|euh|hmm)$"
)
# « 2e année licence », « master 1 » : le détail de l'année d'études est gardé tel quel.
_STUDY_DETAIL = re.compile(r"\d|\b(?:annee|year|semestre|semester)\b")
_ORDINALS = {"premier": 1, "premiere": 1, "first": 1, "deuxieme": 2, "second": 2, "seconde": 2,
             "troisieme": 3, "third": 3, "quatrieme": 4, "fourth": 4, "cinquieme": 5, "fifth": 5}


def _plain(text: str) -> str:
    from app.agents.tool_selection import normalize

    return " ".join(re.findall(r"\w+", normalize(text)))


def _looks_like_a_question(message: str) -> bool:
    return "?" in message or bool(_QUESTION_START.match(_plain(message)))


def _parse_year(message: str, awaiting: bool) -> tuple[str | None, bool]:
    """(année « 2026-2027 », réponse invalide ?)."""
    match = _YEAR_RANGE.search(message)
    if match:
        start, end = int(match.group(1)), match.group(2)
        end_year = int(end) if len(end) == 4 else (start // 100) * 100 + int(end)
        return (f"{start}-{end_year}", False) if end_year == start + 1 else (None, True)
    if awaiting:
        single = _SINGLE_YEAR.match(message.strip())
        if single:
            start = int(single.group(1))
            return f"{start}-{start + 1}", False
        return None, bool(re.search(r"\d", message)) and not _looks_like_a_question(message)
    return None, False


def _parse_phone(message: str, awaiting: bool) -> tuple[str | None, bool]:
    """(téléphone, numéro invalide ?). Sans la question en cours, il faut un mot comme « téléphone »."""
    if not awaiting and not _PHONE_KEYWORD.search(message):
        return None, False
    invalid = False
    for match in _PHONE.finditer(message):
        phone = re.sub(r"\s+", " ", match.group(0)).strip()
        if _YEAR_RANGE.fullmatch(phone):
            continue
        if 8 <= sum(char.isdigit() for char in phone) <= 15:
            return phone, False
        invalid = True
    if awaiting and not invalid:
        invalid = bool(re.search(r"\d", message))
    return None, invalid


def _parse_level(message: str, awaiting: bool) -> str | None:
    plain = _plain(message)
    label = next((label for pattern, label in _LEVELS if re.search(pattern, plain)), None)
    if label and (_LEVEL_CONTEXT.search(plain) or (awaiting and not _STUDY_DETAIL.search(plain))):
        return label  # « bac », « je suis en licence », « j'ai fini mon baccalauréat »
    if (awaiting and not _looks_like_a_question(message) and not _FILLER.match(plain)
            and re.search(r"[^\W\d_]{3,}", message)):
        # Réponse détaillée (« 2e année licence informatique ») : gardée telle quelle.
        text = re.sub(r"\s+", " ", message).strip(" .!")
        if 2 <= len(text) <= 150:
            return text[0].upper() + text[1:]
    return None


def _parse_average(message: str, awaiting: bool) -> tuple[float | None, bool, bool]:
    """(moyenne, refus de la donner ?, valeur invalide ?)."""
    match = _AVERAGE_KEYWORD.search(message) or (_BARE_AVERAGE.match(message.strip()) if awaiting else None)
    if match:
        value = float(match.group(1).replace(",", "."))
        return (value, False, False) if 0 <= value <= 20 else (None, False, True)
    if awaiting and _SKIP_AVERAGE.match(_plain(message)):
        return None, True, False
    return None, False, False


def _grade(value: float, language: str) -> str:
    """14.5 -> « 14,5 » en français."""
    text = f"{value:g}"
    return text if language == "en" else text.replace(".", ",")


def skips_optional_question(workflow_state: dict, message: str) -> bool:
    """« non » à la question facultative de la moyenne veut dire « je passe », pas « j'annule ».
    De même pour l'orientation : « non » à « avez-vous un objectif ? » ne l'arrête pas."""
    state = workflow_state.get(PREREGISTRATION_STATE)
    if (isinstance(state, dict) and state.get("awaiting") == "declared_average"
            and _SKIP_AVERAGE.match(_plain(message)) is not None):
        return True
    orientation_state = workflow_state.get(ORIENTATION_STATE)
    if (workflow_state.get(ORIENTATION_ACTIVE) and isinstance(orientation_state, dict)
            and orientation_state.get("awaiting") not in {None, "level"}):
        from app.agents import orientation

        return orientation.is_skip(message)
    return False


# --------------------------------------------------------------------------- préinscription

PREREGISTRATION_FIELDS = ("program", "academic_year", "phone", "school_level", "declared_average")
_PROGRAM_CHANGE = re.compile(r"\b(?:formation|programme|program|filiere|plutot|instead|changer|change)\b")


def _open_programs(conn: psycopg.Connection) -> list[CatalogProgram]:
    page = programs_service.list_programs(conn, size=100)
    return [CatalogProgram(id=p.id, code=p.code, name=p.name, school=p.school,
                           institution_name=p.institution_name) for p in page.items]


def _find_program(message: str, catalog: list[CatalogProgram],
                  awaiting: bool) -> tuple[CatalogProgram | None, bool]:
    """(formation reconnue, plusieurs formations possibles ?)."""
    from app.agents.tool_selection import scored_matches

    scored = scored_matches([message], catalog)
    if scored:
        if len(scored) > 1 and scored[0][0] == scored[1][0]:
            return None, True
        return scored[0][1], False
    if awaiting:
        choice = re.fullmatch(r"\D{0,20}?(\d{1,2})\D{0,15}", message.strip())
        number = int(choice.group(1)) if choice else _ordinal(message)
        if 1 <= number <= len(catalog):
            return catalog[number - 1], False
    return None, False


def _ordinal(message: str) -> int:
    plain = _plain(message)
    return next((number for word, number in _ORDINALS.items() if re.search(rf"\b{word}\b", plain)), 0)


def _academic_year_example() -> str:
    today = date.today()
    start = today.year if today.month >= 9 else today.year - 1
    return f"{start + 1}-{start + 2}"


def _program_label(program: CatalogProgram) -> str:
    return f"{program.name} — {program.institution_name or program.school}"


def _preregistration_question(field: str, context: ToolContext, catalog: list[CatalogProgram]) -> str:
    if field == "program":
        choices = "\n".join(f"{index}. {_program_label(program)}" for index, program in enumerate(catalog, 1))
        return _say(
            context,
            f"Pour quelle formation souhaitez-vous vous préinscrire ? Formations ouvertes :\n{choices}\n"
            "Répondez par le numéro ou le nom de la formation.",
            f"Which program would you like to pre-register for? Open programs:\n{choices}\n"
            "Reply with the number or the name of the program.",
        )
    return preregistration_short_question(field, context.language)


def preregistration_short_question(field: str, language: str) -> str:
    example = _academic_year_example()
    questions = {
        "program": ("Pour quelle formation souhaitez-vous vous préinscrire ?",
                    "Which program would you like to pre-register for?"),
        "academic_year": (f"Pour quelle année universitaire ? Écrivez-la comme ceci : {example}.",
                          f"For which academic year? Write it like this: {example}."),
        "phone": ("Quel numéro de téléphone l'école peut-elle utiliser pour vous joindre ?",
                  "Which phone number can the school use to reach you?"),
        "school_level": ("Quel est votre niveau d'études actuel ? Par exemple : baccalauréat, cycle "
                         "préparatoire, licence ou master.",
                         "What is your current level of study? For example: baccalaureate, preparatory "
                         "cycle, bachelor or master."),
        "declared_average": ("Quelle est votre moyenne générale sur 20 ? Elle est facultative : répondez "
                             "« passer » si vous préférez ne pas la donner.",
                             "What is your overall average out of 20? It is optional: reply \"skip\" if "
                             "you would rather not give it."),
    }
    fr, en = questions[field]
    return en if language == "en" else fr


def prepare_preregistration(
    conn: psycopg.Connection, _arguments: dict, context: ToolContext
) -> ToolResult:
    actor = _candidate_actor(context)
    _clear_workflow_state(conn, context, APPOINTMENT_ACTIVE)
    starting = not context.workflow_state.get(PREREGISTRATION_ACTIVE)
    state = {} if starting else _state(context, PREREGISTRATION_STATE)
    awaiting = state.get("awaiting")
    message = context.message
    catalog = _open_programs(conn)
    noted: list[str] = []
    problems: list[str] = []

    # 1. Formation : cherchée seulement quand on l'attend, ou quand le candidat veut en changer.
    if awaiting == "program" or not state.get("program_id") or _PROGRAM_CHANGE.search(_plain(message)):
        program, ambiguous = _find_program(message, catalog, awaiting == "program")
        if program and str(program.id) != state.get("program_id"):
            state.update(program_id=str(program.id), specialty_id=None)
            noted.append(_say(context, f"formation « {_program_label(program)} »",
                              f"program \"{_program_label(program)}\""))
        elif ambiguous:
            problems.append(_say(context, "Plusieurs formations correspondent à votre réponse.",
                                 "Several programs match your answer."))
        elif awaiting == "program" and not starting and not program:
            problems.append(_say(context, "Je n'ai pas reconnu cette formation.",
                                 "I did not recognize this program."))
    program = next((p for p in catalog if str(p.id) == state.get("program_id")), None)
    if state.get("program_id") and program is None:
        state.update(program_id=None, specialty_id=None)  # formation fermée entre-temps

    detail = programs_service.get_program_detail(conn, program.id) if program else None
    if detail:
        named = [s for s in detail.specialties if _plain(s.name) in _plain(message)]
        if len(named) == 1 and state.get("specialty_id") != str(named[0].id):
            state["specialty_id"] = str(named[0].id)
            noted.append(_say(context, f"spécialité « {named[0].name} »", f"specialty \"{named[0].name}\""))

    # 2. Année, téléphone, niveau, moyenne : une réponse « nue » compte pour la question posée.
    year, bad_year = _parse_year(message, awaiting == "academic_year")
    if year:
        noted.append(_say(context, f"année {year}", f"year {year}"))
        state["academic_year"] = year
    elif bad_year:
        problems.append(_say(context, "L'année universitaire doit couvrir deux années qui se suivent.",
                             "The academic year must cover two consecutive years."))
    phone, bad_phone = _parse_phone(message, awaiting == "phone")
    if phone:
        noted.append(_say(context, f"téléphone {phone}", f"phone {phone}"))
        state["phone"] = phone
    elif bad_phone:
        problems.append(_say(context, "Ce numéro ne semble pas valide : il doit contenir de 8 à 15 chiffres.",
                             "This number does not look valid: it must contain 8 to 15 digits."))
    # Un message qui donnait l'année ou le téléphone n'est pas une réponse libre sur le niveau.
    level = _parse_level(message, awaiting == "school_level" and not phone and not year)
    if level:
        noted.append(_say(context, f"niveau « {level} »", f"level \"{level}\""))
        state["school_level"] = level
    average, skipped, bad_average = _parse_average(message, awaiting == "declared_average")
    if average is not None:
        noted.append(_say(context, f"moyenne {_grade(average, 'fr')}/20", f"average {average:g}/20"))
        state.update(declared_average=average, average_skipped=False)
    elif skipped:
        state["average_skipped"] = True
    elif bad_average:
        problems.append(_say(context, "La moyenne doit être comprise entre 0 et 20.",
                             "The average must be between 0 and 20."))

    missing = [field for field, present in (
        ("program", state.get("program_id")),
        ("academic_year", state.get("academic_year")),
        ("phone", state.get("phone")),
        ("school_level", state.get("school_level")),
        ("declared_average", state.get("declared_average") is not None or state.get("average_skipped")),
    ) if not present]
    state["awaiting"] = missing[0] if missing else None
    state["language"] = context.language
    _save_workflow(conn, context, PREREGISTRATION_ACTIVE, PREREGISTRATION_STATE, state)

    lines = []
    if starting:
        lines.append(_say(
            context,
            "Je vais vous guider pour préparer votre préinscription. Votre nom et votre adresse e-mail "
            "viennent de votre compte. Vous pouvez écrire « annuler » à tout moment.",
            "I will guide you through your pre-registration. Your name and email address come from "
            "your account. You can write \"cancel\" at any time.",
        ))
    if noted:
        lines.append(_say(context, "C'est noté : ", "Noted: ") + ", ".join(noted) + ".")
    lines += problems

    if missing:
        lines.append(_preregistration_question(missing[0], context, catalog))
        return ToolResult("preparer_preinscription", "workflow", "\n".join(lines), "start_preregistration",
                          reply="\n\n".join(lines))

    account = conn.execute(
        "SELECT first_name, last_name, email FROM app_user WHERE id = %s AND role = 'candidate'",
        (actor.user_id,),
    ).fetchone()
    if not account:
        raise ToolError("Le compte candidat est introuvable.")
    name = f"{account['first_name']} {account['last_name']}".strip()
    specialty = next((s.name for s in detail.specialties if str(s.id) == state.get("specialty_id")), None)
    average = state.get("declared_average")
    recap = [
        _say(context, "Voici le récapitulatif de votre préinscription :",
             "Here is the summary of your pre-registration:"),
        _say(context, f"- Nom : {name}", f"- Name: {name}"),
        _say(context, f"- E-mail : {account['email']}", f"- Email: {account['email']}"),
        _say(context, f"- Formation : {_program_label(program)}", f"- Program: {_program_label(program)}"),
    ]
    if specialty:
        recap.append(_say(context, f"- Spécialité : {specialty}", f"- Specialty: {specialty}"))
    recap += [
        _say(context, f"- Année universitaire : {state['academic_year']}",
             f"- Academic year: {state['academic_year']}"),
        _say(context, f"- Téléphone : {state['phone']}", f"- Phone: {state['phone']}"),
        _say(context, f"- Niveau d'études : {state['school_level']}", f"- Level of study: {state['school_level']}"),
        _say(context, f"- Moyenne déclarée : {_grade(average, 'fr')}/20" if average is not None
             else "- Moyenne déclarée : non communiquée",
             f"- Declared average: {average:g}/20" if average is not None else "- Declared average: not given"),
        _say(context, "Pour corriger une information, écrivez-la simplement (par exemple « mon téléphone est "
                      "+216 20 123 456 »).",
             "To correct something, just write it (for example \"my phone is +216 20 123 456\")."),
    ]
    lines.append("\n".join(recap))
    return ToolResult(
        "preparer_preinscription", "workflow", "\n".join(lines), "start_preregistration",
        action_arguments={
            "program_id": str(program.id),
            "specialty_id": state.get("specialty_id"),
            "academic_year": state["academic_year"],
            "phone": state["phone"],
            "school_level": state["school_level"],
            "declared_average": average,
        },
        confirmation_summary=_say(
            context,
            f"envoyer cette préinscription à « {program.name} » et enregistrer votre accord pour le "
            "traitement de vos données personnelles",
            f"send this pre-registration for \"{program.name}\" and record your consent to the "
            "processing of your personal data",
        ),
        reply="\n\n".join(lines),
    )


def submit_preregistration(
    conn: psycopg.Connection, arguments: dict, context: ToolContext
) -> ToolResult:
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
    _clear_workflow_state(conn, context, PREREGISTRATION_ACTIVE)
    return ToolResult(
        "soumettre_preinscription", "action",
        f"Préinscription soumise pour « {submitted.program_name} » ({submitted.academic_year}).",
        "start_preregistration",
        reply=_say(
            context,
            f"C'est fait : votre préinscription à « {submitted.program_name} » pour {submitted.academic_year} "
            "a bien été envoyée. Vous la retrouvez dans votre espace candidat.\n\n"
            "Je peux maintenant vous aider à réserver un entretien : écrivez « je veux prendre un rendez-vous ».",
            f"Done: your pre-registration for \"{submitted.program_name}\" ({submitted.academic_year}) "
            "has been sent. You can find it in your candidate space.\n\n"
            "I can now help you book an interview: write \"I want an appointment\".",
        ),
    )


# --------------------------------------------------------------------------- rendez-vous

def _free_preregistration(conn: psycopg.Connection, actor: Actor) -> tuple[Any, bool]:
    """(préinscription admissible sans rendez-vous actif, le candidat en a-t-il au moins une ?)."""
    registrations = preregistration_service.list_mine(conn, actor, size=100)
    eligible = [item for item in registrations.items if item.status in ELIGIBLE_PREREGISTRATION_STATUSES]
    booked = {
        item.preregistration_id
        for item in appointment_service.list_appointments(conn, actor, size=100).items
        if item.status in {"proposed", "confirmed"}
    }
    return next((item for item in eligible if item.id not in booked), None), bool(eligible)


def _no_appointment_possible(context: ToolContext, has_eligible: bool, name: str) -> ToolResult:
    if has_eligible:
        text = _say(context,
                    "Chacune de vos préinscriptions a déjà un rendez-vous en cours. Vous pouvez le consulter "
                    "et le confirmer dans votre espace candidat.",
                    "Each of your pre-registrations already has an appointment in progress. You can see and "
                    "confirm it in your candidate space.")
    else:
        text = _say(context,
                    "Pour réserver un entretien, il faut d'abord envoyer une préinscription. Je peux vous "
                    "aider à la préparer : écrivez « je veux me préinscrire ».",
                    "To book an interview, you first need to send a pre-registration. I can help you "
                    "prepare it: write \"I want to pre-register\".")
    return ToolResult(name, "workflow", text, "start_preregistration", reply=text)


def _slot_lines(context: ToolContext, slots) -> list[str]:
    return [
        f"{index}. {_when(context, slot.starts_at)} — "
        + _say(context, f"avec {slot.interviewer_name}", f"with {slot.interviewer_name}")
        + (f" — {slot.location_or_link}" if slot.location_or_link else "")
        for index, slot in enumerate(slots, 1)
    ]


def _offer_slots(conn: psycopg.Connection, context: ToolContext, actor: Actor, preregistration,
                 name: str, intro: str = "") -> ToolResult:
    slots = appointment_service.list_slots(conn, actor, size=MAX_LISTED_SLOTS).items
    if not slots:
        _clear_workflow_state(conn, context, APPOINTMENT_ACTIVE)
        text = _say(context, "Aucun créneau d'entretien n'est disponible pour le moment. Réessayez un peu "
                             "plus tard.",
                    "No interview slot is available right now. Please try again a little later.")
        return ToolResult(name, "workflow", text, "start_preregistration", reply=(intro + text).strip())
    _save_workflow(conn, context, APPOINTMENT_ACTIVE, APPOINTMENT_STATE, {
        "preregistration_id": str(preregistration.id),
        "slot_ids": [str(slot.id) for slot in slots],
        "language": context.language,
    })
    text = "\n".join([
        _say(context,
             f"Voici les créneaux d'entretien disponibles pour votre préinscription à "
             f"« {preregistration.program_name} » (heure de Tunis) :",
             f"Here are the available interview slots for your pre-registration to "
             f"\"{preregistration.program_name}\" (Tunis time):"),
        *_slot_lines(context, slots),
        _say(context, "Répondez par le numéro du créneau qui vous convient. Rien n'est encore réservé.",
             "Reply with the number of the slot that suits you. Nothing is booked yet."),
    ])
    return ToolResult(name, "workflow", text, "start_preregistration", reply=(intro + text).strip())


def list_candidate_slots(
    conn: psycopg.Connection, _arguments: dict, context: ToolContext
) -> ToolResult:
    actor = _candidate_actor(context)
    _clear_workflow_state(conn, context, PREREGISTRATION_ACTIVE)
    preregistration, has_eligible = _free_preregistration(conn, actor)
    if preregistration is None:
        _clear_workflow_state(conn, context, APPOINTMENT_ACTIVE)
        return _no_appointment_possible(context, has_eligible, "lister_creneaux")
    return _offer_slots(conn, context, actor, preregistration, "lister_creneaux")


def prepare_appointment(
    conn: psycopg.Connection, _arguments: dict, context: ToolContext
) -> ToolResult:
    actor = _candidate_actor(context)
    state = _state(context, APPOINTMENT_STATE)
    preregistration, has_eligible = _free_preregistration(conn, actor)
    if preregistration is None:
        _clear_workflow_state(conn, context, APPOINTMENT_ACTIVE)
        return _no_appointment_possible(context, has_eligible, "preparer_rendezvous")

    listed = state.get("slot_ids") or []
    available = {str(slot.id): slot for slot in appointment_service.list_slots(conn, actor, size=50).items}
    choice = re.search(r"\b(\d{1,2})\b", context.message)
    number = int(choice.group(1)) if choice else _ordinal(context.message)
    if not number and re.search(r"\b(?:dernier|derniere|last)\b", _plain(context.message)):
        number = len(listed)
    slot_id = listed[number - 1] if 1 <= number <= len(listed) else None
    slot = available.get(slot_id) if slot_id else None
    if slot is None:
        intro = _say(context, "Ce créneau n'est plus disponible. " if slot_id else "Je n'ai pas compris votre choix. ",
                     "This slot is no longer available. " if slot_id else "I did not understand your choice. ")
        return _offer_slots(conn, context, actor, preregistration, "preparer_rendezvous", intro)

    where = f" — {slot.location_or_link}" if slot.location_or_link else ""
    text = _say(
        context,
        f"Vous avez choisi l'entretien du {_when(context, slot.starts_at)} avec {slot.interviewer_name}{where}, "
        f"pour votre préinscription à « {preregistration.program_name} ».",
        f"You chose the interview on {_when(context, slot.starts_at)} with {slot.interviewer_name}{where}, "
        f"for your pre-registration to \"{preregistration.program_name}\".",
    )
    return ToolResult(
        "preparer_rendezvous", "workflow", text, "start_preregistration",
        action_arguments={"preregistration_id": str(preregistration.id), "slot_id": str(slot.id)},
        confirmation_summary=_say(
            context,
            f"réserver l'entretien du {_when(context, slot.starts_at)} avec {slot.interviewer_name}",
            f"book the interview on {_when(context, slot.starts_at)} with {slot.interviewer_name}",
        ),
        reply=text,
    )


def book_appointment(conn: psycopg.Connection, arguments: dict, context: ToolContext) -> ToolResult:
    actor = _candidate_actor(context)
    result = appointment_service.create_appointment(
        conn,
        actor,
        AppointmentCreate(
            preregistration_id=UUID(arguments["preregistration_id"]),
            slot_id=UUID(arguments["slot_id"]),
        ),
    )
    _clear_workflow_state(conn, context, APPOINTMENT_ACTIVE)
    labels = APPOINTMENT_STATUS_LABELS["en" if context.language == "en" else "fr"]
    status = labels.get(result.status, result.status)
    return ToolResult(
        "reserver_rendezvous", "action",
        f"Rendez-vous réservé pour le {result.starts_at:%d/%m/%Y à %H:%M} avec {result.interviewer_name}. "
        f"Statut : {result.status}.",
        "start_preregistration",
        reply=_say(
            context,
            f"C'est réservé : entretien le {_when(context, result.starts_at)} avec {result.interviewer_name}. "
            f"Il est pour l'instant au statut « {status} » : confirmez-le depuis votre espace candidat.",
            f"Booked: interview on {_when(context, result.starts_at)} with {result.interviewer_name}. "
            f"Its status is \"{status}\" for now: confirm it from your candidate space.",
        ),
    )


def action_failed_reply(tool_name: str, error: Exception, context: ToolContext) -> str:
    """Message quand l'action confirmée échoue (créneau pris entre-temps, formation fermée…)."""
    reason = getattr(error, "message", None) or str(error)
    what = {
        "soumettre_preinscription": ("envoyer votre préinscription", "send your pre-registration"),
        "reserver_rendezvous": ("réserver ce créneau", "book this slot"),
    }.get(tool_name, ("faire cette action", "do this"))
    return _say(
        context,
        f"Je n'ai pas pu {what[0]} : {reason} Rien n'a été enregistré. Vous pouvez recommencer, ou "
        "utiliser le formulaire de votre espace candidat.",
        f"I could not {what[1]}: {reason} Nothing was saved. You can start again, or use the form in "
        "your candidate space.",
    )


def workflow_reminder(workflow_state: dict, language: str) -> str:
    """Rappel ajouté quand le candidat pose une autre question au milieu d'un parcours."""
    if workflow_state.get(PREREGISTRATION_ACTIVE):
        awaiting = (workflow_state.get(PREREGISTRATION_STATE) or {}).get("awaiting")
        if awaiting:
            lead = ("To continue your pre-registration: " if language == "en"
                    else "Pour reprendre votre préinscription : ")
            return lead + preregistration_short_question(awaiting, language)
    if workflow_state.get(APPOINTMENT_ACTIVE):
        return ("To book your interview, reply with the number of the slot that suits you."
                if language == "en" else
                "Pour réserver votre entretien, répondez par le numéro du créneau qui vous convient.")
    if workflow_state.get(ORIENTATION_ACTIVE):
        from app.agents import orientation

        return orientation.short_question(workflow_state, language)
    return ""


def login_required_reply(need: str, language: str, *, intent: bool) -> str:
    """Visiteur non connecté qui veut une préinscription ou un rendez-vous (SA-76)."""
    if language == "en":
        what = "pre-register" if need == "preregistration" else "book an interview"
        if not intent:
            return f"To {what} from the chat, log in with your candidate account."
        return (f"To {what} from the chat, first log in with your candidate account (\"Se connecter\" "
                "button at the top of the page), or create an account if you do not have one. I will "
                "then guide you step by step. Meanwhile, I can answer your questions about programs, "
                "admission requirements and fees.")
    what = "faire une préinscription" if need == "preregistration" else "réserver un entretien"
    if not intent:
        return f"Pour {what} depuis le chat, connectez-vous avec votre compte candidat."
    return (f"Pour {what} depuis le chat, connectez-vous d'abord avec votre compte candidat (bouton "
            "« Se connecter » en haut de la page), ou créez un compte si vous n'en avez pas. Je vous "
            "guiderai ensuite étape par étape. En attendant, je peux répondre à vos questions sur les "
            "formations, les conditions d'admission et les frais.")


def recommend_programs(conn: psycopg.Connection, arguments: dict, context: ToolContext) -> ToolResult:
    from app.agents import orientation  # import tardif : orientation utilise ce module

    return orientation.recommend(conn, arguments, context)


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
    Tool("recommander_formations",
         "Orienter le candidat : demander son niveau, son diplôme, le domaine qui l'attire et son objectif, "
         "les comparer aux conditions d'admission publiées et recommander des formations en expliquant pourquoi.",
         '{"tool": "recommander_formations"}',
         "workflow", "explain_program", recommend_programs),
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
        result = replace(result, text=result.text[:MAX_TOOL_TEXT].rstrip() + "\n(résultat raccourci)")
    return result
