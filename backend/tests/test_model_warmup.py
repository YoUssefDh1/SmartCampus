import asyncio
import json

import httpx

from app.core.config import Settings
from app.services.model_warmup import warm_up_models


def _recording_transport(fail_paths=()):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.path, json.loads(request.read())))
        if request.url.path in fail_paths:
            return httpx.Response(404, json={"error": "model not found"})
        return httpx.Response(200, json={})

    return httpx.MockTransport(handler), calls


def test_warmup_loads_chat_and_embedding_models_with_keep_alive():
    transport, calls = _recording_transport()
    settings = Settings(llm_model="mistral:latest", rag_enabled=True, llm_num_ctx=4096,
                        rag_embedding_model="nomic-embed-text-v2-moe", llm_keep_alive="45m")

    ready = asyncio.run(warm_up_models(settings, transport=transport))

    assert ready == ["mistral:latest", "nomic-embed-text-v2-moe"]
    assert calls == [
        ("/api/generate", {"model": "mistral:latest", "keep_alive": "45m",
                           "options": {"num_ctx": 4096}}),
        ("/api/embed", {"model": "nomic-embed-text-v2-moe", "input": "warmup", "keep_alive": "45m"}),
    ]


def test_warmup_includes_separate_rewrite_model_and_skips_embeddings_without_rag():
    transport, calls = _recording_transport()

    asyncio.run(warm_up_models(
        Settings(llm_model="mistral:latest", rag_enabled=False, rag_rewrite_model="gemma3:4b"),
        transport=transport,
    ))
    assert [payload["model"] for _path, payload in calls] == ["mistral:latest"]

    calls.clear()
    asyncio.run(warm_up_models(
        Settings(llm_model="mistral:latest", rag_enabled=True, rag_rewrite_model="gemma3:4b"),
        transport=transport,
    ))
    assert [payload["model"] for _path, payload in calls][:2] == ["mistral:latest", "gemma3:4b"]


def test_warmup_failure_is_logged_not_raised(caplog):
    transport, _calls = _recording_transport(fail_paths={"/api/generate"})

    ready = asyncio.run(warm_up_models(Settings(rag_enabled=True), transport=transport))

    assert ready == [Settings().rag_embedding_model]
    assert "Préchargement du modèle" in caplog.text


def test_unreachable_ollama_does_not_raise():
    def unreachable(_request):
        raise httpx.ConnectError("refused")

    ready = asyncio.run(warm_up_models(
        Settings(rag_enabled=True), transport=httpx.MockTransport(unreachable)
    ))

    assert ready == []


def test_generate_reply_and_embeddings_send_keep_alive():
    from app.services.embedding_service import embed_texts
    from app.services.llm_service import generate_reply

    transport, calls = _recording_transport()

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.path, json.loads(request.read())))
        if request.url.path == "/api/embed":
            return httpx.Response(200, json={"embeddings": [[0.1]]})
        return httpx.Response(200, json={"message": {"content": "ok"}})

    settings = Settings(llm_keep_alive="-1")
    asyncio.run(generate_reply([{"role": "user", "content": "x"}], settings=settings,
                               transport=httpx.MockTransport(handler)))
    asyncio.run(embed_texts(["x"], settings=settings, transport=httpx.MockTransport(handler)))

    assert [payload["keep_alive"] for _path, payload in calls] == ["-1", "-1"]
