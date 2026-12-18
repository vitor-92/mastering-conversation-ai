# Backend guide

Python 3.12, FastAPI, uv. Hexagonal ("ports and adapters"). Read `docs/architecture.md` for the diagrams.

## Layers (`src/conversa/`)

| Package | Contains | May import |
|---|---|---|
| `domain/` | pydantic models + pure logic (`srs.schedule`) | nothing from the app |
| `ports.py` | `ChatModel`, `SpeechToText`, `TextToSpeech`, `ContentStore`, `Repository` protocols, port errors | `domain` |
| `agents/` | `TutorAgent`, `CorrectorAgent`, `SummarizerAgent`, prompts, structured-output helper | `domain`, `ports` |
| `application/` | use cases: `ConversationService`, `ReviewService`, `ProgressService` | `domain`, `ports`, `agents` |
| `adapters/` | OpenAI-compatible and Claude Code LLMs, demo/scripted LLMs, Whisper STT, Kokoro TTS, SQLite, filesystem content | `domain`, `ports` (+ httpx, sqlite3, claude_agent_sdk, faster_whisper, kokoro_onnx, av, numpy) |
| `api/` | FastAPI routes, schemas, SSE, `container.py` (composition root) | everything |
| `evals/` | eval runner + CLI | everything |

`uv run lint-imports` checks the table above (contracts in `pyproject.toml`).

## Conventions

- Use cases raise port errors (`NotFoundError`, `LLMError`, `SessionClosedError`). `main._register_errors` maps them to HTTP. No `HTTPException` outside `api/`.
- Every model call goes through a `ChatModel`. Agents never build HTTP requests.
- Structured output: `agents/structured.complete_structured` (schema → extraction → validation → one repair). Hand-write flat JSON schemas (no `$ref`) for local-backend grammar compatibility.
- New SQL → new file `adapters/migrations/NNNN_name.sql`. Never edit an applied migration.
- Tests: unit tests use `ScriptedChatModel`, `ScriptedSpeechToText`, `SilentTextToSpeech`; HTTP adapters use `httpx.MockTransport`; API tests use `TestClient` with a temp SQLite file. No network in tests (the real-model speech test is opt-in: `CONVERSA_SPEECH_E2E=1`).
- Speech errors: `InvalidAudioError` (bad input) → 422, `SpeechError` (engine missing/failed) → 503.
- `mypy --strict` must pass. Avoid `Any` outside I/O boundaries.

## Gates

```bash
uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run lint-imports && uv run pytest -q
```
