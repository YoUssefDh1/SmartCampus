#!/bin/sh
# Démarrage du backend dans Docker : schéma, données de démo, index RAG, puis API.
set -e

echo "[backend] Migrations..."
python -m app.db.migrate

if [ "${SEED_ON_START:-true}" = "true" ]; then
    echo "[backend] Données de démonstration..."
    python -m app.db.seed
fi

if [ "${RAG_ENABLED:-false}" = "true" ] && [ "${RAG_INGEST_ON_START:-true}" = "true" ]; then
    echo "[backend] Index RAG (seulement si les documents ont changé)..."
    # Ollama absent ou modèle d'embedding non installé : l'API démarre quand même.
    python -m scripts.ingest_knowledge --if-changed \
        || echo "[backend] ATTENTION : indexation RAG impossible (Ollama lancé ? modèle ${RAG_EMBEDDING_MODEL} installé ?)"
fi

echo "[backend] API sur le port 8000"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
