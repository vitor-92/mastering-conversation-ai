"""Adapter for any server that speaks the OpenAI chat-completions API.

One adapter covers Ollama (``/v1``), LM Studio, llama.cpp ``llama-server``,
vLLM and hosted OpenAI-compatible APIs. See ADR 0002.
"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator, Sequence
from enum import StrEnum
from typing import Any

import httpx

from conversa.ports import ChatMessage, LLMError, ModelHealth

log = logging.getLogger(__name__)


class StructuredOutputMode(StrEnum):
    """How to ask the backend for JSON. Not every server supports every mode."""

    JSON_SCHEMA = "json_schema"  # constrained decoding to the exact schema (best)
    JSON_OBJECT = "json_object"  # "some valid JSON" only
    NONE = "none"  # prompt-only; rely on extraction + repair


class OpenAICompatibleChatModel:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        api_key: str = "local",
        timeout_s: float = 120.0,
        structured_mode: StructuredOutputMode = StructuredOutputMode.JSON_SCHEMA,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._model = model
        self._structured_mode = structured_mode
        self._client = client or httpx.AsyncClient(
            base_url=base_url.rstrip("/") + "/",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=httpx.Timeout(timeout_s, connect=5.0),
        )

    @property
    def model_name(self) -> str:
        return self._model

    async def aclose(self) -> None:
        await self._client.aclose()

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        body = self._body(messages, temperature, max_tokens) | {"stream": True}
        visible = ReasoningFilter()
        try:
            async with self._client.stream("POST", "chat/completions", json=body) as response:
                await _raise_for_status(response)
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line.removeprefix("data:").strip()
                    if data == "[DONE]":
                        break
                    chunk = json.loads(data)
                    choices = chunk.get("choices") or [{}]
                    # Only ``content`` is user-facing. Reasoning models may also
                    # send ``reasoning``/``reasoning_content``: ignored on purpose.
                    delta = choices[0].get("delta", {}).get("content")
                    if delta and (text := visible.feed(delta)):
                        yield text
        except httpx.HTTPError as exc:
            raise LLMError(_describe(exc)) from exc
        if tail := visible.flush():
            yield tail

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        body = self._body(messages, temperature, max_tokens)
        if json_schema is not None:
            body |= self._response_format(json_schema)
        try:
            response = await self._client.post("chat/completions", json=body)
            await _raise_for_status(response)
        except httpx.HTTPError as exc:
            raise LLMError(_describe(exc)) from exc
        payload = response.json()
        try:
            content = payload["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"unexpected response shape: {str(payload)[:200]}") from exc
        return strip_reasoning(content)

    async def health(self) -> ModelHealth:
        try:
            response = await self._client.get("models", timeout=5.0)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            return ModelHealth(reachable=False, model_available=False, detail=_describe(exc))
        ids = [m.get("id", "") for m in response.json().get("data", [])]
        available = any(i == self._model or i.split(":")[0] == self._model for i in ids)
        detail = "ok" if available else f"model '{self._model}' not found; available: {ids[:10]}"
        return ModelHealth(reachable=True, model_available=available, detail=detail)

    def _body(
        self, messages: Sequence[ChatMessage], temperature: float, max_tokens: int | None
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": self._model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
        }
        if max_tokens is not None:
            body["max_tokens"] = max_tokens
        return body

    def _response_format(self, schema: dict[str, Any]) -> dict[str, Any]:
        match self._structured_mode:
            case StructuredOutputMode.JSON_SCHEMA:
                name = str(schema.get("title", "output"))
                return {
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {"name": name, "schema": schema, "strict": True},
                    }
                }
            case StructuredOutputMode.JSON_OBJECT:
                return {"response_format": {"type": "json_object"}}
            case StructuredOutputMode.NONE:
                return {}


class ReasoningFilter:
    """Removes ``<think>...</think>`` blocks from a token stream.

    Some local reasoning models (Qwen3, DeepSeek-R1 distills) inline their
    chain of thought in ``content``. Tags can be split across chunks, so this
    buffers just enough text to decide.
    """

    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self) -> None:
        self._buffer = ""
        self._inside = False
        self._started = False

    def feed(self, chunk: str) -> str:
        self._buffer += chunk
        out: list[str] = []
        while True:
            tag = self.CLOSE if self._inside else self.OPEN
            idx = self._buffer.find(tag)
            if idx >= 0:
                if not self._inside:
                    out.append(self._buffer[:idx])
                self._buffer = self._buffer[idx + len(tag) :]
                self._inside = not self._inside
                continue
            # Hold back a possible partial tag ("<thi") until the next chunk.
            cut = len(self._buffer) - _partial_suffix(self._buffer, tag)
            head, self._buffer = self._buffer[:cut], self._buffer[cut:]
            if not self._inside:
                out.append(head)
            return self._visible("".join(out))

    def flush(self) -> str:
        rest, self._buffer = self._buffer, ""
        return "" if self._inside else self._visible(rest)

    def _visible(self, text: str) -> str:
        # Models usually emit blank lines after </think>: drop leading whitespace.
        if not self._started:
            text = text.lstrip()
            self._started = bool(text)
        return text


def _partial_suffix(text: str, tag: str) -> int:
    for size in range(min(len(tag) - 1, len(text)), 0, -1):
        if tag.startswith(text[-size:]):
            return size
    return 0


def strip_reasoning(text: str) -> str:
    f = ReasoningFilter()
    return (f.feed(text) + f.flush()).strip()


async def _raise_for_status(response: httpx.Response) -> None:
    if response.is_success:
        return
    body = (await response.aread()).decode("utf-8", "replace")[:300]
    raise LLMError(f"model server returned HTTP {response.status_code}: {body}")


def _describe(exc: httpx.HTTPError) -> str:
    if isinstance(exc, httpx.ConnectError):
        return "cannot connect to the model server. Is it running?"
    if isinstance(exc, httpx.TimeoutException):
        return "the model server timed out. The model may still be loading - try again."
    return f"{type(exc).__name__}: {exc}"
