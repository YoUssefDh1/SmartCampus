"""Synchronisation des documents officiels avec la base vectorielle (RAG).

1. Enregistrement : le trigger `trg_document_source_ingestion` (migration 004) ajoute
   un traitement dans `ingestion_job` à chaque ajout, modification ou retrait d'un
   document publié, dans la transaction du changement.
2. Traitement : un worker lancé avec l'API (`run_worker`) prend les traitements en
   attente un par un (FOR UPDATE SKIP LOCKED : plusieurs processus peuvent tourner),
   extrait, découpe, calcule les embeddings et met à jour `rag_chunks`. Chaque
   traitement passe par queued (en attente) -> running (en cours, avec l'étape
   courante) -> succeeded (terminé) ou failed (échoué, avec la raison).
3. Relance : une erreur passagère (Ollama arrêté…) est relancée automatiquement, avec
   un délai qui double, jusqu'à max_attempts ; un responsable peut aussi relancer
   (`request_reindex`). Un traitement remet toujours l'index dans l'état actuel du
   document en remplaçant ses passages : le relancer ne crée jamais de doublons.
"""

import asyncio
import logging
import socket
from uuid import UUID

import psycopg

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.db.session import get_dict_connection
from app.services import rag_service

logger = logging.getLogger(__name__)

WORKER_NAME = f"api@{socket.gethostname()}"[:100]

JOB_COLUMNS = """
    id, document_id, version_id, action, status, current_step, attempt_count, max_attempts,
    run_after, embedding_model, passages_count, last_error, requested_by_id, created_at,
    started_at, finished_at
"""

_wake_event: asyncio.Event | None = None
_worker_loop: asyncio.AbstractEventLoop | None = None


# --- Demandes ---------------------------------------------------------------

def set_actor(conn: psycopg.Connection, user_id: UUID | None) -> None:
    """Make the change's author visible to the trigger (transaction-local setting)."""
    conn.execute("SELECT set_config('smartcampus.actor_id', %s, true)", (str(user_id or ""),))


def request_reindex(conn: psycopg.Connection, document_id: UUID, requested_by_id: UUID | None) -> dict:
    """Queue a manual re-indexing (e.g. after a failure). If one is already waiting or
    running, that one is returned instead of creating a duplicate."""
    with conn.transaction():
        row = conn.execute(
            """
            INSERT INTO ingestion_job (document_id, action, requested_by_id)
            VALUES (%s, 'reindex', %s)
            ON CONFLICT DO NOTHING
            RETURNING """ + JOB_COLUMNS,
            (document_id, requested_by_id),
        ).fetchone()
        if row is None:
            row = conn.execute(
                f"SELECT {JOB_COLUMNS} FROM ingestion_job WHERE document_id = %s AND action = 'reindex' "
                "AND status IN ('queued', 'running') ORDER BY created_at DESC LIMIT 1",
                (document_id,),
            ).fetchone()
    if row is None:
        raise NotFoundError("Traitement introuvable.")
    return row


def list_jobs(conn: psycopg.Connection, document_id: UUID, limit: int = 50) -> list[dict]:
    return conn.execute(
        f"SELECT {JOB_COLUMNS} FROM ingestion_job WHERE document_id = %s ORDER BY created_at DESC LIMIT %s",
        (document_id, limit),
    ).fetchall()


def wake() -> None:
    """Tell the worker that new work is waiting (no effect when it is not running).
    Safe to call from the threads that run the synchronous endpoints."""
    if _wake_event is not None and _worker_loop is not None and not _worker_loop.is_closed():
        _worker_loop.call_soon_threadsafe(_wake_event.set)


# --- Traitement -------------------------------------------------------------

def _claim(document_id: UUID | None) -> dict | None:
    """Take the oldest ready job. A document is never processed by two jobs at once."""
    settings = get_settings()
    document_filter = "AND j.document_id = %(document_id)s" if document_id else ""
    with get_dict_connection() as conn:
        return conn.execute(
            f"""
            UPDATE ingestion_job
               SET status = 'running', attempt_count = attempt_count + 1, started_at = now(),
                   finished_at = NULL, locked_at = now(), locked_by = %(worker)s,
                   embedding_model = %(model)s, current_step = NULL
             WHERE id = (
                   SELECT j.id FROM ingestion_job j
                    WHERE j.status = 'queued' AND j.run_after <= now() {document_filter}
                      AND NOT EXISTS (SELECT 1 FROM ingestion_job r
                                       WHERE r.document_id = j.document_id AND r.status = 'running')
                    ORDER BY j.created_at
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1)
            RETURNING id, document_id, action, attempt_count, max_attempts
            """,
            {"worker": WORKER_NAME, "model": settings.rag_embedding_model, "document_id": document_id},
        ).fetchone()


def _set_step(job_id: UUID, step: str) -> None:
    with get_dict_connection() as conn:
        conn.execute("UPDATE ingestion_job SET current_step = %s, locked_at = now() WHERE id = %s",
                     (step, job_id))


def _succeed(job: dict, result: rag_service.IngestResult) -> None:
    with get_dict_connection() as conn, conn.transaction():
        conn.execute(
            """
            UPDATE ingestion_job
               SET status = 'succeeded', current_step = NULL, passages_count = %s, last_error = %s,
                   finished_at = now(), locked_at = NULL, locked_by = NULL
             WHERE id = %s
            """,
            # Succès avec remarque : pages ignorées d'un PDF scanné en partie.
            (result.chunks, "\n".join(result.problems) or None, job["id"]),
        )
        # Les traitements plus anciens encore en attente pour ce document sont couverts :
        # celui-ci a synchronisé son état actuel.
        conn.execute(
            """
            UPDATE ingestion_job
               SET status = 'cancelled', finished_at = now(),
                   last_error = 'Couvert par un traitement plus récent du même document.'
             WHERE document_id = %s AND status = 'queued' AND id <> %s
               AND created_at <= (SELECT started_at FROM ingestion_job WHERE id = %s)
            """,
            (job["document_id"], job["id"], job["id"]),
        )


def _fail(job: dict, exc: Exception) -> None:
    settings = get_settings()
    # Un fichier illisible le restera : inutile de relancer tant qu'une nouvelle version
    # n'est pas publiée. Les autres erreurs (Ollama, base) sont souvent passagères.
    permanent = isinstance(exc, rag_service.DocumentExtractionError)
    retry = not permanent and job["attempt_count"] < job["max_attempts"]
    delay = settings.rag_index_retry_seconds * 2 ** (job["attempt_count"] - 1)
    with get_dict_connection() as conn:
        conn.execute(
            """
            UPDATE ingestion_job
               SET status = %s, last_error = %s, locked_at = NULL, locked_by = NULL,
                   run_after = CASE WHEN %s THEN now() + make_interval(secs => %s) ELSE run_after END,
                   finished_at = CASE WHEN %s THEN NULL ELSE now() END
             WHERE id = %s
            """,
            ("queued" if retry else "failed", _describe(exc, retry), retry, delay, retry, job["id"]),
        )


def _describe(exc: Exception, retry: bool) -> str:
    if isinstance(exc, rag_service.DocumentExtractionError):
        message = f"Document illisible : {exc}"
    else:
        message = f"Indexation impossible : {str(exc) or exc.__class__.__name__}"
    if retry:
        message += " (nouvelle tentative automatique prévue)"
    return message[:2000]


async def _run(job: dict) -> None:
    async def on_step(step: str) -> None:
        await asyncio.to_thread(_set_step, job["id"], step)

    try:
        result = await rag_service.index_document(job["document_id"], on_step=on_step)
    except Exception as exc:  # noqa: BLE001 - every failure is recorded on the job
        logger.warning("Indexing job %s failed: %s", job["id"], exc)
        await asyncio.to_thread(_fail, job, exc)
        return
    await asyncio.to_thread(_succeed, job, result)


async def process_pending(*, document_id: UUID | None = None, limit: int | None = None) -> int:
    """Process ready jobs (optionally of one document) until none is left. Returns the
    number of jobs processed."""
    processed = 0
    while limit is None or processed < limit:
        job = await asyncio.to_thread(_claim, document_id)
        if job is None:
            break
        await _run(job)
        processed += 1
    return processed


def recover_stale_jobs() -> int:
    """Requeue jobs left 'running' by a process that stopped mid-work."""
    settings = get_settings()
    with get_dict_connection() as conn:
        rows = conn.execute(
            """
            UPDATE ingestion_job
               SET status = CASE WHEN attempt_count < max_attempts THEN 'queued' ELSE 'failed' END,
                   finished_at = CASE WHEN attempt_count < max_attempts THEN NULL ELSE now() END,
                   last_error = 'Traitement interrompu (arrêt du serveur) : remis en attente.',
                   locked_at = NULL, locked_by = NULL
             WHERE status = 'running' AND locked_at < now() - make_interval(secs => %s)
            RETURNING id
            """,
            (settings.rag_index_stale_seconds,),
        ).fetchall()
    return len(rows)


async def run_worker(stop: asyncio.Event) -> None:
    """Background loop started with the API: handles the queue until `stop` is set."""
    global _wake_event, _worker_loop
    _wake_event = asyncio.Event()
    _worker_loop = asyncio.get_running_loop()
    settings = get_settings()
    logger.info("Indexing worker started (%s)", WORKER_NAME)
    while not stop.is_set():
        # Cleared before the work: a change made while processing wakes the next round.
        _wake_event.clear()
        try:
            recovered = await asyncio.to_thread(recover_stale_jobs)
            if recovered:
                logger.warning("Requeued %s interrupted indexing job(s)", recovered)
            await process_pending()
        except Exception:  # noqa: BLE001 - the worker must survive a database hiccup
            logger.exception("Indexing worker iteration failed")
        waiters = [asyncio.create_task(stop.wait()), asyncio.create_task(_wake_event.wait())]
        await asyncio.wait(waiters, timeout=settings.rag_index_poll_seconds,
                           return_when=asyncio.FIRST_COMPLETED)
        for waiter in waiters:
            waiter.cancel()
    _wake_event = _worker_loop = None
