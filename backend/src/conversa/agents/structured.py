"""Reliable structured output from small local models.

Small quantized models break JSON more often than hosted frontier models, so
structured calls use three layers of defence:

1. **Constrained decoding**: the JSON schema is sent to the backend, which
   (on Ollama, llama.cpp, LM Studio) restricts sampling to valid tokens.
2. **Tolerant extraction**: strip code fences / chatter around the object.
3. **Validate and repair**: validate with pydantic; on failure, send the
   validation error back to the model once and ask for a fixed answer.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from conversa.ports import ChatMessage, ChatModel, LLMError

log = logging.getLogger(__name__)

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class StructuredOutputError(LLMError):
    """The model did not produce valid output after all repair attempts."""


@dataclass(frozen=True, slots=True)
class StructuredResult[T: BaseModel]:
    value: T
    attempts: int
    latency_ms: int


def extract_json(text: str) -> str:
    """Return the outermost JSON object in ``text``.

    Handles the usual small-model habits: ```json fences, a sentence before
    the object, trailing commentary after it.
    """
    cleaned = _FENCE.sub("", text.strip())
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found in model output")
    return cleaned[start : end + 1]


async def complete_structured[T: BaseModel](
    model: ChatModel,
    messages: Sequence[ChatMessage],
    output_type: type[T],
    json_schema: dict[str, Any],
    *,
    max_repairs: int = 1,
    temperature: float = 0.0,
    max_tokens: int | None = 800,
) -> StructuredResult[T]:
    conversation = list(messages)
    started = time.perf_counter()
    last_error = ""

    for attempt in range(1, max_repairs + 2):
        raw = await model.complete(
            conversation,
            temperature=temperature,
            max_tokens=max_tokens,
            json_schema=json_schema,
        )
        try:
            value = output_type.model_validate(json.loads(extract_json(raw)))
        except (ValueError, ValidationError) as exc:
            last_error = _short_error(exc)
            log.warning("structured output invalid (attempt %d): %s", attempt, last_error)
            conversation += [
                ChatMessage("assistant", raw),
                ChatMessage(
                    "user",
                    "Your previous reply was not valid. Problem: "
                    f"{last_error}\nReply again with ONLY a JSON object that matches the schema.",
                ),
            ]
            continue
        latency = int((time.perf_counter() - started) * 1000)
        return StructuredResult(value=value, attempts=attempt, latency_ms=latency)

    raise StructuredOutputError(f"invalid structured output after repairs: {last_error}")


def _short_error(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        parts = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()[:5]]
        return "; ".join(parts)
    return str(exc)[:300]
