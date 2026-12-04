"""Préchargement des modèles Ollama au démarrage de l'API.

Ollama ne charge un modèle en mémoire qu'à sa première requête, ce qui prend
plusieurs secondes : sans préchargement, c'est le premier visiteur du chatbot
qui attend. On demande donc à Ollama de charger les modèles dès le démarrage,
en arrière-plan. Une erreur (Ollama arrêté, modèle absent) est seulement
journalisée : l'API démarre normalement et le chat signalera le problème.
"""
import logging
import time

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

WARMUP_TIMEOUT_SECONDS = 180


def _chat_models(settings: Settings) -> list[str]:
    models = [settings.llm_model]
    if settings.rag_enabled and settings.rag_query_rewrite and settings.rag_rewrite_model:
        models.append(settings.rag_rewrite_model)
    return list(dict.fromkeys(models))


async def warm_up_models(
    settings: Settings,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[str]:
    """Charge les modèles utilisés par le chat ; renvoie ceux qui sont prêts."""
    base = settings.llm_base_url.rstrip("/")
    requests = [
        # Une requête sans prompt charge le modèle sans rien générer. Même num_ctx que le
        # chat : sinon Ollama rechargerait le modèle au premier message.
        (model, f"{base}/api/generate", {
            "model": model,
            "keep_alive": settings.llm_keep_alive,
            "options": {"num_ctx": settings.llm_num_ctx},
        })
        for model in _chat_models(settings)
    ]
    if settings.rag_enabled:
        embedding_model = settings.rag_embedding_model
        requests.append((
            embedding_model,
            f"{base}/api/embed",
            {"model": embedding_model, "input": "warmup", "keep_alive": settings.llm_keep_alive},
        ))

    ready = []
    async with httpx.AsyncClient(timeout=WARMUP_TIMEOUT_SECONDS, transport=transport) as client:
        for model, url, payload in requests:
            start = time.perf_counter()
            try:
                response = await client.post(url, json=payload)
                response.raise_for_status()
            except httpx.HTTPError as exc:
                logger.warning("Préchargement du modèle %s impossible : %s", model, exc)
                continue
            ready.append(model)
            logger.info("Modèle %s chargé dans Ollama (%.1f s).", model, time.perf_counter() - start)
    return ready
