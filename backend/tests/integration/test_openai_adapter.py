"""The OpenAI-compatible adapter against a mocked HTTP server (no network)."""

from __future__ import annotations

import json

import httpx
import pytest

from conversa.adapters.llm_openai import OpenAICompatibleChatModel, StructuredOutputMode
from conversa.ports import ChatMessage, LLMError

MESSAGES = [ChatMessage("user", "hi")]


def model_with(handler: httpx.MockTransport, **kw: object) -> OpenAICompatibleChatModel:
    client = httpx.AsyncClient(base_url="http://llm/v1/", transport=handler)
    return OpenAICompatibleChatModel("http://llm/v1", "gemma3:4b", client=client, **kw)  # type: ignore[arg-type]


def sse(*deltas: str) -> bytes:
    lines = ["data: " + json.dumps({"choices": [{"delta": {"content": d}}]}) for d in deltas]
    return ("\n\n".join([*lines, "data: [DONE]"]) + "\n\n").encode()


async def test_stream_yields_content_and_hides_reasoning() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["stream"] is True
        assert body["model"] == "gemma3:4b"
        return httpx.Response(200, content=sse("<think>hmm</think>", "Hello", " there!"))

    model = model_with(httpx.MockTransport(handle))
    assert "".join([c async for c in model.stream(MESSAGES)]) == "Hello there!"


@pytest.mark.parametrize(
    ("mode", "expected_type"),
    [
        (StructuredOutputMode.JSON_SCHEMA, "json_schema"),
        (StructuredOutputMode.JSON_OBJECT, "json_object"),
        (StructuredOutputMode.NONE, None),
    ],
)
async def test_complete_sends_response_format_by_mode(
    mode: StructuredOutputMode, expected_type: str | None
) -> None:
    seen: dict[str, object] = {}

    def handle(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    model = model_with(httpx.MockTransport(handle), structured_mode=mode)
    await model.complete(MESSAGES, json_schema={"title": "Out", "type": "object"})
    fmt = seen.get("response_format")
    assert (fmt or {}).get("type") == expected_type  # type: ignore[union-attr]


async def test_http_error_becomes_llm_error() -> None:
    model = model_with(httpx.MockTransport(lambda r: httpx.Response(500, text="boom")))
    with pytest.raises(LLMError, match="HTTP 500"):
        await model.complete(MESSAGES)


async def test_connection_error_becomes_llm_error() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    model = model_with(httpx.MockTransport(handle))
    with pytest.raises(LLMError, match="Is it running"):
        await model.complete(MESSAGES)
    health = await model.health()
    assert not health.reachable


async def test_health_matches_model_with_or_without_tag() -> None:
    payload = {"data": [{"id": "gemma3:4b"}, {"id": "llama3.2:3b"}]}
    model = model_with(httpx.MockTransport(lambda r: httpx.Response(200, json=payload)))
    assert (await model.health()).model_available
