# Conversa: practise speaking a language with an AI that runs on your own computer

[![CI](https://github.com/vitor-92/mastering-conversation-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/vitor-92/mastering-conversation-ai/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![TypeScript](https://img.shields.io/badge/typescript-strict-blue)

🇧🇷 [Leia em português](README.pt-BR.md)

Conversa is a local-first conversation tutor. You **speak** your way through real situations (ordering coffee, a job interview, a daily stand-up) with an LLM running on **your** machine through Ollama, LM Studio or llama.cpp, and the tutor talks back with a natural neural voice. Every sentence you say gets structured feedback in your native language, every mistake becomes a spaced-repetition card, and every mistake links to the grammar lesson that explains it.

The first language pair is **English for Brazilian Portuguese speakers**. Adding a pair is a content change, not a code change.

> No account, no cloud, no API bill. Your conversations never leave your computer.

## How it works

```
 you speak ──► Whisper (local) ──► text
 you type  ─┘
            └─► Tutor agent ──(streams reply)──► Kokoro voice, sentence by sentence, while…
          └─► Corrector agent ──(JSON, schema-constrained)──► feedback in Portuguese
                                                         ├─► review card (SM-2)
                                                         └─► link to the lesson for that mistake
 end of session ──► Summarizer agent ──► strengths, focus areas, recommended lessons
```

- **8 scenarios** (A1–B1), from a coffee shop in New York to a tech job interview.
- **18 error categories** typical of Brazilian learners (`I have 25 years`, `Is raining`, `I pretend to travel`, `depends of`…).
- **14 theory lessons** (A1–B1), each explaining *why* a Portuguese speaker makes that mistake.
- Spaced-repetition review of your own mistakes, and progress by error category.
- **Voice conversation**: speech-to-text with faster-whisper and 28 natural voices with Kokoro, both running locally on CPU ([ADR 0010](docs/adr/0010-local-voice-in-process.md)).

## Quickstart (Docker)

Everything runs with Docker Compose. Pick one:

```bash
# 1. Just look around: rule-based demo model, no GPU, no download (~1 min)
docker compose -f compose.yaml -f compose.demo.yaml up --build

# 2. The real thing on an NVIDIA GPU: bundles Ollama and downloads gemma3:4b (~3 GB) on first run
docker compose -f compose.yaml -f compose.gpu.yaml up --build

# 3. You already run Ollama / LM Studio on your machine (best on macOS)
docker compose -f compose.yaml -f compose.host-llm.yaml up --build

# 4. No GPU, but a Claude subscription: `claude setup-token`, put CLAUDE_CODE_OAUTH_TOKEN in .env
docker compose -f compose.yaml -f compose.claude.yaml up --build
```

Open **http://localhost:8000**. Copy `.env.example` to `.env` to choose the model, or set `COMPOSE_FILE` there so a plain `docker compose up` uses your overlays.

<details>
<summary>Without Docker</summary>

Requires Python 3.12 + [uv](https://docs.astral.sh/uv/), Node 22 and a model server (e.g. `ollama pull gemma3:4b`).

```bash
cd frontend && npm install && npm run build && cd ..
cd backend && uv sync && uv run conversa          # http://localhost:8000
# no model? CONVERSA_LLM_PROVIDER=demo uv run conversa
# Claude Code installed and logged in? CONVERSA_LLM_PROVIDER=claude_code uv run conversa
```
</details>

### Choosing a model

Any OpenAI-compatible server works. Suggested starting points by GPU memory:

| VRAM | Model (Ollama tag) | Notes |
|---|---|---|
| 4 GB | `gemma3:4b` (default), `qwen3:4b`, `llama3.2:3b` | good conversation; corrections are decent |
| 8 GB | `qwen3:8b`, `llama3.1:8b` | noticeably better corrections |
| 12 GB+ | `gemma3:12b` | best quality on consumer hardware |
| CPU only | `llama3.2:3b` | works, but expect several seconds per reply |

Each agent can use its own model: `CONVERSA_CORRECTOR_MODEL=qwen3:8b` gives a stronger model only for corrections. Measure your choice with the evals (below).

**Claude instead of a local model.** `CONVERSA_LLM_PROVIDER=claude_code` runs the agents on Claude through the Claude Code runtime (Claude Agent SDK) and your Claude subscription, so no GPU and no API key are needed. Pick the model with `CONVERSA_CLAUDE_MODEL` (`opus` by default, `sonnet`, `haiku`). Expect about 8–10 s per turn, reply plus correction. This is a convenience for personal use; read [ADR 0009](docs/adr/0009-claude-code-provider.md) for the trade-offs and the terms-of-use note.

## Architecture

Hexagonal backend (Python 3.12, FastAPI) and a React + TypeScript SPA, with SQLite storage and content stored as YAML/Markdown files. The full write-up with diagrams is in [docs/architecture.md](docs/architecture.md).

```mermaid
flowchart LR
    ui[React SPA] -->|REST + SSE| api[FastAPI]
    api --> app[use cases]
    app --> agents[Tutor · Corrector · Summarizer]
    agents -->|ChatModel port| llm[(Ollama / LM Studio / llama.cpp)]
    app -->|Repository port| db[(SQLite)]
    app -->|ContentStore port| content[/content/en/pt-BR/]
```

| Concern | Choice | Why ([ADRs](docs/adr/README.md)) |
|---|---|---|
| Model backends | one OpenAI-compatible adapter behind a `ChatModel` port | covers every local runtime; tests run with no GPU ([0002](docs/adr/0002-openai-compatible-llm-port.md)) |
| Voice | faster-whisper + Kokoro in-process, behind `SpeechToText`/`TextToSpeech` ports | talk-first practice, offline, no GPU; transcripts keep the learner's mistakes ([0010](docs/adr/0010-local-voice-in-process.md)) |
| Claude option | Claude Agent SDK adapter with a warm session pool | no GPU needed; hides the ~1.5 s CLI start-up ([0009](docs/adr/0009-claude-code-provider.md)) |
| Agents | tutor and corrector as separate calls, sequential, tutor streams first | small models do one job well; the learner reads while feedback is computed ([0003](docs/adr/0003-separate-tutor-and-corrector-agents.md)) |
| Storage | SQLite + numbered SQL migrations | zero setup for a single-user local app ([0004](docs/adr/0004-sqlite-without-orm.md)) |
| API contract | OpenAPI → generated TypeScript types, drift-checked in CI | a backend change that breaks the UI fails the build ([0006](docs/adr/0006-generated-api-contract.md)) |
| Packaging | multi-stage Dockerfile + layered compose files | one command for demo, GPU, host-LLM and dev modes ([0008](docs/adr/0008-docker-compose-first.md)) |

The dependency rule (`domain ← ports ← agents/application ← adapters/api`) is **enforced** by import-linter in CI, not just documented.

## AI engineering

Details in [docs/agents.md](docs/agents.md).

- **Reliable structured output from 4B models**: JSON-schema constrained decoding, tolerant extraction, pydantic validation with one repair round-trip, then deterministic reconciliation (`is_correct` derived from issues, unknown categories mapped to `other`, punctuation-only "mistakes" dropped).
- **Context engineering**: bounded history window, chat-template-safe role alternation, a schema `enum` generated from the taxonomy, and few-shot examples generated from the taxonomy so they never drift.
- **Prompts as versioned code**: Markdown files with front-matter versions, strict templating, and the version logged with every call and recorded in every eval report.
- **Evals**: 35 corrector cases (with false-positive coverage) and behavioural tutor checks, deterministic by design ([0005](docs/adr/0005-deterministic-agent-evals.md)). `uv run conversa-evals corrector --compare <previous report>` shows deltas.
- **Latency**: streaming, per-stage timings in the UI, a corrector skip for very short messages, and `<think>` filtering for reasoning models.
- **Code computes what code can**: recommended lessons, error statistics and consistency checks never go through the LLM.

## Built to be worked on by AI agents

The repo ships a complete [Claude Code](https://claude.com/claude-code) setup, so an agent picking up a task finds the rules, the procedure and a reviewer:

- [`CLAUDE.md`](CLAUDE.md), plus nested ones for `backend/`, `frontend/` and `content/`: map, commands, rules.
- **9 skills** in [`.claude/skills/`](.claude/skills/): procedures for recurring tasks with their cross-cutting checklists (`tune-agent-prompt`, `add-error-category`, `change-api`, `author-lesson`…).
- **4 subagents** in [`.claude/agents/`](.claude/agents/) with separated duties: `pedagogy-reviewer`, `eval-analyst`, `prompt-engineer`, `architecture-reviewer`. The agent that edits prompts never grades them, and cannot edit the eval datasets.
- **Hooks**: auto-formatting after every edit, and a guard that requires human confirmation before anyone (human or agent) changes eval ground truth.

## Development

```bash
# Docker: hot reload for API and UI (UI on :5173), no local toolchain needed
docker compose -f compose.yaml -f compose.dev.yaml -f compose.demo.yaml up --build

# Quality gates, inside the dev containers
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps app sh -c "ruff check . && mypy && lint-imports && pytest -q"
docker compose -f compose.yaml -f compose.dev.yaml run --rm --no-deps web npm test

# Agent evals against the bundled Ollama
docker compose -f compose.yaml -f compose.dev.yaml -f compose.gpu.yaml run --rm app conversa-evals corrector
```

CI runs: ruff, mypy `--strict`, import-linter contracts, pytest, content validation, the eval harness, OpenAPI and TypeScript-type drift checks, ESLint, Prettier, Vitest, the production build, and a Docker build with an end-to-end smoke test.

## Project structure

```
backend/src/conversa/
  domain/        models, SM-2 scheduler (pure)
  ports.py       ChatModel, Repository, ContentStore
  agents/        tutor, corrector, summarizer + prompts/*.md
  application/   use cases
  adapters/      OpenAI-compatible LLM, demo LLM, SQLite, filesystem content
  api/           FastAPI routes, SSE, composition root
  evals/         eval runner
backend/evals/datasets/   corrector.yaml, tutor.yaml
frontend/src/   api/ (generated types, SSE parser) · features/ (chat, lessons, review, progress)
content/en/pt-BR/         scenarios/, lessons/, error-taxonomy.yaml
docs/           architecture, agents, ADRs, roadmap
.claude/        skills, subagents, hooks
```

## Roadmap

Hands-free voice mode, pronunciation feedback, a placement test, published eval baselines per model, and a second language pair. See [docs/roadmap.md](docs/roadmap.md).

## Contributing

Lessons, scenarios, eval cases and code are all welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Learning content is original and covered by the same license.
