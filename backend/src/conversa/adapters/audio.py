"""Audio encoding helpers shared by the speech adapters."""

from __future__ import annotations

import io
import wave
from typing import Any

import av
import numpy as np
from numpy.typing import NDArray

from conversa.ports import InvalidAudioError

WHISPER_RATE = 16_000


def decode_to_mono(data: bytes, rate: int = WHISPER_RATE) -> NDArray[np.float32]:
    """Decode any container/codec FFmpeg knows (webm/opus from Chrome and
    Firefox, mp4/aac from Safari, wav, ogg…) to mono float32 PCM at ``rate``.

    Done here rather than by faster-whisper so the adapter does not depend on
    which PyAV API version faster-whisper was written against.
    """
    chunks: list[NDArray[Any]] = []
    try:
        with av.open(io.BytesIO(data), mode="r") as container:
            if not container.streams.audio:
                raise InvalidAudioError("The upload has no audio track.")
            resampler = av.AudioResampler(format="s16", layout="mono", rate=rate)
            for frame in container.decode(audio=0):
                chunks += [f.to_ndarray().reshape(-1) for f in resampler.resample(frame)]
            chunks += [f.to_ndarray().reshape(-1) for f in resampler.resample(None)]
    except InvalidAudioError:
        raise
    except Exception as exc:  # PyAV raises a family of FFmpeg errors
        raise InvalidAudioError(f"Could not decode the audio: {exc}") from exc
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def encode_wav(samples: NDArray[np.float32], sample_rate: int) -> bytes:
    """Mono float32 [-1, 1] → 16-bit PCM WAV."""
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sample_rate)
        out.writeframes(pcm.tobytes())
    return buffer.getvalue()
