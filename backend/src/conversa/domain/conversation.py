"""Conversation sessions, messages and the feedback produced for them."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from conversa.domain.content import CEFRLevel


class _Model(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


class Role(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class Message(_Model):
    id: str
    session_id: str
    role: Role
    content: str
    created_at: datetime


class Issue(_Model):
    """One mistake inside a learner message."""

    category: str
    original: str = Field(description="The exact wrong fragment the learner wrote.")
    corrected: str = Field(description="The fixed fragment.")
    explanation: str = Field(description="Short explanation in the learner's native language.")


class Correction(_Model):
    """Feedback on a single learner message, produced by the corrector agent."""

    message_id: str
    is_correct: bool
    corrected_text: str
    issues: list[Issue] = Field(default_factory=list)
    tip: str | None = None


class SessionSummary(_Model):
    """End-of-session feedback, produced by the summarizer agent."""

    overview: str
    strengths: list[str] = Field(default_factory=list)
    focus_areas: list[str] = Field(default_factory=list)
    recommended_lessons: list[str] = Field(default_factory=list)


class Session(_Model):
    id: str
    scenario_id: str
    level: CEFRLevel
    created_at: datetime
    ended_at: datetime | None = None
    summary: SessionSummary | None = None

    @property
    def is_active(self) -> bool:
        return self.ended_at is None
