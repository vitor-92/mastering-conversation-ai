"""Voice use cases: transcribe the learner, voice the tutor.

The speech language always comes from the content's language pair, so a new
pair needs no code change, only a model that speaks it.
"""

from __future__ import annotations

from dataclasses import dataclass

from conversa.ports import (
    InvalidAudioError,
    SpeechError,
    SpeechToText,
    TextToSpeech,
    Transcript,
    VoiceInfo,
)

MAX_AUDIO_BYTES = 10 * 1024 * 1024
MAX_TEXT_CHARS = 1000


@dataclass(frozen=True, slots=True)
class SpeechCapabilities:
    language: str
    stt_model: str | None
    tts_model: str | None
    voices: list[VoiceInfo]
    default_voice: str | None
    detail: str


class SpeechService:
    def __init__(
        self,
        stt: SpeechToText | None,
        tts: TextToSpeech | None,
        *,
        language: str,
        default_voice: str,
    ) -> None:
        self._stt = stt
        self._tts = tts
        self._language = language
        self._default_voice = default_voice

    async def capabilities(self) -> SpeechCapabilities:
        voices: list[VoiceInfo] = []
        detail = "ok"
        if self._tts is not None:
            try:
                voices = await self._tts.voices(self._language)
            except SpeechError as exc:
                detail = str(exc)
        default = self._pick_voice(voices, self._default_voice)
        return SpeechCapabilities(
            language=self._language,
            stt_model=self._stt.model_name if self._stt else None,
            tts_model=self._tts.model_name if self._tts and voices else None,
            voices=voices,
            default_voice=default,
            detail=detail if (self._stt or self._tts) else "speech is disabled",
        )

    async def transcribe(self, audio: bytes) -> Transcript:
        if self._stt is None:
            raise SpeechError("Speech recognition is disabled (CONVERSA_SPEECH_ENABLED=false).")
        if not audio:
            raise InvalidAudioError("The recording is empty.")
        if len(audio) > MAX_AUDIO_BYTES:
            raise InvalidAudioError("The recording is too large.")
        transcript = await self._stt.transcribe(audio, language=self._language)
        if not transcript.text:
            raise InvalidAudioError("No speech was detected in the recording.")
        return transcript

    async def synthesize(self, text: str, *, voice: str | None, speed: float) -> bytes:
        if self._tts is None:
            raise SpeechError("Speech synthesis is disabled (CONVERSA_SPEECH_ENABLED=false).")
        text = text.strip()
        if not text:
            raise InvalidAudioError("Nothing to say.")
        if len(text) > MAX_TEXT_CHARS:
            raise InvalidAudioError(f"Text is limited to {MAX_TEXT_CHARS} characters.")
        voices = await self._tts.voices(self._language)
        chosen = self._pick_voice(voices, voice or self._default_voice)
        if chosen is None:
            raise SpeechError(f"No voice speaks {self._language!r}.")
        return await self._tts.synthesize(text, voice=chosen, speed=speed)

    @staticmethod
    def _pick_voice(voices: list[VoiceInfo], wanted: str) -> str | None:
        """The wanted voice if it speaks the pair's language, else the first one that does."""
        if any(v.id == wanted for v in voices):
            return wanted
        return voices[0].id if voices else None
