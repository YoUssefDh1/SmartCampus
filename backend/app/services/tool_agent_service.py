"""Étape « outils » de l'agent dans le chat (SA-62, sécurisée par SA-63).

Pour chaque message :
1. si une action attend une confirmation, lire la réponse de l'étudiant (« oui » / « non ») ;
2. sinon identifier le besoin et choisir un outil métier (SA-62) ;
3. avant tout outil : vérifier les permissions et le budget d'appels (SA-63) ;
4. un outil de lecture s'exécute tout de suite ; une action qui modifie des données est
   seulement proposée, et n'est exécutée qu'après un « oui » explicite (SA-63).
Chaque passage est tracé dans agent_run (outil, arguments, durée, statut).

Une panne d'outil ne bloque jamais le chat : la réponse continue avec le RAG seul.
"""
from __future__ import annotations

import logging
import re
import time
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from typing import Any, Callable
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from app.agents import action_guard, tool_selection, tools
from app.core.config import Settings
from app.core.errors import AppError
from app.services import agent_config_service, programs_service

logger = logging.getLogger(__name__)

MAX_CATALOG_PROGRAMS = 200

Connect = Callable[[], AbstractContextManager[psycopg.Connection]]


@dataclass
class ToolStep:
    next_action: str = "ask_question"
    directive: str = ""
    tools_used: list[str] = field(default_factory=list)
    agent_run_id: str | None = None
    # SA-63 : question ajoutée à la réponse quand une action attend un « oui ».
    confirmation_question: str = ""
    pending_action: dict[str, Any] | None = None
    # SA-76 : réponse écrite par le Backend (étapes d'un parcours) : le LLM n'est pas appelé.
    reply: str | None = None
    # Phrase ajoutée après la réponse du LLM (rappel du parcours en cours, connexion requise).
    reminder: str = ""
    # Conseil de formulation tiré des règles (« demander quel programme »), sans donnée officielle.
    hint: str = ""
    # Détail de formation demandé (frais, conditions…) sans formation identifiable : question
    # écrite par le Backend, utilisée si les passages trouvés ne sont que des fiches de formation.
    program_question: str = ""

    @property
    def contributes(self) -> bool:
        """L'étape apporte-t-elle au LLM une donnée ou une consigne d'outil (résultat, refus,
        confirmation) ? Le simple conseil `hint` ne compte pas : sans passage fiable, une
        question loin des documents reçoit la réponse explicite « non trouvé »."""
        return bool(self.directive or self.tools_used or self.confirmation_question
                    or self.pending_action or self.reply is not None)


def off_topic_search(call: tools.ToolCall, result: tools.ToolResult) -> bool:
    """Recherche choisie par le LLM qui ne répond pas à la question.

    Les règles n'ont reconnu aucun besoin de formation ; si le modèle lance quand même une
    recherche sans sujet, ou dont le sujet ne correspond à aucune formation, le résultat est
    la liste générale du catalogue : elle ne répond pas à « fama transport … ? » et pousserait
    le LLM à présenter une réponse inventée comme tirée du catalogue.
    """
    if call.selected_by != "llm" or call.name != "rechercher_formations":
        return False
    return not call.arguments.get("query") or result.text.startswith(tools.NO_MATCHING_PROGRAM)


WORKFLOW_TOOLS = {"preparer_preinscription", "lister_creneaux", "preparer_rendezvous"}
WORKFLOW_ACTIONS = {"soumettre_preinscription", "reserver_rendezvous"}
# Étapes guidées écrites par le Backend (questions, récapitulatifs) : jamais freinées par le
# budget d'appels, et une panne y donne une réponse claire plutôt qu'un LLM sans contexte.
GUIDED_TOOLS = WORKFLOW_TOOLS | {tool_selection.ORIENTATION_TOOL}
# « Je veux… », « prendre », « réserver » : le visiteur veut faire la démarche, pas se renseigner.
ACTION_INTENT = re.compile(
    r"\b(?:je veux|je voudrais|je souhaite|j aimerais|je vais|i want|i would like|i d like|can i|"
    r"puis je|nheb|n7eb|nhab|prendre|reserver|book|faire|commencer|start)\b"
)


def _cancelled_reply(language: str, *, resumable: bool = False) -> str:
    if language == "en":
        text = ("All right, I have cancelled it: nothing was saved. I am still here if you have "
                "questions about the programs.")
        return text + (" If you change your mind, just reply \"yes\" in the next few minutes."
                       if resumable else "")
    text = ("D'accord, c'est annulé : rien n'a été enregistré. Je reste disponible pour vos questions "
            "sur les formations.")
    return text + (" Si vous changez d'avis, répondez simplement « oui » dans les prochaines minutes."
                   if resumable else "")


def _resumed(step: "ToolStep", language: str) -> "ToolStep":
    if step.reply:
        lead = "All right, I am going ahead after all. " if language == "en" else "Très bien, je reprends. "
        step.reply = lead + step.reply
    return step


DISABLED_TOOL_DIRECTIVE = (
    "\nThe school has turned off the assistant service that would answer this request. Do not "
    "perform it and do not pretend it was done. Answer only from the retrieved official excerpts, "
    "if any; otherwise tell the student briefly to contact the school or use the website."
)


def _service_disabled_reply(language: str) -> str:
    if language == "en":
        return ("This service is not available in the assistant at the moment. You can use the forms in "
                "your candidate space or contact the school directly.")
    return ("Ce service n'est pas disponible dans l'assistant pour le moment. Vous pouvez utiliser les "
            "formulaires de votre espace candidat ou contacter directement l'école.")


def _orientation_disabled_reply(language: str) -> str:
    if language == "en":
        return ("Personalized recommendations are not available in the assistant at the moment. I can still "
                "present our programs, their admission requirements and their fees.")
    return ("Les recommandations personnalisées ne sont pas disponibles dans l'assistant pour le moment. Je "
            "peux toujours vous présenter nos formations, leurs conditions d'admission et leurs frais.")


def _call_schools(call: tools.ToolCall, catalog: list[tools.CatalogProgram]) -> set[str]:
    """Écoles des formations visées par l'appel (outils frais, conditions, fiche, comparaison…)."""
    ids = [call.arguments.get("program_id"), *(call.arguments.get("program_ids") or [])]
    by_id = {str(program.id): program.school for program in catalog}
    return {by_id[str(program_id)] for program_id in ids if program_id and str(program_id) in by_id}


def _technical_problem_reply(language: str) -> str:
    if language == "en":
        return ("A technical problem prevents me from continuing this step right now. Please try again "
                "in a moment, or use the forms in your candidate space.")
    return ("Un problème technique m'empêche de continuer cette démarche pour le moment. Réessayez dans "
            "un instant, ou utilisez les formulaires de votre espace candidat.")


def load_catalog(conn: psycopg.Connection) -> list[tools.CatalogProgram]:
    page = programs_service.list_programs(conn, size=MAX_CATALOG_PROGRAMS)
    return [tools.CatalogProgram(id=p.id, code=p.code, name=p.name, school=p.school,
                                 institution_name=p.institution_name) for p in page.items]


_PROGRAM_SUBJECTS = {
    tool_selection.NEED_FEES: ("Les frais de scolarité dépendent", "Tuition fees depend"),
    tool_selection.NEED_ADMISSION: ("Les conditions d'admission dépendent", "Admission requirements depend"),
    tool_selection.NEED_CURRICULUM: ("Le programme d'études dépend", "The curriculum depends"),
}
MAX_LISTED_IN_QUESTION = 15


def program_question(need: str | None, schools: list[str], catalog: list[tools.CatalogProgram],
                     language: str) -> str:
    """« Quelles sont les conditions d'admission ? » sans formation : on demande laquelle, avec
    les formations de l'école citée, ou la liste des écoles. Écrit par le Backend, sans LLM."""
    english = language == "en"
    subject = _PROGRAM_SUBJECTS.get(need, ("Cette information dépend", "This information depends"))
    one_school = len(schools) == 1
    if english:
        lines = [f"{subject[1]} on the program: which program are you interested in"
                 + ("?" if one_school else ", and at which school?")]
    else:
        lines = [f"{subject[0]} de la formation : laquelle vous intéresse"
                 + (" ?" if one_school else ", et dans quelle école ?")]
    if one_school:
        programs = [p for p in catalog if p.school == schools[0]][:MAX_LISTED_IN_QUESTION]
        if programs:
            lines.append(f"\nPrograms at {schools[0]}:" if english
                         else f"\nFormations proposées par {schools[0]} :")
            lines += [f"- {program.name}" for program in programs]
    else:
        names = {}
        for program in catalog:
            names.setdefault(program.school, program.institution_name)
        if names:
            lines.append("\nOur schools:" if english else "\nNos écoles :")
            lines += [f"- {school}" + (f" ({name})" if name else "") for school, name in sorted(names.items())]
    return "\n".join(lines)


def tool_directive(result: tools.ToolResult) -> str:
    """Résultat de l'outil, ajouté au prompt système du LLM."""
    block = f'<tool_result name="{result.name}">\n{result.text}\n</tool_result>'
    if result.kind == "action":
        return (
            f"\nThe SmartCampus backend executed the action `{result.name}` after the student's "
            "explicit confirmation. Tell the student what was done in one or two sentences. Do "
            f"not invent delays, names or contact details.\n{block}"
        )
    if result.kind == "workflow":
        return (
            "\nThe backend is guiding a candidate workflow. Use the supplied result as the only "
            "source for candidate-provided values, ask only for the next missing item when one is "
            "requested, and do not claim anything has been saved. When a recap is supplied, "
            "present it accurately and do not ask for confirmation yourself; the backend appends "
            "the required confirmation question.\n"
            f"{block}"
        )
    return (
        f"\nThe SmartCampus backend called the tool `{result.name}` for this message. Its result "
        "comes from the official catalog database (information published and valid today). "
        "Use it to answer: quote amounts, currencies, dates and conditions exactly as written, "
        "and never change or extrapolate them. Write program names exactly as in the result, "
        "never translated. If a document excerpt disagrees with it, trust "
        "this result. Never cite it with brackets and never write the tool name in the reply. "
        "If it is about a different program than the one the student asked about, ignore it."
        f"\n{block}"
    )


_TOOL_MENTION = re.compile(
    r"\s*[\[(`]\s*(?:" + "|".join(re.escape(name) for name in tools.TOOLS) + r"|tool_result)\s*[\])`]"
)


def strip_tool_mentions(reply: str) -> str:
    """Garde-fou : les petits modèles recopient parfois « [frais_scolarite] » dans la réponse."""
    cleaned = _TOOL_MENTION.sub("", reply).strip()
    return cleaned or reply


def _uuid_or_none(value: str | None) -> str | None:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError):
        return None


def _log_run(connect: Connect, conversation_id: str | None, started: float, call: tools.ToolCall | None,
             status: str, error: str | None = None) -> str | None:
    """Trace dans agent_run ; une erreur de trace ne doit jamais casser le chat."""
    conversation = _uuid_or_none(conversation_id)
    if call is None or conversation is None:
        return None
    tool_calls = [{"tool": call.name, "arguments": call.arguments, "selected_by": call.selected_by}]
    try:
        with connect() as conn:
            row = conn.execute(
                """
                INSERT INTO agent_run (conversation_id, component, status, latency_ms, tool_calls, error)
                VALUES (%s, 'supervisor', %s, %s, %s, %s)
                RETURNING id
                """,
                (conversation, status, int((time.perf_counter() - started) * 1000), Jsonb(tool_calls),
                 error[:500] if error else None),
            ).fetchone()
        return str(row["id"] if isinstance(row, dict) else row[0])
    except Exception:  # noqa: BLE001 - trace facultative
        logger.warning("Trace agent_run impossible.", exc_info=True)
        return None


def _answer_pending(pending: action_guard.PendingAction, answer: str, context: tools.ToolContext,
                    connect: Connect, started: float,
                    policy: agent_config_service.AgentPolicy | None = None) -> ToolStep:
    """L'étudiant répond à une action en attente : « oui » l'exécute, « non » l'annule."""
    call = tools.ToolCall(pending.tool, pending.arguments, "confirmation")
    if answer == "yes" and policy is not None and not policy.tool_allowed(pending.tool):
        # Désactivé entre la proposition et le « oui » : la configuration en vigueur l'emporte.
        with connect() as conn:
            action_guard.close_pending(conn, pending.id, "cancelled")
            _clear_workflows(conn, context)
        run_id = _log_run(connect, context.conversation_id, started, call, "denied",
                          "outil désactivé par la configuration de l'agent")
        return ToolStep(reply=_service_disabled_reply(context.language), agent_run_id=run_id)
    if answer == "no":
        with connect() as conn:
            action_guard.close_pending(conn, pending.id, "cancelled")
            _clear_workflows(conn, context)
            if pending.tool in WORKFLOW_ACTIONS:
                tools.remember_cancelled_action(conn, context, pending.tool, pending.arguments, pending.summary)
        run_id = _log_run(connect, context.conversation_id, started, call, "cancelled")
        if pending.tool in WORKFLOW_ACTIONS:
            return ToolStep(reply=_cancelled_reply(context.language, resumable=True), agent_run_id=run_id)
        return ToolStep(directive=action_guard.CANCELLED_DIRECTIVE, agent_run_id=run_id)

    tool = tools.TOOLS[pending.tool]
    try:
        with connect() as conn:
            action_guard.check_permission(conn, tool, context)  # les droits sont revérifiés au moment d'agir
            with conn.transaction():
                if not action_guard.close_pending(conn, pending.id, "confirmed"):
                    return ToolStep()  # déjà traitée (double « oui ») ou expirée : rien à refaire
                result = tools.execute(call, conn, context)
    except (AppError, tools.ToolError) as exc:
        if pending.tool not in WORKFLOW_ACTIONS:
            raise
        # Refus métier (créneau pris entre-temps, formation fermée…) : tout est annulé, et on le dit.
        with connect() as conn:
            action_guard.close_pending(conn, pending.id, "cancelled")
            _clear_workflows(conn, context)
        run_id = _log_run(connect, context.conversation_id, started, call, "error", str(exc))
        return ToolStep(reply=tools.action_failed_reply(pending.tool, exc, context), agent_run_id=run_id)
    run_id = _log_run(connect, context.conversation_id, started, call, "success")
    return ToolStep(next_action=result.next_action, directive=tool_directive(result),
                    tools_used=[result.name], agent_run_id=run_id, reply=result.reply)


def expects_workflow_step(workflow_state: dict | None, message: str, actor_role: str) -> bool:
    """Vrai si ce message sera traité par une étape de parcours (réponse écrite par le Backend) :
    la recherche dans les documents (et la reformulation par le LLM) est alors inutile."""
    state = workflow_state or {}
    # L'orientation est ouverte aux visiteurs comme aux candidats.
    if state.get(tools.ORIENTATION_ACTIVE):
        if action_guard.wants_to_stop(message) or tool_selection.continues_orientation(
                message, tool_selection.detect_need(message)):
            return True
    elif tool_selection.detect_need(message) == tool_selection.NEED_RECOMMEND:
        return True
    if actor_role != "candidate":
        return False
    if state.get(tools.CANCELLED_ACTION) and action_guard.read_confirmation(message) == "yes":
        return True
    if not _workflow_active(state):
        return tool_selection.detect_need(message) in {tool_selection.NEED_PREREGISTRATION,
                                                       tool_selection.NEED_APPOINTMENT}
    if action_guard.wants_to_stop(message) or action_guard.read_confirmation(message):
        return True
    need = tool_selection.detect_need(message)
    if state.get(tools.APPOINTMENT_ACTIVE):
        return need in {None, tool_selection.NEED_APPOINTMENT}
    return need not in {tool_selection.NEED_FEES, tool_selection.NEED_ADMISSION, tool_selection.NEED_CURRICULUM,
                        tool_selection.NEED_DETAILS, tool_selection.NEED_COMPARE, tool_selection.NEED_HANDOVER,
                        tool_selection.NEED_APPOINTMENT}


def _clear_workflows(conn: psycopg.Connection, context: tools.ToolContext) -> None:
    tools._clear_workflow_state(conn, context, tools.PREREGISTRATION_ACTIVE)
    tools._clear_workflow_state(conn, context, tools.APPOINTMENT_ACTIVE)
    tools._clear_workflow_state(conn, context, tools.ORIENTATION_ACTIVE)


def _workflow_active(state: dict) -> bool:
    """Préinscription ou rendez-vous en cours (parcours réservés aux candidats)."""
    return bool(state.get(tools.PREREGISTRATION_ACTIVE) or state.get(tools.APPOINTMENT_ACTIVE))


def _any_guided_active(state: dict) -> bool:
    return _workflow_active(state) or bool(state.get(tools.ORIENTATION_ACTIVE))


def _pause_other_workflows(conn: psycopg.Connection, context: tools.ToolContext, tool_name: str) -> None:
    """Un seul parcours actif : celui qui vient de servir. L'autre garde ses réponses."""
    if tool_name == tool_selection.ORIENTATION_TOOL:
        tools.deactivate(conn, context, tools.PREREGISTRATION_ACTIVE, tools.APPOINTMENT_ACTIVE)
    elif tool_name in WORKFLOW_TOOLS:
        tools.deactivate(conn, context, tools.ORIENTATION_ACTIVE)


async def run_tool_step(*, message: str, search_query: str | None, history: list[dict],
                        conversation_id: str | None, settings: Settings, connect: Connect,
                        guest_session_id: str | None = None, candidate_id: str | None = None,
                        language: str = "fr", workflow_state: dict | None = None,
                        actor_role: str = "guest") -> ToolStep:
    if not settings.agent_tools_enabled:
        return ToolStep()
    started = time.perf_counter()
    call: tools.ToolCall | None = None
    conversation = _uuid_or_none(conversation_id)
    state = workflow_state or {}
    language = tools.workflow_language(state, language)
    context = tools.ToolContext(conversation_id=conversation, message=message, actor_role=actor_role,
                                guest_session_id=_uuid_or_none(guest_session_id),
                                candidate_id=_uuid_or_none(candidate_id), history=history,
                                workflow_state=state, language=language)
    try:
        # 1. Une action attend-elle la confirmation de l'étudiant ?
        with connect() as conn:
            pending = action_guard.get_pending(conn, conversation) if conversation else None
            catalog = load_catalog(conn)
            # Outils autorisés par la configuration de l'agent (Dashboard responsable).
            policy = agent_config_service.load_policy(conn)
            calls = action_guard.recent_tool_calls(conn, context.guest_session_id, conversation,
                                                   settings.agent_tool_window_minutes,
                                                   candidate_id=context.candidate_id)
        stops = (action_guard.wants_to_stop(message)
                 and not tools.skips_optional_question(state, message))
        if pending:
            answer = action_guard.read_confirmation(message) or ("no" if stops else None)
            if answer is not None:
                return _answer_pending(pending, answer, context, connect, started, policy)
        elif state.get(tools.CANCELLED_ACTION):
            # Le candidat vient de refuser le récapitulatif : un « en fait oui » juste après
            # exécute l'action refusée ; tout autre message l'oublie.
            cancelled = tools.recently_cancelled_action(state, settings.agent_confirmation_ttl_minutes)
            with connect() as conn:
                tools.forget_cancelled_action(conn, context)
                resumed = None
                if cancelled and action_guard.read_confirmation(message) == "yes":
                    resumed = action_guard.propose(
                        conn, conversation,
                        tools.ToolCall(cancelled["tool"], cancelled.get("arguments") or {}, "confirmation"),
                        str(cancelled.get("summary") or ""), settings.agent_confirmation_ttl_minutes,
                    )
            if resumed is not None:
                return _resumed(_answer_pending(resumed, "yes", context, connect, started, policy), language)
        if not pending and stops and _any_guided_active(state):
            # « annuler », « no need thank you » au milieu d'un parcours : on arrête tout.
            with connect() as conn:
                _clear_workflows(conn, context)
            return ToolStep(reply=_cancelled_reply(language))

        # 2. Identifier le besoin et choisir l'outil (SA-62).
        over_budget = calls >= settings.agent_tool_calls_per_window
        decision = tool_selection.decide(
            message, search_query, history, catalog, actor_role, state,
        )
        call = decision.call
        if decision.login_required:
            # SA-76 : la démarche demande un compte candidat ; le Backend le dit lui-même.
            if ACTION_INTENT.search(tool_selection.normalize(message)):
                return ToolStep(next_action=decision.next_action or "start_preregistration",
                                reply=tools.login_required_reply(decision.need, language, intent=True))
        if (call is None and decision.need is None and not over_budget
                and settings.agent_tool_llm_fallback and tool_selection.worth_asking_llm(message)):
            call = await tool_selection.select_with_llm(message, catalog, settings=settings,
                                                        excluded=policy.disabled_tools)

        if call is not None and not policy.tool_allowed(call.name, _call_schools(call, catalog)):
            # Outil désactivé par la configuration de l'agent : la réponse se fait sans lui.
            step = ToolStep(hint=decision.hint, directive=DISABLED_TOOL_DIRECTIVE)
            step.agent_run_id = _log_run(connect, conversation, started, call, "denied",
                                         "outil désactivé par la configuration de l'agent")
            if call.name in GUIDED_TOOLS:
                # Parcours guidé désactivé : on n'y reste pas bloqué.
                with connect() as conn:
                    _clear_workflows(conn, context)
                reply = (_orientation_disabled_reply(language) if call.name == tool_selection.ORIENTATION_TOOL
                         else _service_disabled_reply(language))
                return ToolStep(reply=reply, agent_run_id=step.agent_run_id)
            return step

        step = ToolStep(hint=decision.hint)
        if decision.login_required:
            step.reminder = tools.login_required_reply(decision.need, language, intent=False)
        elif _any_guided_active(state) and (call is None or call.name not in GUIDED_TOOLS):
            # Autre question au milieu d'un parcours : le LLM répond, puis on rappelle où on en est.
            step.reminder = tools.workflow_reminder(state, language)
        if call is None:
            if decision.next_action:
                step.next_action = decision.next_action
            if decision.hint == tool_selection.CLARIFY_HINT:
                schools = tool_selection.mentioned_schools(f"{message} {search_query or ''}", catalog)
                step.program_question = program_question(decision.need, schools, catalog, language)
            return step
        tool = tools.TOOLS.get(call.name)
        if tool is None:
            raise tools.ToolError(f"Outil inconnu : {call.name}")

        # 3. Appels répétitifs : budget de la session dépassé (les étapes d'un parcours guidé
        # du candidat connecté ne sont pas bloquées : elles ne font que lire et préparer).
        if over_budget and call.name not in GUIDED_TOOLS:
            step.directive += action_guard.LIMITED_DIRECTIVE
            step.agent_run_id = _log_run(connect, conversation, started, call, "limited",
                                         f"budget de {settings.agent_tool_calls_per_window} appels atteint")
            return step

        with connect() as conn:
            action_guard.check_permission(conn, tool, context)  # 4. permissions, avant chaque outil
            if tool.requires_confirmation:
                # 5. Action qui modifie des données : jamais deux fois, et pas sans « oui ».
                if action_guard.already_done(conn, conversation, call):
                    step.directive += action_guard.ALREADY_DONE_DIRECTIVE
                    step.agent_run_id = _log_run(connect, conversation, started, call, "limited",
                                                 "action déjà effectuée dans cette conversation")
                    return step
                summary = tool.summary(language)
                proposed = action_guard.propose(conn, conversation, call, summary,
                                                settings.agent_confirmation_ttl_minutes)
            else:
                proposed = None
                result = tools.execute(call, conn, context)
                _pause_other_workflows(conn, context, call.name)

        if proposed is not None:
            step.directive += action_guard.confirmation_directive(proposed.summary)
            step.confirmation_question = action_guard.confirmation_question(
                proposed.summary, language, settings.agent_confirmation_ttl_minutes)
            step.pending_action = {"id": proposed.id, "tool": proposed.tool, "summary": proposed.summary,
                                   "expires_at": proposed.expires_at}
            step.agent_run_id = _log_run(connect, conversation, started, call, "pending_confirmation")
            return step

        if result.action_arguments is not None:
            step.next_action = result.next_action
            action_name = {
                "preparer_preinscription": "soumettre_preinscription",
                "preparer_rendezvous": "reserver_rendezvous",
            }.get(result.name)
            if action_name is None:
                raise tools.ToolError(f"Aucune action de confirmation pour {result.name}.")
            action_call = tools.ToolCall(action_name, result.action_arguments, "rules")
            action_tool = tools.TOOLS[action_name]
            if not policy.tool_allowed(action_name):
                # Le parcours est autorisé mais pas l'action finale : ne rien proposer.
                with connect() as conn:
                    _clear_workflows(conn, context)
                return ToolStep(reply=_service_disabled_reply(language),
                                agent_run_id=_log_run(connect, conversation, started, action_call, "denied",
                                                      "outil désactivé par la configuration de l'agent"))
            with connect() as conn:
                action_guard.check_permission(conn, action_tool, context)
                if action_guard.already_done(conn, conversation, action_call):
                    _clear_workflows(conn, context)
                    step.reply = _already_done_reply(action_name, language)
                    step.agent_run_id = _log_run(connect, conversation, started, action_call, "limited",
                                                 "action déjà effectuée dans cette conversation")
                    return step
                proposed = action_guard.propose(
                    conn, conversation, action_call, result.confirmation_summary or action_tool.summary(language),
                    settings.agent_confirmation_ttl_minutes,
                )
            step.reply = result.reply
            step.directive += tool_directive(result)
            step.directive += action_guard.confirmation_directive(proposed.summary)
            step.confirmation_question = action_guard.confirmation_question(
                proposed.summary, language, settings.agent_confirmation_ttl_minutes)
            step.pending_action = {
                "id": proposed.id, "tool": proposed.tool, "summary": proposed.summary,
                "expires_at": proposed.expires_at,
            }
            step.agent_run_id = _log_run(connect, conversation, started, action_call, "pending_confirmation")
            return step

        if off_topic_search(call, result):
            # Tracé, mais ni transmis au LLM ni compté comme source : la réponse se fait comme
            # si aucun outil n'avait servi (réponse explicite « non trouvé » sans passage RAG).
            step.agent_run_id = _log_run(connect, conversation, started, call, "success",
                                         "résultat écarté : recherche hors sujet")
            return step
        step.directive += tool_directive(result)
        step.tools_used = [result.name]
        step.next_action = decision.next_action or result.next_action
        step.agent_run_id = _log_run(connect, conversation, started, call, "success")
        if call.name == "rechercher_formations":
            # La liste écrite par le Backend sert seulement à une simple demande de liste ; une
            # question plus large (« c'est possible avec un bac lettres ? ») passe par le LLM.
            if (result.reply is not None and decision.need == tool_selection.NEED_SEARCH
                    and tool_selection.answered_by_list(message, call.arguments, catalog)):
                step.reply = result.reply + (f"\n\n{step.reminder}" if step.reminder else "")
                step.reminder = ""
        elif call.name == "frais_scolarite" and result.reply is not None:
            # Aucun frais publié : réponse écrite par le Backend (le modèle inventait des montants).
            # Question posée pendant un parcours : on garde le rappel de la question en cours.
            step.reply = result.reply + (f"\n\n{step.reminder}" if step.reminder else "")
            step.reminder = ""
        elif result.reply is not None:
            step.reply, step.reminder = result.reply, ""
        return step
    except action_guard.PermissionDenied as exc:
        logger.info("Outil refusé : %s", exc)
        run_id = _log_run(connect, conversation, started, call, "denied", str(exc))
        return ToolStep(directive=exc.directive, agent_run_id=run_id)
    except Exception as exc:  # noqa: BLE001 - l'outil est un plus : le chat continue sans lui
        logger.warning("Étape outils ignorée (%s).", exc, exc_info=True)
        run_id = _log_run(connect, conversation, started, call, "error", str(exc))
        if call is not None and call.name in GUIDED_TOOLS:
            # Sans le parcours, le LLM répondrait à côté : on préfère le dire clairement.
            return ToolStep(reply=_technical_problem_reply(language), agent_run_id=run_id)
        return ToolStep()


def _already_done_reply(action_name: str, language: str) -> str:
    if action_name == "soumettre_preinscription":
        return ("This pre-registration has already been sent: you can find it in your candidate space."
                if language == "en" else
                "Cette préinscription a déjà été envoyée : vous la retrouvez dans votre espace candidat.")
    return ("This interview is already booked: you can find it in your candidate space."
            if language == "en" else
            "Cet entretien est déjà réservé : vous le retrouvez dans votre espace candidat.")


def link_agent_run(conn: psycopg.Connection, saved_message: dict | None, agent_run_id: str | None) -> None:
    """Relie le message de l'assistant à la trace agent_run qui l'a préparé."""
    if not saved_message or not agent_run_id:
        return
    conn.execute("UPDATE message SET agent_run_id = %s WHERE id = %s", (agent_run_id, saved_message["id"]))
