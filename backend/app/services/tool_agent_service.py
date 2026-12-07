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
from app.services import programs_service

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


def load_catalog(conn: psycopg.Connection) -> list[tools.CatalogProgram]:
    page = programs_service.list_programs(conn, size=MAX_CATALOG_PROGRAMS)
    return [tools.CatalogProgram(id=p.id, code=p.code, name=p.name, school=p.school) for p in page.items]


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
        "and never change or extrapolate them. If a document excerpt disagrees with it, trust "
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
                    connect: Connect, started: float) -> ToolStep:
    """L'étudiant répond à une action en attente : « oui » l'exécute, « non » l'annule."""
    call = tools.ToolCall(pending.tool, pending.arguments, "confirmation")
    if answer == "no":
        with connect() as conn:
            action_guard.close_pending(conn, pending.id, "cancelled")
            workflow_key = {
                "soumettre_preinscription": "preregistration_workflow_active",
                "reserver_rendezvous": "appointment_workflow_active",
            }.get(pending.tool)
            if workflow_key:
                tools._clear_workflow_state(conn, context, workflow_key)
        run_id = _log_run(connect, context.conversation_id, started, call, "cancelled")
        return ToolStep(directive=action_guard.CANCELLED_DIRECTIVE, agent_run_id=run_id)

    tool = tools.TOOLS[pending.tool]
    with connect() as conn:
        action_guard.check_permission(conn, tool, context)  # les droits sont revérifiés au moment d'agir
        with conn.transaction():
            if not action_guard.close_pending(conn, pending.id, "confirmed"):
                return ToolStep()  # déjà traitée (double « oui ») ou expirée : rien à refaire
            result = tools.execute(call, conn, context)
    run_id = _log_run(connect, context.conversation_id, started, call, "success")
    return ToolStep(next_action=result.next_action, directive=tool_directive(result),
                    tools_used=[result.name], agent_run_id=run_id)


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
    context = tools.ToolContext(conversation_id=conversation, message=message, actor_role=actor_role,
                                guest_session_id=_uuid_or_none(guest_session_id),
                                candidate_id=_uuid_or_none(candidate_id), history=history,
                                workflow_state=workflow_state or {})
    try:
        # 1. Une action attend-elle la confirmation de l'étudiant ?
        with connect() as conn:
            pending = action_guard.get_pending(conn, conversation) if conversation else None
            catalog = load_catalog(conn)
            calls = action_guard.recent_tool_calls(conn, context.guest_session_id, conversation,
                                                   settings.agent_tool_window_minutes,
                                                   candidate_id=context.candidate_id)
        if pending:
            answer = action_guard.read_confirmation(message)
            if answer is not None:
                return _answer_pending(pending, answer, context, connect, started)
        elif action_guard.read_confirmation(message) == "no" and (
            context.workflow_state.get("preregistration_workflow_active")
            or context.workflow_state.get("appointment_workflow_active")
        ):
            with connect() as conn:
                tools._clear_workflow_state(conn, context, "preregistration_workflow_active")
                tools._clear_workflow_state(conn, context, "appointment_workflow_active")
            return ToolStep(directive=(
                "\nThe candidate cancelled the in-progress data collection. Nothing was saved. "
                "Acknowledge this and offer help with another task."
            ))

        # 2. Identifier le besoin et choisir l'outil (SA-62).
        over_budget = calls >= settings.agent_tool_calls_per_window
        decision = tool_selection.decide(
            message, search_query, history, catalog, actor_role, context.workflow_state,
        )
        call = decision.call
        if (call is None and decision.need is None and not over_budget
                and settings.agent_tool_llm_fallback and tool_selection.worth_asking_llm(message)):
            call = await tool_selection.select_with_llm(message, catalog, settings=settings)

        step = ToolStep(directive=decision.hint)
        if call is None:
            if decision.next_action:
                step.next_action = decision.next_action
            return step
        tool = tools.TOOLS.get(call.name)
        if tool is None:
            raise tools.ToolError(f"Outil inconnu : {call.name}")

        # 3. Appels répétitifs : budget de la session dépassé.
        if over_budget:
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
            with connect() as conn:
                action_guard.check_permission(conn, action_tool, context)
                if action_guard.already_done(conn, conversation, action_call):
                    step.directive += action_guard.ALREADY_DONE_DIRECTIVE
                    step.agent_run_id = _log_run(connect, conversation, started, action_call, "limited",
                                                 "action déjà effectuée dans cette conversation")
                    return step
                proposed = action_guard.propose(
                    conn, conversation, action_call, result.confirmation_summary or action_tool.summary(language),
                    settings.agent_confirmation_ttl_minutes,
                )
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

        step.directive += tool_directive(result)
        step.tools_used = [result.name]
        step.next_action = decision.next_action or result.next_action
        step.agent_run_id = _log_run(connect, conversation, started, call, "success")
        return step
    except action_guard.PermissionDenied as exc:
        logger.info("Outil refusé : %s", exc)
        run_id = _log_run(connect, conversation, started, call, "denied", str(exc))
        return ToolStep(directive=exc.directive, agent_run_id=run_id)
    except Exception as exc:  # noqa: BLE001 - l'outil est un plus : le chat continue sans lui
        logger.warning("Étape outils ignorée (%s).", exc, exc_info=True)
        _log_run(connect, conversation, started, call, "error", str(exc))
        return ToolStep()


def link_agent_run(conn: psycopg.Connection, saved_message: dict | None, agent_run_id: str | None) -> None:
    """Relie le message de l'assistant à la trace agent_run qui l'a préparé."""
    if not saved_message or not agent_run_id:
        return
    conn.execute("UPDATE message SET agent_run_id = %s WHERE id = %s", (agent_run_id, saved_message["id"]))
