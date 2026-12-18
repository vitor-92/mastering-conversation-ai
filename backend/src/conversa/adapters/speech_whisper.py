"""Speech-to-text with faster-whisper (CTranslate2), running in-process.

Models are downloaded from the Hugging Face hub on first use into
``models_dir/whisper``. ``small.en`` on CPU (int8) transcribes a 5 s
utterance in about 2 s on a laptop; ``base.en`` in under 1 s but makes more
mistakes on accented speech, which a language tutor must not invent.
"""

from __future__ import annotations

import asyncio
import threading
from pathlib import Path
from typing import TYPE_CHECKING

from conversa.adapters.audio import WHISPER_RATE, decode_to_mono
from conversa.ports import InvalidAudioError, SpeechError, Transcript

if TYPE_CHECKING:
    from faster_whisper import WhisperModel

MIN_SECONDS = 0.3


class WhisperSpeechToText:
    def __init__(
        self,
        model: str = "small.en",
        *,
        models_dir: Path,
        device: str = "cpu",
        compute_type: str = "int8",
        beam_size: int = 1,
        max_seconds: float = 60.0,
    ) -> None:
        self._name = model
        self._root = models_dir / "whisper"
        self._device = device
        self._compute_type = compute_type
        self._beam_size = beam_size
        self._max_seconds = max_seconds
        self._model: WhisperModel | None = None
        self._load_lock = asyncio.Lock()
        self._run_lock = threading.Lock()  # one transcription at a time: CPU-bound

    @property
    def model_name(self) -> str:
        return f"faster-whisper:{self._name}"

    async def warm_up(self) -> None:
        await self._get()

    async def transcribe(self, audio: bytes, *, language: str) -> Transcript:
        model = await self._get()
        return await asyncio.to_thread(self._transcribe, model, audio, language)

    def _transcribe(self, model: WhisperModel, audio: bytes, language: str) -> Transcript:
        samples = decode_to_mono(audio, WHISPER_RATE)
        duration = len(samples) / WHISPER_RATE
        if duration < MIN_SECONDS:
            raise InvalidAudioError("The recording is too short.")
        if duration > self._max_seconds:
            raise InvalidAudioError(f"Recordings are limited to {self._max_seconds:.0f} seconds.")
        lang = language.split("-")[0].lower()
        if self._name.endswith(".en") and lang != "en":
            raise SpeechError(
                f"{self._name} only understands English; set CONVERSA_STT_MODEL to a "
                "multilingual model such as 'small'."
            )
        with self._run_lock:
            segments, _ = model.transcribe(
                samples,
                language=lang,
                beam_size=self._beam_size,
                vad_filter=True,  # drop leading/trailing silence and mic noise
                condition_on_previous_text=False,
            )
            text = " ".join(s.text.strip() for s in segments).strip()
        return Transcript(text=text, duration_s=round(duration, 2))

    async def _get(self) -> WhisperModel:
        async with self._load_lock:
            if self._model is None:
                self._model = await asyncio.to_thread(self._load)
            return self._model

    def _load(self) -> WhisperModel:
        from faster_whisper import WhisperModel  # heavy import, kept off the startup path

        try:
            return WhisperModel(
                self._name,
                device=self._device,
                compute_type=self._compute_type,
                download_root=str(self._root),
            )
        except Exception as exc:
            raise SpeechError(f"Could not load Whisper model {self._name!r}: {exc}") from exc
