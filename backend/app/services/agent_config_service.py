"""Configuration de l'agent : outils métier et sources autorisés.

Deux niveaux, enregistrés dans agent_setting (migration 014) :
- global (institution_id NULL), géré par l'administrateur : tout outil, et les deux familles
  de sources (fiches du dossier, documents téléversés) pour toutes les écoles ;
- par école, géré par son responsable : les outils qui portent sur une formation de l'école
  (frais, conditions, fiche, plan d'études, comparaison) et les sources de l'école.
S'y ajoute l'interrupteur `agent_enabled` de chaque document téléversé.

Aucune ligne = tout est autorisé. La règle la plus stricte l'emporte : un outil désactivé au
niveau global l'est pour toutes les écoles.

Application : la recherche (rag_service._candidates) filtre les passages en SQL, et l'étape
outils (tool_agent_service) vérifie `AgentPolicy.tool_allowed` avant chaque outil. Les deux
lisent la base à chaque message : un changement s'applique au message suivant.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from uuid import UUID

import psycopg

from app.agents import tools
from app.core.errors import ForbiddenError, NotFoundError, UnprocessableError
from app.core.security import Actor, Role
from app.schemas.agent_config import (AgentConfigOut, AgentSettingsOut, AgentSettingsUpdate, AgentSourceOut,
                                      AgentToolOut)
from app.services import db_utils

# Outils qui portent sur une ou plusieurs formations : on sait à quelle école ils s'appliquent.
SCHOOL_TOOLS = frozenset(tools.PROGRAM_TOOLS | {"comparer_formations"})
MAX_LISTED_DOCUMENTS = 500


# --------------------------------------------------------------------------- politique appliquée

@dataclass(frozen=True)
class AgentPolicy:
    disabled_tools: frozenset[str] = frozenset()
    disabled_tools_by_school: dict[str, frozenset[str]] = field(default_factory=dict)

    def tool_allowed(self, name: str, schools: Iterable[str] = ()) -> bool:
        if name in self.disabled_tools:
            return False
        return not any(name in self.disabled_tools_by_school.get(school, frozenset()) for school in schools)


def load_policy(conn: psycopg.Connection) -> AgentPolicy:
    rows = conn.execute(
        "SELECT i.code, s.disabled_tools FROM agent_setting s "
        "LEFT JOIN institution i ON i.id = s.institution_id"
    ).fetchall()
    disabled: frozenset[str] = frozenset()
    by_school: dict[str, frozenset[str]] = {}
    for row in rows:
        code, names = (row["code"], row["disabled_tools"]) if isinstance(row, dict) else row
        if code is None:
            disabled = frozenset(names or ())
        else:
            by_school[code] = frozenset(names or ())
    return AgentPolicy(disabled, by_school)


# --------------------------------------------------------------------------- lecture

def _settings_rows(conn: psycopg.Connection) -> dict[str | None, dict]:
    rows = conn.execute(
        """SELECT i.code AS school, s.disabled_tools, s.knowledge_base_enabled, s.uploaded_documents_enabled,
                  s.updated_at, s.updated_by_id
             FROM agent_setting s LEFT JOIN institution i ON i.id = s.institution_id"""
    ).fetchall()
    return {row["school"]: row for row in rows}


def _settings_out(school: str | None, row: dict | None) -> AgentSettingsOut:
    if row is None:
        return AgentSettingsOut(school=school, disabled_tools=[], knowledge_base_enabled=True,
                                uploaded_documents_enabled=True)
    return AgentSettingsOut(school=school, disabled_tools=sorted(row["disabled_tools"] or []),
                            knowledge_base_enabled=row["knowledge_base_enabled"],
                            uploaded_documents_enabled=row["uploaded_documents_enabled"],
                            updated_at=row["updated_at"], updated_by_id=row["updated_by_id"])


def _visible_schools(conn: psycopg.Connection, actor: Actor) -> list[str]:
    if actor.is_manager:
        return [actor.institution_code] if actor.institution_code else []
    return [row["code"] for row in conn.execute("SELECT code FROM institution ORDER BY code").fetchall()]


def get_config(conn: psycopg.Connection, actor: Actor) -> AgentConfigOut:
    rows = _settings_rows(conn)
    schools = _visible_schools(conn, actor)
    global_settings = _settings_out(None, rows.get(None))
    school_settings = [_settings_out(code, rows.get(code)) for code in schools]
    tool_list = [
        AgentToolOut(
            name=tool.name, description=tool.description, kind=tool.kind,
            roles=sorted(tool.allowed_roles), school_scoped=tool.name in SCHOOL_TOOLS,
            enabled=tool.name not in global_settings.disabled_tools,
            disabled_for_schools=[s.school for s in school_settings if tool.name in s.disabled_tools],
        )
        for tool in tools.TOOLS.values()
    ]
    return AgentConfigOut(tools=tool_list, global_settings=global_settings, schools=school_settings)


# --------------------------------------------------------------------------- modification

def _check_tools(names: list[str], *, school_level: bool) -> list[str]:
    unknown = sorted(set(names) - set(tools.TOOLS))
    if unknown:
        raise UnprocessableError(f"Outils inconnus : {', '.join(unknown)}.")
    if school_level:
        global_only = sorted(set(names) - SCHOOL_TOOLS)
        if global_only:
            raise UnprocessableError(
                "Ces outils ne portent pas sur une formation et se règlent seulement au niveau global : "
                f"{', '.join(global_only)}.")
    return sorted(set(names))


def _save(conn: psycopg.Connection, actor: Actor, institution_id: UUID | None, school: str | None,
          body: AgentSettingsUpdate, disabled: list[str]) -> UUID:
    with conn.transaction():
        row = conn.execute(
            """INSERT INTO agent_setting (institution_id, disabled_tools, knowledge_base_enabled,
                                          uploaded_documents_enabled, updated_by_id, updated_at)
               VALUES (%s, %s, %s, %s, %s, now())
               ON CONFLICT ((institution_id IS NULL)) WHERE institution_id IS NULL
               DO UPDATE SET disabled_tools = EXCLUDED.disabled_tools,
                             knowledge_base_enabled = EXCLUDED.knowledge_base_enabled,
                             uploaded_documents_enabled = EXCLUDED.uploaded_documents_enabled,
                             updated_by_id = EXCLUDED.updated_by_id, updated_at = now()
               RETURNING id""" if institution_id is None else
            """INSERT INTO agent_setting (institution_id, disabled_tools, knowledge_base_enabled,
                                          uploaded_documents_enabled, updated_by_id, updated_at)
               VALUES (%s, %s, %s, %s, %s, now())
               ON CONFLICT (institution_id)
               DO UPDATE SET disabled_tools = EXCLUDED.disabled_tools,
                             knowledge_base_enabled = EXCLUDED.knowledge_base_enabled,
                             uploaded_documents_enabled = EXCLUDED.uploaded_documents_enabled,
                             updated_by_id = EXCLUDED.updated_by_id, updated_at = now()
               RETURNING id""",
            (institution_id, disabled, body.knowledge_base_enabled, body.uploaded_documents_enabled,
             actor.user_id),
        ).fetchone()
        db_utils.audit(conn, actor, "agent_config.update", "agent_setting", row["id"], {
            "school": school,
            "disabled_tools": disabled,
            "knowledge_base_enabled": body.knowledge_base_enabled,
            "uploaded_documents_enabled": body.uploaded_documents_enabled,
        })
    return row["id"]


def update_global(conn: psycopg.Connection, actor: Actor, body: AgentSettingsUpdate) -> AgentConfigOut:
    if actor.role != Role.ADMIN:
        raise ForbiddenError("Seul l'administrateur modifie la configuration globale de l'agent.")
    _save(conn, actor, None, None, body, _check_tools(body.disabled_tools, school_level=False))
    return get_config(conn, actor)


def update_school(conn: psycopg.Connection, actor: Actor, school: str,
                  body: AgentSettingsUpdate) -> AgentConfigOut:
    row = conn.execute("SELECT id, code FROM institution WHERE code = %s", (school.upper(),)).fetchone()
    if not row:
        raise NotFoundError("École introuvable.")
    if not actor.can_manage_institution(row["id"]):
        raise ForbiddenError("Vous ne pouvez modifier que la configuration de votre école.")
    _save(conn, actor, row["id"], row["code"], body, _check_tools(body.disabled_tools, school_level=True))
    return get_config(conn, actor)


def set_document_enabled(conn: psycopg.Connection, actor: Actor, document_id: UUID, enabled: bool) -> AgentSourceOut:
    document = conn.execute(
        "SELECT institution_id FROM document_source WHERE id = %s AND deleted_at IS NULL", (document_id,)
    ).fetchone()
    if not document:
        raise NotFoundError("Document introuvable.")
    if not actor.can_manage_institution(document["institution_id"]):
        raise ForbiddenError("Ce document appartient à une autre école.")
    with conn.transaction():
        conn.execute("UPDATE document_source SET agent_enabled = %s WHERE id = %s", (enabled, document_id))
        db_utils.audit(conn, actor, "agent_config.document", "document_source", document_id,
                       {"agent_enabled": enabled})
    return next(source for source in list_sources(conn, actor) if source.document_id == document_id)


# --------------------------------------------------------------------------- sources

def _rag_index_exists(conn: psycopg.Connection) -> bool:
    return conn.execute("SELECT to_regclass('public.rag_chunks') IS NOT NULL AS present").fetchone()["present"]


def _scope_allows(rows: dict[str | None, dict], school: str | None, column: str, label: str) -> str | None:
    """Raison du refus, ou None si le réglage global et celui de l'école autorisent la source.
    `label` est déjà accordé : « Fiches officielles du dossier désactivées »."""
    global_row = rows.get(None)
    if global_row is not None and not global_row[column]:
        return f"{label} pour toutes les écoles."
    school_row = rows.get(school) if school else None
    if school_row is not None and not school_row[column]:
        return f"{label} pour {school}."
    return None


def list_sources(conn: psycopg.Connection, actor: Actor, school: str | None = None) -> list[AgentSourceOut]:
    """Sources que l'agent peut consulter, avec l'état effectif de chacune."""
    from app.services.rag_service import _humanize_source_title

    rows = _settings_rows(conn)
    codes = {row["code"].casefold(): row["code"] for row in conn.execute("SELECT code FROM institution").fetchall()}
    visible = set(_visible_schools(conn, actor))
    if school:
        visible &= {school.upper()}
    indexed = _rag_index_exists(conn)
    sources: list[AgentSourceOut] = []

    if indexed:
        for row in conn.execute(
            """SELECT source_path, min(title) AS title, count(*) AS passages
                 FROM rag_chunks WHERE document_id IS NULL GROUP BY source_path ORDER BY source_path"""
        ).fetchall():
            name = PurePosixPath(row["source_path"].replace("\\", "/")).name
            owner = codes.get(name.split("-", 1)[0].casefold())
            if owner is not None and owner not in visible:
                continue
            if owner is None and actor.is_manager:
                continue  # fichier commun : réglé par l'administrateur
            reason = _scope_allows(rows, owner, "knowledge_base_enabled",
                                   "Fiches officielles du dossier désactivées")
            sources.append(AgentSourceOut(
                kind="knowledge_base", file=name, title=_humanize_source_title(row["title"]), school=owner,
                passages=row["passages"], allowed=reason is None, reason=reason,
            ))

    passages_sql = ("(SELECT count(*) FROM rag_chunks c WHERE c.document_id = d.id "
                    "AND c.document_version_id = d.current_version_id)" if indexed else "0")
    for row in conn.execute(
        f"""SELECT d.id, d.title, d.original_filename, d.status, d.agent_enabled, i.code AS school,
                   p.code AS program_code, {passages_sql} AS passages
              FROM document_source d
              JOIN institution i ON i.id = d.institution_id
              LEFT JOIN program p ON p.id = d.program_id
             WHERE d.deleted_at IS NULL AND i.code = ANY(%s)
             ORDER BY i.code, d.title
             LIMIT {MAX_LISTED_DOCUMENTS}""",
        (sorted(visible),),
    ).fetchall():
        reason = None
        if row["status"] != "active":
            reason = f"Document non publié (statut : {row['status']})."
        elif not row["agent_enabled"]:
            reason = "Retiré des réponses de l'agent."
        else:
            reason = _scope_allows(rows, row["school"], "uploaded_documents_enabled",
                                   "Documents téléversés désactivés")
        if reason is None and not row["passages"]:
            reason = "Aucun passage indexé (indexation en attente ou en échec)."
        sources.append(AgentSourceOut(
            kind="document", document_id=row["id"], file=row["original_filename"], title=row["title"],
            school=row["school"], program_code=row["program_code"], document_status=row["status"],
            agent_enabled=row["agent_enabled"], passages=row["passages"], allowed=reason is None, reason=reason,
        ))
    return sources
