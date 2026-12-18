"""Model doubles that need no GPU.

- ``ScriptedChatModel``: returns pre-programmed replies. For unit tests.
- ``DemoChatModel``: a tiny rule-based stand-in so the whole UI can be tried
  (and CI can run end-to-end) without installing a local LLM. It is NOT a
  language model and the UI says so.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Any

from conversa.ports import ChatMessage, LLMError, ModelHealth


@dataclass
class ScriptedChatModel:
    """Replays ``replies`` in order and records every request it receives."""

    replies: list[str] = field(default_factory=list)
    model_name: str = "scripted"
    calls: list[dict[str, Any]] = field(default_factory=list)
    fail_with: str | None = None

    def _next(self, messages: Sequence[ChatMessage], **kwargs: Any) -> str:
        self.calls.append({"messages": list(messages), **kwargs})
        if self.fail_with:
            raise LLMError(self.fail_with)
        if not self.replies:
            raise AssertionError("ScriptedChatModel ran out of replies")
        return self.replies.pop(0)

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        reply = self._next(messages, temperature=temperature, stream=True)
        for word in re.findall(r"\S+\s*", reply):
            yield word

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        return self._next(messages, temperature=temperature, json_schema=json_schema)

    async def health(self) -> ModelHealth:
        return ModelHealth(reachable=True, model_available=True, detail="scripted")


# --- demo -----------------------------------------------------------------------

_RULES: list[tuple[re.Pattern[str], str, str, str]] = [
    # (pattern, replacement, category, explanation in pt-BR)
    (
        re.compile(r"\bI have (\d+) years( old)?\b", re.I),
        r"I am \1 years old",
        "be-vs-have",
        'Para idade, o inglês usa "to be": I am 25 years old.',
    ),
    (
        re.compile(r"\bI am agree\b", re.I),
        "I agree",
        "be-vs-have",
        '"Agree" já é verbo: não precisa de "am".',
    ),
    (
        re.compile(r"^(is|was) (\w+)", re.I),
        r"It \1 \2",
        "subject-omission",
        'Em inglês a frase precisa de sujeito: use "it".',
    ),
    (
        re.compile(r"\bI am (developer|teacher|doctor|student|designer|nurse|lawyer)\b", re.I),
        r"I am a \1",
        "articles",
        'Profissões levam "a/an" em inglês.',
    ),
    (
        re.compile(r"\bI am (engineer|architect|accountant|analyst|artist)\b", re.I),
        r"I am an \1",
        "articles",
        'Profissões levam "a/an" em inglês; antes de som de vogal, use "an".',
    ),
    (
        re.compile(r"\bin (monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I),
        r"on \1",
        "prepositions",
        'Dias da semana usam "on".',
    ),
    (re.compile(r"\bdepends? of\b", re.I), "depends on", "prepositions", 'O certo é "depend on".'),
    (
        re.compile(r"\b(he|she|it) (work|like|want|live|need|play)\b", re.I),
        r"\1 \2s",
        "third-person-s",
        "Com he/she/it, o verbo no presente ganha -s.",
    ),
    (
        re.compile(r"\bI no (\w+)", re.I),
        r"I don't \1",
        "questions-negatives",
        'Para negar, use "don\'t" antes do verbo.',
    ),
    (
        re.compile(r"\byesterday I go\b", re.I),
        "yesterday I went",
        "past-tense",
        'Ação terminada no passado: "went", não "go".',
    ),
    (
        re.compile(r"\bI live here since\b", re.I),
        "I have lived here since",
        "present-perfect",
        'Com "since", use o present perfect.',
    ),
    (
        re.compile(r"\bI pretend to\b", re.I),
        "I intend to",
        "false-friend",
        '"Pretend" significa fingir. Para "pretender", use "intend" ou "plan".',
    ),
    (
        re.compile(r"\binformations\b", re.I),
        "information",
        "countable-uncountable",
        '"Information" é incontável: não tem plural.',
    ),
    (
        re.compile(r"\bmake a question\b", re.I),
        "ask a question",
        "collocation",
        'Em inglês você "ask" uma pergunta.',
    ),
    (
        re.compile(r"\bcan to\b", re.I),
        "can",
        "modal-verbs",
        'Depois de "can" o verbo vem sem "to".',
    ),
]

_DEMO_REPLIES = [
    "That sounds great! Can you tell me a little more about that?",
    "Oh, really? Why do you say that?",
    "Interesting! And what about you, what do you usually do?",
    "I see. How do you feel about it?",
    "Nice! What would you like to do next?",
]


class DemoChatModel:
    """Rule-based stand-in for an LLM. Deterministic, instant, offline."""

    def __init__(self, delay_s: float = 0.02) -> None:
        self._delay_s = delay_s
        self._turn = 0

    @property
    def model_name(self) -> str:
        return "demo (rule-based, no LLM)"

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        reply = _DEMO_REPLIES[self._turn % len(_DEMO_REPLIES)]
        self._turn += 1
        for word in re.findall(r"\S+\s*", reply):
            await asyncio.sleep(self._delay_s)
            yield word

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        title = (json_schema or {}).get("title")
        if title == "CorrectorOutput":
            return json.dumps(_demo_correction(messages[-1].content))
        if title == "SummaryOutput":
            return json.dumps(
                {
                    "overview": "Modo demo: este resumo é fixo. Conecte um modelo local "
                    "para receber um feedback real sobre a conversa.",
                    "strengths": ["Você completou a conversa."],
                    "focus_areas": [],
                }
            )
        return "OK"

    async def health(self) -> ModelHealth:
        return ModelHealth(reachable=True, model_available=True, detail="demo mode")


def _demo_correction(user_content: str) -> dict[str, Any]:
    match = re.search(r"<<<(.*)>>>", user_content, re.S)
    text = match.group(1) if match else user_content
    corrected = text
    issues = []
    for pattern, replacement, category, explanation in _RULES:
        found = pattern.search(corrected)
        if not found:
            continue
        fixed = pattern.sub(replacement, found.group(0), count=1)
        if pattern.pattern.startswith("^"):
            fixed = fixed[0].upper() + fixed[1:]
        issues.append(
            {
                "category": category,
                "original": found.group(0),
                "corrected": fixed,
                "explanation": explanation,
            }
        )
        corrected = corrected[: found.start()] + fixed + corrected[found.end() :]
    return {
        "is_correct": not issues,
        "corrected_text": corrected,
        "issues": issues,
        "tip": None,
    }
