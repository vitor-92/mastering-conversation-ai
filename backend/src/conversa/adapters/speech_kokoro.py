"""Text-to-speech with Kokoro-82M (Apache-2.0) through ONNX Runtime, in-process.

Kokoro is a small neural TTS model with natural prosody; the int8 build is
~90 MB and synthesises about 3x faster than real time on a laptop CPU. The
model and voice pack are downloaded on first use into ``models_dir``.

Voice ids follow Kokoro's convention: the first letter is the language
(``a`` American English, ``b`` British English…), the second the gender.
"""

from __future__ import annotations

import asyncio
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import httpx

from conversa.adapters.audio import encode_wav
from conversa.ports import InvalidAudioError, SpeechError, VoiceInfo

if TYPE_CHECKING:
    from kokoro_onnx import Kokoro

RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
VOICES_FILE = "voices-v1.0.bin"

# Kokoro language prefix → (BCP 47 accent, espeak-ng language for phonemisation)
LANGUAGES: dict[str, tuple[str, str]] = {
    "a": ("en-US", "en-us"),
    "b": ("en-GB", "en-gb"),
    "e": ("es", "es"),
    "f": ("fr-FR", "fr-fr"),
    "h": ("hi", "hi"),
    "i": ("it", "it"),
    "j": ("ja", "ja"),
    "p": ("pt-BR", "pt-br"),
    "z": ("zh", "cmn"),
}


def voice_info(voice_id: str) -> VoiceInfo | None:
    """Describe a Kokoro voice id such as ``af_heart``; None if unknown."""
    if len(voice_id) < 4 or voice_id[2] != "_" or voice_id[0] not in LANGUAGES:
        return None
    gender: Literal["female", "male"] = "female" if voice_id[1] == "f" else "male"
    name = voice_id[3:].replace("_", " ").title()
    return VoiceInfo(id=voice_id, name=name, accent=LANGUAGES[voice_id[0]][0], gender=gender)


def speaks(voice: VoiceInfo, language: str) -> bool:
    """ "en" matches every English accent; "en-GB" only British voices."""
    want = language.lower()
    have = voice.accent.lower()
    return have == want if "-" in want else have.split("-")[0] == want


class KokoroTextToSpeech:
    def __init__(
        self,
        *,
        models_dir: Path,
        model_file: str = "kokoro-v1.0.int8.onnx",
        timeout_s: float = 600.0,
    ) -> None:
        self._dir = models_dir / "kokoro"
        self._model_file = model_file
        self._timeout_s = timeout_s
        self._kokoro: Kokoro | None = None
        self._load_lock = asyncio.Lock()
        self._run_lock = threading.Lock()

    @property
    def model_name(self) -> str:
        return f"kokoro:{self._model_file.removesuffix('.onnx')}"

    async def warm_up(self) -> None:
        await self._get()

    async def voices(self, language: str) -> list[VoiceInfo]:
        kokoro = await self._get()
        infos = [voice_info(v) for v in sorted(kokoro.get_voices())]
        return [v for v in infos if v is not None and speaks(v, language)]

    async def synthesize(self, text: str, *, voice: str, speed: float = 1.0) -> bytes:
        info = voice_info(voice)
        if info is None:
            raise InvalidAudioError(f"Unknown voice {voice!r}.")
        if not text.strip():
            raise InvalidAudioError("Nothing to say.")
        kokoro = await self._get()
        if voice not in kokoro.get_voices():
            raise InvalidAudioError(f"Unknown voice {voice!r}.")
        lang = LANGUAGES[voice[0]][1]

        def run() -> bytes:
            with self._run_lock:
                samples, rate = kokoro.create(text, voice=voice, speed=speed, lang=lang)
            return encode_wav(samples, rate)

        try:
            return await asyncio.to_thread(run)
        except Exception as exc:
            raise SpeechError(f"Speech synthesis failed: {exc}") from exc

    async def _get(self) -> Kokoro:
        async with self._load_lock:
            if self._kokoro is None:
                await self._download(self._model_file)
                await self._download(VOICES_FILE)
                self._kokoro = await asyncio.to_thread(self._load)
            return self._kokoro

    def _load(self) -> Kokoro:
        from kokoro_onnx import Kokoro  # heavy import, kept off the startup path

        try:
            return Kokoro(str(self._dir / self._model_file), str(self._dir / VOICES_FILE))
        except Exception as exc:
            raise SpeechError(f"Could not load Kokoro: {exc}") from exc

    async def _download(self, name: str) -> None:
        dest = self._dir / name
        if dest.exists():
            return
        self._dir.mkdir(parents=True, exist_ok=True)
        partial = dest.with_suffix(dest.suffix + ".part")
        try:
            async with (
                httpx.AsyncClient(follow_redirects=True, timeout=self._timeout_s) as client,
                client.stream("GET", RELEASE + name) as response,
            ):
                response.raise_for_status()
                with partial.open("wb") as out:
                    async for chunk in response.aiter_bytes(1 << 20):
                        out.write(chunk)
            partial.replace(dest)
        except httpx.HTTPError as exc:
            partial.unlink(missing_ok=True)
            raise SpeechError(f"Could not download {name} from {RELEASE}: {exc}") from exc
