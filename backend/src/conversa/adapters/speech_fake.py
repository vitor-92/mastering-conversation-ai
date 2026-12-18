"""Deterministic speech adapters for tests and environments without models."""

from __future__ import annotations

from typing import ClassVar

import numpy as np

from conversa.adapters.audio import encode_wav
from conversa.adapters.speech_kokoro import speaks
from conversa.ports import InvalidAudioError, Transcript, VoiceInfo


class ScriptedSpeechToText:
    """Returns the queued transcripts in order (the audio is ignored)."""

    def __init__(self, *texts: str) -> None:
        self._texts = list(texts)
        self.received: list[bytes] = []

    @property
    def model_name(self) -> str:
        return "scripted-stt"

    async def warm_up(self) -> None:
        return None

    async def transcribe(self, audio: bytes, *, language: str) -> Transcript:
        self.received.append(audio)
        text = self._texts.pop(0) if self._texts else ""
        return Transcript(text=text, duration_s=1.0)


class SilentTextToSpeech:
    """Returns a short silent WAV, so the HTTP contract is real but nothing is heard."""

    VOICES: ClassVar[tuple[VoiceInfo, ...]] = (
        VoiceInfo(id="af_test", name="Test", accent="en-US", gender="female"),
        VoiceInfo(id="bm_test", name="Test", accent="en-GB", gender="male"),
    )

    def __init__(self) -> None:
        self.spoken: list[tuple[str, str, float]] = []

    @property
    def model_name(self) -> str:
        return "silent-tts"

    async def warm_up(self) -> None:
        return None

    async def voices(self, language: str) -> list[VoiceInfo]:
        return [v for v in self.VOICES if speaks(v, language)]

    async def synthesize(self, text: str, *, voice: str, speed: float = 1.0) -> bytes:
        if voice not in {v.id for v in self.VOICES}:
            raise InvalidAudioError(f"Unknown voice {voice!r}.")
        self.spoken.append((text, voice, speed))
        return encode_wav(np.zeros(2400, dtype=np.float32), 24_000)
