"""Index a document as soon as it is published, and remove it when it is withdrawn.

Each request is recorded in `ingestion_job` (schema.sql) so managers can see whether the
assistant can use a document: queued -> running -> succeeded / failed (with the reason).
The work itself runs as a FastAPI background task, after the HTTP response is sent.

A job left `queued` by a server restart is not lost: the startup ingestion
(`scripts.ingest_knowledge --if-changed`) sees the publication changed and rebuilds the index.
"""

import asyncio
import logging
import socket
from uuid import UUID

import psycopg

from app.core.config import get_settings
from app.db.session import get_dict_connection
from app.services import rag_service

logger = logging.getLogger(__name__)

WORKER_NAME = f"api@{socket.gethostname()}"[:100]


def indexing_enabled() -> bool:
    return get_settings().rag_enabled


def enqueue(
    conn: psycopg.Connection,
    document_id: UUID,
    *,
    action: str,
    version_id: UUID | None = None,
    requested_by_id: UUID | None = None,
) -> UUID | None:
    """Record an indexing job in the caller's transaction. Returns None when an identical
    job is already waiting (the unique index `ingestion_job_live_key`)."""
    row = conn.execute(
        """
        INSERT INTO ingestion_job (document_id, version_id, action, requested_by_id, embedding_model)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT DO NOTHING
        RETURNING id
        """,
        (document_id, version_id, action, requested_by_id, get_settings().rag_embedding_model),
    ).fetchone()
    return row["id"] if row else None


def _claim(job_id: UUID) -> dict | None:
    with get_dict_connection() as conn:
        return conn.execute(
            """
            UPDATE ingestion_job
               SET status = 'running', attempt_count = attempt_count + 1, started_at = now(),
                   locked_at = now(), locked_by = %s,
                   current_step = CASE WHEN action = 'delete' THEN 'cleanup' ELSE 'extract' END
             WHERE id = %s AND status = 'queued'
            RETURNING document_id, action
            """,
            (WORKER_NAME, job_id),
        ).fetchone()


def _finish(job_id: UUID, *, error: str | None = None, passages: int | None = None,
            note: str | None = None) -> None:
    """`error` marks the job failed; `note` keeps it succeeded but explains a partial result."""
    with get_dict_connection() as conn:
        conn.execute(
            """
            UPDATE ingestion_job
               SET status = %s, last_error = %s, passages_count = %s, finished_at = now(),
                   locked_at = NULL, locked_by = NULL,
                   current_step = CASE WHEN %s THEN current_step ELSE NULL END
             WHERE id = %s
            """,
            ("failed" if error else "succeeded", error or note, passages, error is not None, job_id),
        )


async def run_job(job_id: UUID) -> None:
    """Background task: index or un-index the job's document and record the outcome."""
    # Database calls run in a thread so the API's event loop is never blocked.
    job = await asyncio.to_thread(_claim, job_id)
    if job is None:
        return
    try:
        if job["action"] == "delete":
            await asyncio.to_thread(rag_service.remove_document_chunks, job["document_id"])
            await asyncio.to_thread(_finish, job_id)
            return
        result = await rag_service.index_document(job["document_id"])
    except Exception as exc:  # noqa: BLE001 - every failure must be visible to the manager
        logger.exception("Indexing job %s failed", job_id)
        await asyncio.to_thread(_finish, job_id, error=_describe(exc))
        return
    # A partly scanned PDF is indexed, but the manager is told which pages were skipped.
    await asyncio.to_thread(
        _finish, job_id, passages=result.chunks, note="\n".join(result.problems) or None
    )


def _describe(exc: Exception) -> str:
    if isinstance(exc, rag_service.DocumentExtractionError):
        return f"Document illisible : {exc}"
    message = str(exc) or exc.__class__.__name__
    return f"Indexation impossible : {message}"[:2000]
