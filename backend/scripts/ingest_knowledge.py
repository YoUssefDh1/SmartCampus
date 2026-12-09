#!/usr/bin/env python3
"""Embed official SmartCampus source files and store them in PostgreSQL/pgvector.

With --if-changed, ingestion is skipped when nothing that affects the index changed
since the last run (documents, published versions, embedding model, chunking format).
"""

import argparse
import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.services.rag_service import (  # noqa: E402
    ingest_documents,
    ingest_fingerprint,
    prune_missing_files,
    store_ingest_fingerprint,
    stored_ingest_fingerprint,
)


async def run(documents_dir: str | None, if_changed: bool) -> None:
    settings = get_settings()
    if documents_dir:
        settings = settings.model_copy(update={"rag_documents_dir": documents_dir})
    fingerprint = await asyncio.to_thread(ingest_fingerprint, settings)
    if if_changed and fingerprint == await asyncio.to_thread(stored_ingest_fingerprint, settings):
        print("RAG index already up to date: ingestion skipped.")
        return
    try:
        result = await ingest_documents(settings=settings)
    except FileNotFoundError as exc:
        raise SystemExit(str(exc)) from exc
    # Fichiers renommés ou supprimés : leurs anciens passages ne doivent plus être cités.
    pruned = await asyncio.to_thread(prune_missing_files, settings)
    await asyncio.to_thread(store_ingest_fingerprint, settings, fingerprint)
    print(f"Ingested {result.chunks} chunks from {settings.rag_documents_dir}.")
    if pruned:
        print(f"Removed {pruned} passage(s) of files no longer in the folder.")
    if result.problems:
        # Unreadable documents are skipped instead of stopping the whole index.
        print(f"{len(result.problems)} document(s) need attention:")
        for problem in result.problems:
            print(f"  - {problem}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--documents-dir",
        help="Override RAG_DOCUMENTS_DIR (relative to backend or absolute path).",
    )
    parser.add_argument(
        "--if-changed",
        action="store_true",
        help="Skip ingestion when the index already matches the documents and settings.",
    )
    args = parser.parse_args()
    asyncio.run(run(args.documents_dir, args.if_changed))
