from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request, UploadFile, status
from fastapi.responses import Response, StreamingResponse

from conversa import __version__
from conversa.api.container import Container
from conversa.api.schemas import (
    GradeRequest,
    HealthResponse,
    LLMStatus,
    ProgressResponse,
    SendMessageRequest,
    SessionDetail,
    SessionListItem,
    SpeechInfo,
    StartSessionRequest,
    SynthesisRequest,
    TranscriptOut,
    encode_sse,
    to_event_out,
)
from conversa.application.conversation import SessionView
from conversa.application.speech import MAX_AUDIO_BYTES
from conversa.domain.content import ErrorCategory, Lesson, LessonMeta, Scenario
from conversa.domain.conversation import SessionSummary
from conversa.domain.srs import ReviewCard


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container


Deps = Annotated[Container, Depends(get_container)]

router = APIRouter(prefix="/api")


@router.get("/health", tags=["system"])
async def health(c: Deps) -> HealthResponse:
    h = await c.chat_model.health()
    return HealthResponse(
        status="ok" if h.reachable and h.model_available else "degraded",
        version=__version__,
        llm=LLMStatus(
            provider=c.settings.llm_provider.value,
            model=c.chat_model.model_name,
            corrector_model=c.corrector.model_name,
            reachable=h.reachable,
            model_available=h.model_available,
            detail=h.detail,
        ),
    )


# --- content ------------------------------------------------------------------------


@router.get("/scenarios", tags=["content"])
def list_scenarios(c: Deps) -> list[Scenario]:
    return c.content.scenarios()


@router.get("/scenarios/{scenario_id}", tags=["content"])
def get_scenario(scenario_id: str, c: Deps) -> Scenario:
    return c.content.scenario(scenario_id)


@router.get("/lessons", tags=["content"])
def list_lessons(c: Deps) -> list[LessonMeta]:
    return c.content.lessons()


@router.get("/lessons/{lesson_id}", tags=["content"])
def get_lesson(lesson_id: str, c: Deps) -> Lesson:
    return c.content.lesson(lesson_id)


@router.get("/error-categories", tags=["content"])
def list_error_categories(c: Deps) -> list[ErrorCategory]:
    return c.content.taxonomy.categories


# --- conversation -------------------------------------------------------------------


@router.get("/sessions", tags=["conversation"])
def list_sessions(c: Deps) -> list[SessionListItem]:
    titles = {s.id: s.title for s in c.content.scenarios()}
    return [
        SessionListItem(session=s, scenario_title=titles.get(s.scenario_id, s.scenario_id))
        for s in c.conversations.list()
    ]


@router.post("/sessions", status_code=status.HTTP_201_CREATED, tags=["conversation"])
def start_session(body: StartSessionRequest, c: Deps) -> SessionDetail:
    return _detail(c, c.conversations.start(body.scenario_id, body.level))


@router.get("/sessions/{session_id}", tags=["conversation"])
def get_session(session_id: str, c: Deps) -> SessionDetail:
    return _detail(c, c.conversations.get(session_id))


@router.post(
    "/sessions/{session_id}/messages",
    tags=["conversation"],
    response_class=StreamingResponse,
    responses={
        200: {
            "description": "Server-sent events. Each `data:` line is a JSON `TurnEvent`.",
            "content": {
                "text/event-stream": {"schema": {"$ref": "#/components/schemas/TurnEvent"}}
            },
        }
    },
)
async def send_message(session_id: str, body: SendMessageRequest, c: Deps) -> StreamingResponse:
    events = c.conversations.take_turn(session_id, body.content)
    # Pull the first event before streaming starts: "session not found" or
    # "session closed" must become a real 404/409, not an error mid-stream.
    first = await anext(events)

    async def stream() -> AsyncIterator[str]:
        yield encode_sse(to_event_out(first))
        async for event in events:
            yield encode_sse(to_event_out(event))

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/sessions/{session_id}/end", tags=["conversation"])
async def end_session(session_id: str, c: Deps) -> SessionSummary:
    return await c.conversations.end(session_id)


# --- learning -----------------------------------------------------------------------


@router.get("/reviews/due", tags=["learning"])
def due_reviews(c: Deps) -> list[ReviewCard]:
    return c.reviews.due()


@router.post("/reviews/{card_id}/grade", tags=["learning"])
def grade_review(card_id: str, body: GradeRequest, c: Deps) -> ReviewCard:
    return c.reviews.grade(card_id, body.grade)


@router.get("/progress", tags=["learning"])
def progress(c: Deps) -> ProgressResponse:
    return ProgressResponse.from_domain(c.progress.overview())


# --- speech --------------------------------------------------------------------------


@router.get("/speech", tags=["speech"])
async def speech_info(c: Deps) -> SpeechInfo:
    """What the voice features can do here: models and the voices for the target language."""
    return SpeechInfo.from_domain(await c.speech.capabilities())


@router.post("/speech/transcriptions", tags=["speech"])
async def transcribe(audio: UploadFile, c: Deps) -> TranscriptOut:
    """Transcribe one learner utterance (any browser recording format)."""
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    t = await c.speech.transcribe(data)
    return TranscriptOut(text=t.text, duration_s=t.duration_s)


@router.post(
    "/speech/synthesis",
    tags=["speech"],
    response_class=Response,
    responses={
        200: {
            "description": "WAV audio (16-bit PCM, mono).",
            "content": {"audio/wav": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def synthesize(body: SynthesisRequest, c: Deps) -> Response:
    wav = await c.speech.synthesize(body.text, voice=body.voice, speed=body.speed)
    return Response(content=wav, media_type="audio/wav", headers={"Cache-Control": "no-store"})


def _detail(c: Container, view: SessionView) -> SessionDetail:
    return SessionDetail(
        session=view.session,
        scenario=c.content.scenario(view.session.scenario_id),
        messages=view.messages,
        corrections=view.corrections,
    )
