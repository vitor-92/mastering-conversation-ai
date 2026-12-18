"""Speech adapters and use case, without downloading models."""

from __future__ import annotations

import os

import numpy as np
import pytest

from conversa.adapters.audio import decode_to_mono, encode_wav
from conversa.adapters.speech_fake import ScriptedSpeechToText, SilentTextToSpeech
from conversa.adapters.speech_kokoro import speaks, voice_info
from conversa.application.speech import SpeechService
from conversa.config import Settings
from conversa.ports import InvalidAudioError, SpeechError


def tone(seconds: float, rate: int) -> np.ndarray:
    t = np.arange(int(seconds * rate)) / rate
    return (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)


def test_wav_round_trip_resamples_to_16k_mono() -> None:
    wav = encode_wav(tone(1.0, 24_000), 24_000)
    assert wav[:4] == b"RIFF"
    samples = decode_to_mono(wav, 16_000)
    assert samples.dtype == np.float32
    assert abs(len(samples) - 16_000) < 200
    assert 0.2 < float(np.abs(samples).max()) < 0.35


def test_garbage_audio_is_invalid_not_a_server_error() -> None:
    with pytest.raises(InvalidAudioError):
        decode_to_mono(b"definitely not audio")


@pytest.mark.parametrize(
    ("voice_id", "accent", "gender", "name"),
    [
        ("af_heart", "en-US", "female", "Heart"),
        ("bm_george", "en-GB", "male", "George"),
        ("pf_dora", "pt-BR", "female", "Dora"),
    ],
)
def test_kokoro_voice_ids_are_described(voice_id: str, accent: str, gender: str, name: str) -> None:
    info = voice_info(voice_id)
    assert info is not None
    assert (info.accent, info.gender, info.name) == (accent, gender, name)


def test_unknown_voice_ids() -> None:
    assert voice_info("xx_nope") is None
    assert voice_info("af") is None


def test_language_matching() -> None:
    us, gb = voice_info("af_heart"), voice_info("bm_george")
    assert us is not None
    assert gb is not None
    assert speaks(us, "en")
    assert speaks(gb, "en")
    assert speaks(us, "en-US")
    assert not speaks(gb, "en-US")
    assert not speaks(us, "es")


async def test_service_rejects_empty_and_oversized_audio() -> None:
    service = SpeechService(
        ScriptedSpeechToText("hi"), None, language="en", default_voice="af_heart"
    )
    with pytest.raises(InvalidAudioError):
        await service.transcribe(b"")
    with pytest.raises(InvalidAudioError):
        await service.transcribe(b"x" * (10 * 1024 * 1024 + 1))
    assert (await service.transcribe(b"audio")).text == "hi"


async def test_service_without_engines_reports_disabled() -> None:
    service = SpeechService(None, None, language="en", default_voice="af_heart")
    caps = await service.capabilities()
    assert caps.stt_model is None
    assert caps.voices == []
    with pytest.raises(SpeechError):
        await service.transcribe(b"audio")
    with pytest.raises(SpeechError):
        await service.synthesize("hi", voice=None, speed=1.0)


async def test_service_only_offers_voices_of_the_target_language() -> None:
    service = SpeechService(None, SilentTextToSpeech(), language="en-GB", default_voice="af_test")
    caps = await service.capabilities()
    assert [v.id for v in caps.voices] == ["bm_test"]
    assert caps.default_voice == "bm_test"


@pytest.mark.skipif(
    os.environ.get("CONVERSA_SPEECH_E2E") != "1",
    reason="downloads ~600 MB of models; run with CONVERSA_SPEECH_E2E=1",
)
async def test_real_models_round_trip() -> None:
    """Kokoro speaks a learner-style sentence, Whisper must hear it verbatim,
    mistakes included: a tutor cannot have its transcriber fix the grammar."""
    from conversa.adapters.speech_kokoro import KokoroTextToSpeech
    from conversa.adapters.speech_whisper import WhisperSpeechToText

    settings = Settings()
    tts = KokoroTextToSpeech(models_dir=settings.models_dir)
    stt = WhisperSpeechToText(settings.stt_model, models_dir=settings.models_dir)
    wav = await tts.synthesize("Yesterday I go to the cinema with my friends.", voice="af_heart")
    transcript = await stt.transcribe(wav, language="en")
    words = transcript.text.lower()
    assert "i go to the cinema" in words, transcript.text
