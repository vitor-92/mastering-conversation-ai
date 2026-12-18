"""Conversation use cases: start a session, take a turn, end a session.

A learner turn is an *event stream* rather than a request/response, because
three things finish at different times on a local GPU:

    user_message -> token* -> assistant_message -> correction -> done

The tutor reply streams first so the learner can read it while the corrector
runs. Calls are sequential, not concurrent: on a 4-8 GB GPU the backend
serves one request at a time anyway, and the tutor must win the race.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

from conversa.agents import CorrectorAgent, SummarizerAgent, TutorAgent
from conversa.domain.content import CEFRLevel
from conversa.domain.conversation import Correction, Message, Role, Session, SessionSummary
from conversa.domain.srs import ReviewCard
from conversa.ports import ContentStore, LLMError, Repository

log = logging.getLogger(__name__)

Clock = Callable[[], datetime]


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return uuid.uuid4().hex


class SessionClosedError(RuntimeError):
    pass


# --- events -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class UserMessageSaved:
    message: Message
    type: Literal["user_message"] = "user_message"


@dataclass(frozen=True, slots=True)
class TutorToken:
    text: str
    type: Literal["token"] = "token"


@dataclass(frozen=True, slots=True)
class TutorMessageSaved:
    message: Message
    type: Literal["assistant_message"] = "assistant_message"


@dataclass(frozen=True, slots=True)
class CorrectionReady:
    correction: Correction
    card_created: bool
    type: Literal["correction"] = "correction"


@dataclass(frozen=True, slots=True)
class TurnFailed:
    stage: Literal["tutor", "corrector"]
    detail: str
    type: Literal["error"] = "error"


@dataclass(frozen=True, slots=True)
class TurnCompleted:
    timings_ms: dict[str, int] = field(default_factory=dict)
    type: Literal["done"] = "done"


TurnEvent = (
    UserMessageSaved | TutorToken | TutorMessageSaved | CorrectionReady | TurnFailed | TurnCompleted
)


@dataclass(frozen=True, slots=True)
class SessionView:
    session: Session
    messages: list[Message]
    corrections: list[Correction]


# --- service ----------------------------------------------------------------------


class ConversationService:
    def __init__(
        self,
        repo: Repository,
        content: ContentStore,
        tutor: TutorAgent,
        corrector: CorrectorAgent,
        summarizer: SummarizerAgent,
        clock: Clock = utcnow,
    ) -> None:
        self._repo = repo
        self._content = content
        self._tutor = tutor
        self._corrector = corrector
        self._summarizer = summarizer
        self._clock = clock

    def start(self, scenario_id: str, level: CEFRLevel | None = None) -> SessionView:
        scenario = self._content.scenario(scenario_id)
        now = self._clock()
        session = Session(
            id=new_id(), scenario_id=scenario.id, level=level or scenario.level, created_at=now
        )
        self._repo.add_session(session)
        opening = Message(
            id=new_id(),
            session_id=session.id,
            role=Role.ASSISTANT,
            content=scenario.opening_line,
            created_at=now,
        )
        self._repo.add_message(opening)
        return SessionView(session=session, messages=[opening], corrections=[])

    def get(self, session_id: str) -> SessionView:
        return SessionView(
            session=self._repo.get_session(session_id),
            messages=self._repo.list_messages(session_id),
            corrections=self._repo.list_corrections(session_id),
        )

    def list(self, limit: int = 20) -> list[Session]:
        return self._repo.list_sessions(limit)

    async def take_turn(self, session_id: str, text: str) -> AsyncIterator[TurnEvent]:
        session = self._repo.get_session(session_id)
        if not session.is_active:
            raise SessionClosedError("this session has already ended")
        scenario = self._content.scenario(session.scenario_id)

        history = self._repo.list_messages(session_id)
        context = next((m.content for m in reversed(history) if m.role is Role.ASSISTANT), None)

        user_msg = Message(
            id=new_id(),
            session_id=session_id,
            role=Role.USER,
            content=text.strip(),
            created_at=self._clock(),
        )
        self._repo.add_message(user_msg)
        yield UserMessageSaved(user_msg)

        timings: dict[str, int] = {}

        # 1) Tutor reply, streamed.
        started = time.perf_counter()
        parts: list[str] = []
        try:
            async for chunk in self._tutor.reply(scenario, session.level, [*history, user_msg]):
                if not parts:
                    timings["tutor_first_token"] = _ms_since(started)
                parts.append(chunk)
                yield TutorToken(chunk)
        except LLMError as exc:
            log.warning("tutor failed: %s", exc)
            yield TurnFailed(stage="tutor", detail=str(exc))
        timings["tutor_total"] = _ms_since(started)

        reply = "".join(parts).strip()
        if reply:
            tutor_msg = Message(
                id=new_id(),
                session_id=session_id,
                role=Role.ASSISTANT,
                content=reply,
                created_at=self._clock(),
            )
            self._repo.add_message(tutor_msg)
            yield TutorMessageSaved(tutor_msg)

        # 2) Feedback on what the learner wrote.
        started = time.perf_counter()
        try:
            result = await self._corrector.correct(
                user_msg.id, user_msg.content, session.level, context
            )
        except LLMError as exc:
            log.warning("corrector failed: %s", exc)
            yield TurnFailed(stage="corrector", detail=str(exc))
        else:
            self._repo.save_correction(result.correction)
            card_created = self._maybe_create_card(result.correction, user_msg)
            if not result.skipped:
                timings["corrector"] = _ms_since(started)
            yield CorrectionReady(result.correction, card_created)

        yield TurnCompleted(timings_ms=timings)

    async def end(self, session_id: str) -> SessionSummary:
        session = self._repo.get_session(session_id)
        if session.summary is not None:
            return session.summary
        scenario = self._content.scenario(session.scenario_id)
        messages = self._repo.list_messages(session_id)
        corrections = self._repo.list_corrections(session_id)

        if not any(m.role is Role.USER for m in messages):
            summary = SessionSummary(overview="Você encerrou a sessão antes de responder.")
        else:
            summary = await self._summarizer.summarize(
                scenario, session.level, messages, corrections
            )
        self._repo.update_session(
            session.model_copy(update={"ended_at": self._clock(), "summary": summary})
        )
        return summary

    def _maybe_create_card(self, correction: Correction, message: Message) -> bool:
        if correction.is_correct:
            return False
        now = self._clock()
        self._repo.add_card(
            ReviewCard(
                id=new_id(),
                message_id=message.id,
                prompt=message.content,
                answer=correction.corrected_text,
                explanation=" ".join(i.explanation for i in correction.issues),
                categories=sorted({i.category for i in correction.issues}),
                due_at=now,
                created_at=now,
            )
        )
        return True


def _ms_since(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)
