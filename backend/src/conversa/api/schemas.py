"""Request/response models. Domain models are reused where they already are
the right public shape; these add only what the HTTP contract needs."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, TypeAdapter

from conversa.application.conversation import (
    CorrectionReady,
    TurnCompleted,
    TurnEvent,
    TurnFailed,
    TutorMessageSaved,
    TutorToken,
    UserMessageSaved,
)
from conversa.application.learning import Progress
from conversa.application.speech import SpeechCapabilities
from conversa.domain.content import CEFRLevel, Scenario
from conversa.domain.conversation import Correction, Message, Session
from conversa.domain.srs import Grade

# --- requests -------------------------------------------------------------------


class StartSessionRequest(BaseModel):
    scenario_id: str
    level: CEFRLevel | None = Field(
        default=None, description="Override the scenario's default level."
    )


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=1000)


class GradeRequest(BaseModel):
    grade: Grade


class SynthesisRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    voice: str | None = Field(default=None, description="Voice id; defaults to the server's.")
    speed: float = Field(default=1.0, ge=0.5, le=1.5)


# --- responses ------------------------------------------------------------------


class LLMStatus(BaseModel):
    provider: str
    model: str
    corrector_model: str
    reachable: bool
    model_available: bool
    detail: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    llm: LLMStatus


class Voice(BaseModel):
    id: str
    name: str
    accent: str
    gender: Literal["female", "male"]


class SpeechInfo(BaseModel):
    language: str
    stt_model: str | None = Field(description="Speech-to-text model; null when disabled.")
    tts_model: str | None = Field(description="Text-to-speech model; null when unavailable.")
    voices: list[Voice]
    default_voice: str | None
    detail: str

    @classmethod
    def from_domain(cls, c: SpeechCapabilities) -> SpeechInfo:
        return cls(
            language=c.language,
            stt_model=c.stt_model,
            tts_model=c.tts_model,
            voices=[
                Voice(id=v.id, name=v.name, accent=v.accent, gender=v.gender) for v in c.voices
            ],
            default_voice=c.default_voice,
            detail=c.detail,
        )


class TranscriptOut(BaseModel):
    text: str
    duration_s: float


class SessionDetail(BaseModel):
    session: Session
    scenario: Scenario
    messages: list[Message]
    corrections: list[Correction]


class SessionListItem(BaseModel):
    session: Session
    scenario_title: str


class CategoryProgressOut(BaseModel):
    category: str
    name: str
    count: int
    lesson_id: str | None


class ProgressResponse(BaseModel):
    sessions: int
    messages_sent: int
    messages_analysed: int = Field(description="Learner messages that received a correction.")
    messages_correct: int = Field(description="Of those, how many were judged correct.")
    cards_total: int
    cards_due: int
    errors_by_category: list[CategoryProgressOut]

    @classmethod
    def from_domain(cls, p: Progress) -> ProgressResponse:
        return cls(
            sessions=p.sessions,
            messages_sent=p.messages_sent,
            messages_analysed=p.messages_analysed,
            messages_correct=p.messages_correct,
            cards_total=p.cards_total,
            cards_due=p.cards_due,
            errors_by_category=[
                CategoryProgressOut(
                    category=e.category, name=e.name, count=e.count, lesson_id=e.lesson_id
                )
                for e in p.errors_by_category
            ],
        )


# --- server-sent events for a conversation turn --------------------------------------


class UserMessageEvent(BaseModel):
    type: Literal["user_message"] = "user_message"
    message: Message


class TokenEvent(BaseModel):
    type: Literal["token"] = "token"
    text: str


class AssistantMessageEvent(BaseModel):
    type: Literal["assistant_message"] = "assistant_message"
    message: Message


class CorrectionEvent(BaseModel):
    type: Literal["correction"] = "correction"
    correction: Correction
    card_created: bool


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    stage: Literal["tutor", "corrector"]
    detail: str


class DoneEvent(BaseModel):
    type: Literal["done"] = "done"
    timings_ms: dict[str, int]


TurnEventOut = Annotated[
    UserMessageEvent
    | TokenEvent
    | AssistantMessageEvent
    | CorrectionEvent
    | ErrorEvent
    | DoneEvent,
    Field(discriminator="type"),
]
TURN_EVENT_ADAPTER: TypeAdapter[Any] = TypeAdapter(TurnEventOut)


def to_event_out(event: TurnEvent) -> BaseModel:
    match event:
        case UserMessageSaved(message=m):
            return UserMessageEvent(message=m)
        case TutorToken(text=t):
            return TokenEvent(text=t)
        case TutorMessageSaved(message=m):
            return AssistantMessageEvent(message=m)
        case CorrectionReady(correction=c, card_created=created):
            return CorrectionEvent(correction=c, card_created=created)
        case TurnFailed(stage=s, detail=d):
            return ErrorEvent(stage=s, detail=d)
        case TurnCompleted(timings_ms=t):
            return DoneEvent(timings_ms=t)
    raise TypeError(f"unknown event {event!r}")


def encode_sse(event: BaseModel) -> str:
    return f"data: {event.model_dump_json()}\n\n"
