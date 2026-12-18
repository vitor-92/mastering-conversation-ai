"""Ports: the interfaces the core needs from the outside world.

Agents and use cases depend only on these protocols. Concrete implementations
live in ``conversa.adapters`` and are wired together in ``conversa.main``.
This is what lets the same tutor run on Ollama, LM Studio, llama.cpp or a
deterministic fake in tests, without touching agent code.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol

from conversa.domain.content import ErrorTaxonomy, LanguagePair, Lesson, LessonMeta, Scenario
from conversa.domain.conversation import Correction, Message, Session
from conversa.domain.srs import ReviewCard

# --- LLM ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True, slots=True)
class ModelHealth:
    reachable: bool
    model_available: bool
    detail: str


class LLMError(RuntimeError):
    """The model backend failed (unreachable, timeout, bad response)."""


class ChatModel(Protocol):
    """Minimal chat-completion interface every model backend must provide."""

    @property
    def model_name(self) -> str: ...

    def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.7,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        """Yield the reply as text chunks, as they are generated."""
        ...

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        """Return the full reply. With ``json_schema``, the backend should
        constrain decoding to that schema when it supports it."""
        ...

    async def health(self) -> ModelHealth: ...


# --- Speech -------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Transcript:
    text: str
    duration_s: float


@dataclass(frozen=True, slots=True)
class VoiceInfo:
    id: str
    name: str
    accent: str  # BCP 47 tag, e.g. "en-US"
    gender: Literal["female", "male"]


class SpeechError(RuntimeError):
    """The speech backend is disabled or failed (model download, load, inference)."""


class InvalidAudioError(SpeechError):
    """The request was unusable: undecodable, silent, too short or too long."""


class SpeechToText(Protocol):
    @property
    def model_name(self) -> str: ...

    async def transcribe(self, audio: bytes, *, language: str) -> Transcript:
        """Transcribe an encoded audio clip (webm/opus, ogg, mp4, wav…)."""
        ...

    async def warm_up(self) -> None:
        """Download and load the model ahead of the first request."""
        ...


class TextToSpeech(Protocol):
    @property
    def model_name(self) -> str: ...

    async def voices(self, language: str) -> list[VoiceInfo]:
        """Voices that speak ``language`` (a code such as "en" or "en-US")."""
        ...

    async def synthesize(self, text: str, *, voice: str, speed: float = 1.0) -> bytes:
        """Return speech as a WAV file."""
        ...

    async def warm_up(self) -> None: ...


# --- Content ------------------------------------------------------------------


class ContentNotFoundError(LookupError):
    pass


class ContentStore(Protocol):
    @property
    def pair(self) -> LanguagePair: ...

    @property
    def taxonomy(self) -> ErrorTaxonomy: ...

    def scenarios(self) -> list[Scenario]: ...

    def scenario(self, scenario_id: str) -> Scenario: ...

    def lessons(self) -> list[LessonMeta]: ...

    def lesson(self, lesson_id: str) -> Lesson: ...


# --- Persistence --------------------------------------------------------------


class NotFoundError(LookupError):
    pass


@dataclass(frozen=True, slots=True)
class CategoryCount:
    category: str
    count: int


class Repository(Protocol):
    def add_session(self, session: Session) -> None: ...

    def get_session(self, session_id: str) -> Session: ...

    def list_sessions(self, limit: int = 20) -> list[Session]: ...

    def count_sessions(self) -> int: ...

    def update_session(self, session: Session) -> None: ...

    def add_message(self, message: Message) -> None: ...

    def list_messages(self, session_id: str) -> list[Message]: ...

    def save_correction(self, correction: Correction) -> None: ...

    def list_corrections(self, session_id: str) -> list[Correction]: ...

    def add_card(self, card: ReviewCard) -> None: ...

    def get_card(self, card_id: str) -> ReviewCard: ...

    def update_card(self, card: ReviewCard) -> None: ...

    def due_cards(self, now: datetime, limit: int = 20) -> list[ReviewCard]: ...

    def count_due_cards(self, now: datetime) -> int: ...

    def count_cards(self) -> int: ...

    def count_user_messages(self) -> int: ...

    def count_corrections(self) -> tuple[int, int]:
        """(messages analysed, of which judged correct)."""
        ...

    def error_counts(self) -> list[CategoryCount]: ...


__all__ = [
    "CategoryCount",
    "ChatMessage",
    "ChatModel",
    "ContentNotFoundError",
    "ContentStore",
    "InvalidAudioError",
    "LLMError",
    "ModelHealth",
    "NotFoundError",
    "Repository",
    "SpeechError",
    "SpeechToText",
    "TextToSpeech",
    "Transcript",
    "VoiceInfo",
]
