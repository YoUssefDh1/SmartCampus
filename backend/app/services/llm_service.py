import json

import httpx

from app.core.config import Settings, get_settings
from app.core.errors import AIUnavailableError


def is_qwen3_model(model: str) -> bool:
    return model.casefold().startswith("qwen3")


async def generate_reply(
    messages: list[dict[str, str]],
    *,
    settings: Settings | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> str:
    config = settings or get_settings()
    url = f"{config.llm_base_url.rstrip('/')}/api/chat"
    payload = {
        "model": config.llm_model,
        "messages": messages,
        "stream": False,
        "keep_alive": config.llm_keep_alive,
        "options": {
            "temperature": config.llm_temperature if temperature is None else temperature,
            "num_predict": config.llm_max_tokens if max_tokens is None else max_tokens,
            "num_ctx": config.llm_num_ctx,
        },
    }
    if is_qwen3_model(config.llm_model):
        payload["think"] = False

    try:
        async with httpx.AsyncClient(
            timeout=config.llm_timeout_seconds,
            transport=transport,
        ) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
    except (httpx.TimeoutException, httpx.RequestError, httpx.HTTPStatusError) as exc:
        raise AIUnavailableError(
            "Le service IA est indisponible. Vérifiez qu'Ollama fonctionne et que le modèle configuré est installé."
        ) from exc
    except json.JSONDecodeError as exc:
        raise AIUnavailableError("Le service IA a renvoyé une réponse invalide.") from exc

    try:
        reply = data["message"]["content"]
    except (KeyError, TypeError) as exc:
        raise AIUnavailableError("Le service IA a renvoyé une réponse invalide.") from exc

    if not isinstance(reply, str) or not reply.strip():
        raise AIUnavailableError("Le service IA a renvoyé une réponse vide.")
    return reply.strip()
