"""End-to-end through HTTP: real FastAPI app, real SQLite, real content,
scripted model. Exercises the full learner loop:
start session -> turn (SSE) -> correction -> review card -> grade -> progress -> end.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from conversa.adapters.llm_fake import ScriptedChatModel
from conversa.adapters.speech_fake import ScriptedSpeechToText, SilentTextToSpeech
from conversa.api.container import build_container
from conversa.config import Settings
from conversa.main import create_app

CORRECTION = json.dumps(
    {
        "is_correct": False,
        "corrected_text": "I am 30 years old and I want a latte.",
        "issues": [
            {
                "category": "be-vs-have",
                "original": "I have 30 years",
                "corrected": "I am 30 years old",
                "explanation": "Idade usa to be.",
            }
        ],
        "tip": "Pense em 'estar com 30 anos'.",
    }
)
SUMMARY = json.dumps(
    {"overview": "Boa conversa.", "strengths": ["Pedido claro"], "focus_areas": ["Idade com to be"]}
)


@pytest.fixture
def model() -> ScriptedChatModel:
    return ScriptedChatModel()


@pytest.fixture
def stt() -> ScriptedSpeechToText:
    return ScriptedSpeechToText()


@pytest.fixture
def tts() -> SilentTextToSpeech:
    return SilentTextToSpeech()


@pytest.fixture
def client(
    tmp_path: Path, model: ScriptedChatModel, stt: ScriptedSpeechToText, tts: SilentTextToSpeech
) -> Iterator[TestClient]:
    settings = Settings(database_path=tmp_path / "api.db", frontend_dist=tmp_path / "none")
    app = create_app(settings, build_container(settings, chat_model=model, stt=stt, tts=tts))
    with TestClient(app) as c:
        yield c


def sse_events(body: str) -> list[dict[str, Any]]:
    return [json.loads(line[5:]) for line in body.splitlines() if line.startswith("data:")]


def start(client: TestClient, scenario: str = "coffee-shop") -> dict[str, Any]:
    r = client.post("/api/sessions", json={"scenario_id": scenario})
    assert r.status_code == 201, r.text
    data: dict[str, Any] = r.json()
    return data


def test_health_reports_model(client: TestClient) -> None:
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["llm"]["model"] == "scripted"


def test_content_endpoints(client: TestClient) -> None:
    scenarios = client.get("/api/scenarios").json()
    assert any(s["id"] == "coffee-shop" for s in scenarios)
    lessons = client.get("/api/lessons").json()
    assert "body" not in lessons[0]
    lesson = client.get(f"/api/lessons/{lessons[0]['id']}").json()
    assert lesson["body"]
    assert client.get("/api/lessons/does-not-exist").status_code == 404


def test_full_learning_loop(client: TestClient, model: ScriptedChatModel) -> None:
    detail = start(client)
    session_id = detail["session"]["id"]
    assert detail["messages"][0]["role"] == "assistant"

    model.replies += ["Sure! What size would you like?", CORRECTION]
    r = client.post(
        f"/api/sessions/{session_id}/messages",
        json={"content": "Hi, I have 30 years and I want a latte."},
    )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    events = sse_events(r.text)
    types = [e["type"] for e in events]

    assert types[0] == "user_message"
    assert types[-1] == "done"
    assert types.index("assistant_message") < types.index("correction")
    tokens = "".join(e["text"] for e in events if e["type"] == "token")
    assert tokens == "Sure! What size would you like?"
    correction = next(e for e in events if e["type"] == "correction")
    assert correction["card_created"] is True
    assert correction["correction"]["issues"][0]["category"] == "be-vs-have"
    assert "tutor_first_token" in events[-1]["timings_ms"]

    # The session view now holds 3 messages and the correction.
    view = client.get(f"/api/sessions/{session_id}").json()
    assert [m["role"] for m in view["messages"]] == ["assistant", "user", "assistant"]
    assert len(view["corrections"]) == 1

    # The mistake became a review card, due now.
    due = client.get("/api/reviews/due").json()
    assert len(due) == 1
    assert due[0]["answer"] == "I am 30 years old and I want a latte."
    graded = client.post(f"/api/reviews/{due[0]['id']}/grade", json={"grade": "good"}).json()
    assert graded["interval_days"] == 1
    assert client.get("/api/reviews/due").json() == []

    progress = client.get("/api/progress").json()
    assert progress["sessions"] == 1
    assert progress["messages_sent"] == 1
    assert (progress["messages_analysed"], progress["messages_correct"]) == (1, 0)
    assert progress["errors_by_category"][0] == {
        "category": "be-vs-have",
        "name": "To be x to have",
        "count": 1,
        "lesson_id": "verb-to-be",
    }

    model.replies.append(SUMMARY)
    summary = client.post(f"/api/sessions/{session_id}/end").json()
    assert summary["recommended_lessons"] == ["verb-to-be"]

    # Ended sessions reject new turns.
    r = client.post(f"/api/sessions/{session_id}/messages", json={"content": "hello again"})
    assert r.status_code == 409


def test_model_offline_degrades_gracefully(client: TestClient, model: ScriptedChatModel) -> None:
    session_id = start(client)["session"]["id"]
    model.fail_with = "cannot connect to the model server. Is it running?"
    r = client.post(
        f"/api/sessions/{session_id}/messages", json={"content": "Can I get a coffee please?"}
    )
    events = sse_events(r.text)
    errors = [e for e in events if e["type"] == "error"]
    assert {e["stage"] for e in errors} == {"tutor", "corrector"}
    assert events[0]["type"] == "user_message"  # the learner's message is never lost
    assert events[-1]["type"] == "done"


def test_unknown_session_is_404_before_streaming(client: TestClient) -> None:
    r = client.post("/api/sessions/nope/messages", json={"content": "hi"})
    assert r.status_code == 404


def test_request_validation(client: TestClient) -> None:
    session_id = start(client)["session"]["id"]
    assert (
        client.post(f"/api/sessions/{session_id}/messages", json={"content": ""}).status_code == 422
    )
    assert client.post("/api/sessions", json={"scenario_id": "nope"}).status_code == 404


def test_speech_info_lists_voices_for_target_language(client: TestClient) -> None:
    info = client.get("/api/speech").json()
    assert info["language"] == "en"
    assert info["stt_model"] == "scripted-stt"
    assert [v["id"] for v in info["voices"]] == ["af_test", "bm_test"]
    assert info["default_voice"] == "af_test"  # configured af_heart is unknown here


def test_transcription_round_trip(client: TestClient, stt: ScriptedSpeechToText) -> None:
    stt._texts.append("I have 30 years.")
    r = client.post(
        "/api/speech/transcriptions", files={"audio": ("rec.webm", b"fake-audio", "audio/webm")}
    )
    assert r.status_code == 200, r.text
    assert r.json() == {"text": "I have 30 years.", "duration_s": 1.0}
    assert stt.received == [b"fake-audio"]


def test_silence_is_422(client: TestClient) -> None:
    r = client.post("/api/speech/transcriptions", files={"audio": ("rec.webm", b"x", "audio/webm")})
    assert r.status_code == 422
    assert "No speech" in r.json()["detail"]


def test_synthesis_returns_wav(client: TestClient, tts: SilentTextToSpeech) -> None:
    r = client.post("/api/speech/synthesis", json={"text": "Hello there!", "voice": "bm_test"})
    assert r.status_code == 200
    assert r.headers["content-type"] == "audio/wav"
    assert r.content[:4] == b"RIFF"
    assert tts.spoken == [("Hello there!", "bm_test", 1.0)]
    # an unknown voice falls back to the default instead of failing
    client.post("/api/speech/synthesis", json={"text": "Hi", "voice": "zz_nope"})
    assert tts.spoken[-1][1] == "af_test"
    assert client.post("/api/speech/synthesis", json={"text": "Hi", "speed": 3}).status_code == 422


def test_openapi_exposes_turn_event_union(client: TestClient) -> None:
    schemas = client.get("/openapi.json").json()["components"]["schemas"]
    assert "TurnEvent" in schemas
    assert {"TokenEvent", "CorrectionEvent", "DoneEvent"} <= schemas.keys()
