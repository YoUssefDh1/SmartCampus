"""Sécurité des actions de l'agent (SA-63).

Trois protections, appliquées par le Backend avant chaque outil :

1. Permissions : le rôle de l'utilisateur doit être autorisé pour l'outil, et une action
   n'agit que sur une conversation active qui appartient à cet utilisateur.
2. Appels répétitifs : un budget d'appels d'outils par session sur une fenêtre de temps,
   et une même action n'est jamais refaite dans la même conversation.
3. Confirmation explicite : un outil qui modifie des données (relais, plus tard la
   préinscription) n'est pas exécuté tout de suite. L'action est enregistrée « en attente »
   et ne part qu'après un « oui » clair de l'étudiant ; le Backend exécute alors
   exactement l'outil et les arguments enregistrés.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from app.agents.tool_selection import normalize
from app.agents.tools import Tool, ToolCall, ToolContext

ALREADY_DONE_HOURS = 24

YES_PHRASES = {
    "oui", "ouais", "ok", "okay", "d accord", "dac", "je confirme", "confirme", "confirmer",
    "c est bon", "vas y", "allez y", "bien sur", "si", "volontiers", "yes", "yep", "yeah", "sure", "confirm",
    "i confirm", "go ahead", "ey", "eyh", "ih", "iyeh", "aywa", "naam", "na3am", "behi", "mrigel",
    "نعم", "ايه", "اي", "باهي", "موافق", "اكيد",
}
NO_PHRASES = {
    "non", "no", "nope", "annuler", "annule", "j annule", "cancel", "pas maintenant",
    "not now", "la", "laa", "la2", "lala", "لا", "لالا",
}
POLITE_PHRASES = {"merci", "svp", "stp", "s il vous plait", "s il te plait", "please", "thanks",
                  "thank you", "ya3tik saha", "ya3tik essaha", "barcha", "شكرا",
                  # Mots de liaison sans effet sur la réponse : « actually oui », « en fait non ».
                  "actually", "en fait", "finalement", "enfin", "bon", "ben", "bah", "ah", "oh", "euh",
                  "mais", "well", "hmm", "fina"}
MAX_PHRASE_WORDS = 3


class PermissionDenied(Exception):
    """L'utilisateur n'a pas le droit de faire exécuter cet outil."""

    def __init__(self, reason: str, directive: str):
        super().__init__(reason)
        self.directive = directive


@dataclass(frozen=True)
class PendingAction:
    id: str
    tool: str
    arguments: dict[str, Any]
    summary: str
    expires_at: datetime


# --------------------------------------------------------------------------- 1. permissions

ROLE_DIRECTIVE = (
    "\nThe student asked for something that requires a SmartCampus candidate account, and "
    "they are not logged in as a candidate. The backend refused the action: do not perform it "
    "and do not say it was done. Explain that they must create an account and log in first."
)
CONVERSATION_DIRECTIVE = (
    "\nThe backend refused this action for security reasons. Do not say it was done, and do "
    "not try again; suggest that the student starts a new conversation if the problem persists."
)


def check_permission(conn: psycopg.Connection, tool: Tool, context: ToolContext) -> None:
    """Refuse l'outil si le rôle n'est pas autorisé ou si la conversation n'est pas à l'utilisateur."""
    if context.actor_role not in tool.allowed_roles:
        raise PermissionDenied(f"rôle « {context.actor_role} » non autorisé pour {tool.name}", ROLE_DIRECTIVE)
    if not tool.requires_confirmation:
        return  # outil de lecture du catalogue public
    if not context.conversation_id:
        raise PermissionDenied("action sans conversation ou sans session identifiée", CONVERSATION_DIRECTIVE)
    if context.actor_role == "candidate" and context.candidate_id:
        owner_sql = "candidate_id = %s"
        owner_id = context.candidate_id
    elif context.guest_session_id:
        owner_sql = "guest_session_id = %s"
        owner_id = context.guest_session_id
    else:
        raise PermissionDenied("action sans conversation ou sans session identifiée", CONVERSATION_DIRECTIVE)
    owned = conn.execute(
        f"SELECT 1 FROM conversation WHERE id = %s AND {owner_sql} AND status = 'active'",
        (context.conversation_id, owner_id),
    ).fetchone()
    if not owned:
        raise PermissionDenied("conversation absente, close ou d'une autre session", CONVERSATION_DIRECTIVE)


# --------------------------------------------------------------------------- 2. appels répétitifs

LIMITED_DIRECTIVE = (
    "\nThe student made many requests to the assistant tools in a short time, so the backend "
    "paused them for a few minutes. Answer from the document excerpts only, and never claim "
    "that an action was performed."
)
ALREADY_DONE_DIRECTIVE = (
    "\nThis action was already carried out earlier in this conversation; the backend did not "
    "repeat it. Tell the student it is already recorded."
)


def recent_tool_calls(conn: psycopg.Connection, guest_session_id: str | None,
                      conversation_id: str | None, window_minutes: int,
                      candidate_id: str | None = None) -> int:
    """Appels d'outils récents de la session (toutes ses conversations), hors appels déjà bloqués."""
    if candidate_id:
        owner_filter, owner = "c.candidate_id = %s", candidate_id
    elif guest_session_id:
        owner_filter, owner = "c.guest_session_id = %s", guest_session_id
    elif conversation_id:
        owner_filter, owner = "c.id = %s", conversation_id
    else:
        return 0
    row = conn.execute(
        f"""
        SELECT count(*) AS calls FROM agent_run r JOIN conversation c ON c.id = r.conversation_id
        WHERE {owner_filter} AND r.status <> 'limited'
          AND r.created_at > now() - make_interval(mins => %s)
        """,
        (owner, window_minutes),
    ).fetchone()
    return int(row["calls"] if isinstance(row, dict) else row[0])


def already_done(conn: psycopg.Connection, conversation_id: str, call: ToolCall) -> bool:
    row = conn.execute(
        """
        SELECT 1 FROM agent_pending_action
        WHERE conversation_id = %s AND tool = %s AND arguments = %s AND status = 'confirmed'
          AND decided_at > now() - make_interval(hours => %s)
        LIMIT 1
        """,
        (conversation_id, call.name, Jsonb(call.arguments), ALREADY_DONE_HOURS),
    ).fetchone()
    return row is not None


# --------------------------------------------------------------------------- 3. confirmation explicite

def _consume(words: list[str], phrases: set[str]) -> bool:
    """Vrai si le message n'est fait QUE de ces expressions (« oui », « oui je confirme »)."""
    position = 0
    while position < len(words):
        for size in range(min(MAX_PHRASE_WORDS, len(words) - position), 0, -1):
            if " ".join(words[position:position + size]) in phrases:
                position += size
                break
        else:
            return False
    return bool(words)


def read_confirmation(message: str) -> str | None:
    """« yes », « no », ou None si le message n'est pas une réponse claire."""
    text = " ".join(re.findall(r"\w+", normalize(message)))
    for phrase in sorted(POLITE_PHRASES, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(phrase)}\b", " ", text)
    words = text.split()
    if _consume(words, YES_PHRASES):
        return "yes"
    if _consume(words, NO_PHRASES):
        return "no"
    return None


STOP_PATTERN = re.compile(
    r"\b(?:annul\w*|abandon\w*|laisse[sz]? tomber|on arrete|arret\w*|stop|plus tard|pas maintenant|"
    r"pas besoin|non merci|ca ne m interesse plus|je ne veux plus|je veux plus|no need|no thanks|"
    r"never ?mind|forget (?:it|about it)|cancel\w*|not now|i don t want|i do not want|i changed my mind|"
    r"ma nhebch|manhebch|ma n7ebch|man7ebch|khalli|5alli|بطلت|ما نحبش|خليها)\b"
)


def wants_to_stop(message: str) -> bool:
    """« non », « annuler », « no need thank you », « laisse tomber » : le candidat arrête la démarche."""
    if read_confirmation(message) == "no":
        return True
    return STOP_PATTERN.search(" ".join(re.findall(r"\w+", normalize(message)))) is not None


def confirmation_question(summary: str, language: str, ttl_minutes: int) -> str:
    if language == "en":
        return (f"Before I go ahead: I will {summary}. Reply \"yes\" to confirm or \"no\" to cancel "
                f"(this request expires in {ttl_minutes} minutes).")
    return (f"Avant de continuer : je vais {summary}. Répondez « oui » pour confirmer ou « non » pour "
            f"annuler (cette demande expire dans {ttl_minutes} minutes).")


def confirmation_directive(summary: str) -> str:
    return (
        "\nThe student asked for an action that changes data: "
        f"{summary}. The backend has NOT done it yet: it waits for the student's explicit "
        "confirmation. Never say that it was done. Do not ask for confirmation yourself: the "
        "system adds the confirmation question after your reply."
    )


CANCELLED_DIRECTIVE = (
    "\nThe student declined the action that was waiting for confirmation, so the backend "
    "cancelled it and nothing was changed. Acknowledge it briefly and offer further help."
)


def _pending(row: dict | None) -> PendingAction | None:
    if not row:
        return None
    return PendingAction(id=str(row["id"]), tool=row["tool"], arguments=row["arguments"] or {},
                         summary=row["summary"], expires_at=row["expires_at"])


def get_pending(conn: psycopg.Connection, conversation_id: str) -> PendingAction | None:
    """Action en attente de la conversation ; celles dont le délai est dépassé expirent ici."""
    conn.execute(
        "UPDATE agent_pending_action SET status = 'expired', decided_at = now() "
        "WHERE conversation_id = %s AND status = 'pending' AND expires_at <= now()",
        (conversation_id,),
    )
    row = conn.execute(
        "SELECT id, tool, arguments, summary, expires_at FROM agent_pending_action "
        "WHERE conversation_id = %s AND status = 'pending'",
        (conversation_id,),
    ).fetchone()
    return _pending(row)


def propose(conn: psycopg.Connection, conversation_id: str, call: ToolCall, summary: str,
            ttl_minutes: int) -> PendingAction:
    """Enregistre l'action en attente (une seule par conversation ; la même n'est pas dupliquée)."""
    with conn.transaction():
        current = get_pending(conn, conversation_id)
        if current and current.tool == call.name and current.arguments == call.arguments:
            return current
        conn.execute(
            "UPDATE agent_pending_action SET status = 'cancelled', decided_at = now() "
            "WHERE conversation_id = %s AND status = 'pending'",
            (conversation_id,),
        )
        row = conn.execute(
            """
            INSERT INTO agent_pending_action (conversation_id, tool, arguments, summary, expires_at)
            VALUES (%s, %s, %s, %s, now() + make_interval(mins => %s))
            RETURNING id, tool, arguments, summary, expires_at
            """,
            (conversation_id, call.name, Jsonb(call.arguments), summary, ttl_minutes),
        ).fetchone()
    return _pending(row)


def close_pending(conn: psycopg.Connection, pending_id: str, status: str) -> bool:
    """Passe l'action à « confirmed » ou « cancelled ». Faux si elle a déjà été traitée :
    deux « oui » envoyés très vite n'exécutent donc l'action qu'une seule fois."""
    row = conn.execute(
        "UPDATE agent_pending_action SET status = %s, decided_at = now() "
        "WHERE id = %s AND status = 'pending' AND expires_at > now() RETURNING id",
        (status, pending_id),
    ).fetchone()
    return row is not None
