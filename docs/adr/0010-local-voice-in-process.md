# 0010. Voice conversation with local Whisper and Kokoro, in-process

- Status: accepted
- Date: 2026-12-18

## Context

The product trains *conversation*. Typing practises writing; speaking is the skill learners want. Two pieces were missing:

- **Speech-to-text** for the learner. The browser's Web Speech API recognition sends audio to Google (Chrome) or does not exist (Firefox), and it silently "fixes" grammar. A tutor that hears "Yesterday I go" as "Yesterday I went" cannot correct anything.
- **Text-to-speech** for the tutor. The browser's `speechSynthesis` voices sound robotic on most systems; learners called it out.

Both must run on the learner's machine (ADR 0002 spirit), without a GPU, and through Docker (ADR 0008).

## Decision

Two new ports, `SpeechToText` and `TextToSpeech`, with in-process adapters:

| Port | Adapter | Model | Measured on a laptop CPU |
|---|---|---|---|
| `SpeechToText` | `WhisperSpeechToText` (faster-whisper / CTranslate2, int8) | `small.en` (configurable) | ~2.2 s for a 5 s utterance (`base.en`: ~0.8 s) |
| `TextToSpeech` | `KokoroTextToSpeech` (Kokoro-82M, ONNX Runtime, int8) | 28 English voices (US/GB) | ~0.35× real time: 1.5 s for 4.6 s of speech |

- Audio decoding (any browser format → 16 kHz mono) is ours (`adapters/audio.py`, PyAV), so we do not depend on faster-whisper's PyAV pinning.
- Models download on first use into `data/models` (the Docker `app-data` volume) and are warmed up in the background at startup (`CONVERSA_SPEECH_PRELOAD`).
- `SpeechService` (application layer) takes the language from the content pair, validates input, and falls back to a voice of the pair's language. No language is hard-coded.
- HTTP: `GET /api/speech` (models + voices), `POST /api/speech/transcriptions` (multipart audio → text), `POST /api/speech/synthesis` (text → WAV).
- The frontend streams speech: complete sentences of the tutor's reply are synthesised while the rest is still being generated, and play in order. With no server voice it falls back to the browser's voices.
- Whisper is configured for verbatim output (`condition_on_previous_text=False`, greedy decoding, VAD). A real-model test (`CONVERSA_SPEECH_E2E=1`) checks that a grammatical error survives transcription.

## Consequences

- Talk-first UX with no cloud speech service and no GPU. Voice works with every LLM provider, including the demo one.
- The backend image grows by ~400 MB (CTranslate2, ONNX Runtime, PyAV with FFmpeg) and first start downloads ~600 MB of models.
- Transcription and synthesis are CPU-bound; one of each runs at a time (locks), which is fine for a single-user app.
- Whisper can still normalise some errors (it is a language model too). The learner sees the transcript as their message, so a mis-hearing is visible; turning off auto-send lets them review it first.

## Alternatives considered

- **Browser Web Speech API**: zero install, but not local (Chrome), not universal (Firefox), and it corrects grammar.
- **A separate speech server** (e.g. an OpenAI-compatible `speaches` container): clean separation and GPU-friendly, but one more service to run natively and to document for every platform (rule 7). The `SpeechToText`/`TextToSpeech` ports keep that option open as an adapter.
- **Piper TTS**: faster and smaller, audibly less natural than Kokoro.
- **Whisper in the browser** (transformers.js): no backend work, but slow without WebGPU and a large per-tab download.
