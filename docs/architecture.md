# Architecture

Conversa is a single-user application that runs entirely on the learner's computer: a Python API, a React UI and an LLM server the learner already has (Ollama, LM Studio, llama.cpp…). Nothing leaves the machine.

## System context

```mermaid
flowchart LR
    learner([Learner]) -->|browser| ui[React SPA]
    ui -->|REST + SSE /api| api[Conversa API<br/>FastAPI]
    api -->|OpenAI-compatible HTTP| llm[(Local LLM server<br/>Ollama / LM Studio / llama.cpp)]
    api --> db[(SQLite<br/>data/conversa.db)]
    api --> content[/content/en/pt-BR<br/>YAML + Markdown/]
```

In production (Docker) the API also serves the built SPA, so the whole app is one process plus the model server.

## Backend layers

Hexagonal architecture ("ports and adapters"). The arrows show allowed imports. `lint-imports` enforces them in CI (contracts in `backend/pyproject.toml`).

```mermaid
flowchart TB
    subgraph core[Core: no I/O, no frameworks]
        domain[domain<br/>models, SRS scheduler]
        ports[ports<br/>ChatModel, Repository, ContentStore]
        agents[agents<br/>Tutor, Corrector, Summarizer<br/>+ versioned prompts]
        app[application<br/>ConversationService, ReviewService, ProgressService]
    end
    subgraph edge[Edge]
        adapters[adapters<br/>OpenAI-compatible LLM, Demo LLM,<br/>SQLite, filesystem content]
        api[api<br/>FastAPI routes, SSE, container]
    end
    ports --> domain
    agents --> ports
    app --> agents
    app --> ports
    adapters --> ports
    api --> app
    api --> adapters
```

`api/container.py` is the **composition root**: the only place where concrete adapters are instantiated and injected. Swapping the model backend, the database or the content source is a change there and nowhere else.

## A conversation turn

A turn is an event stream, not a request/response, because three things finish at different times on a local GPU.

```mermaid
sequenceDiagram
    autonumber
    participant UI as React UI
    participant API as POST /sessions/{id}/messages
    participant S as ConversationService
    participant T as TutorAgent
    participant C as CorrectorAgent
    participant M as Local LLM
    participant DB as SQLite

    UI->>API: {content}
    API->>S: take_turn()
    S->>DB: save user message
    S-->>UI: event user_message
    S->>T: reply(scenario, level, history window)
    T->>M: chat/completions (stream, T=0.8)
    loop tokens
        M-->>T: delta
        T-->>UI: event token
    end
    S->>DB: save assistant message
    S-->>UI: event assistant_message
    S->>C: correct(text, level, context)
    C->>M: chat/completions (json_schema, T=0)
    M-->>C: JSON
    C->>C: validate, repair once, reconcile
    S->>DB: save correction (+ review card if wrong)
    S-->>UI: event correction
    S-->>UI: event done {timings_ms}
```

Design points:

- **Tutor first, corrector second, sequential.** The learner reads the reply while feedback is computed. On 4–8 GB of VRAM the model server handles one request at a time anyway, so running both in parallel would only delay the reply ([ADR 0003](adr/0003-separate-tutor-and-corrector-agents.md)).
- **Failure isolation.** If the model is down, the learner's message is still saved, and each stage reports its own `error` event. The UI explains how to start the model.
- **Validation before streaming.** The first event is pulled before the HTTP response starts, so "session not found" is a real 404 and not an error hidden inside a 200 stream.
- **Timings in every turn** (`tutor_first_token`, `tutor_total`, `corrector`) make latency visible in the UI and in logs.

## Data model

| Table | Holds |
|---|---|
| `sessions` | scenario, level, start/end, end-of-session summary (JSON) |
| `messages` | user and assistant turns |
| `corrections` | one per user message (JSON), plus `correction_issues` (one row per issue) for aggregate queries |
| `review_cards` | SM-2 state + due date, created from corrected messages |

Migrations are numbered SQL files applied at startup ([ADR 0004](adr/0004-sqlite-without-orm.md)).

## Frontend

React + TypeScript + Vite, organised by feature (`chat`, `lessons`, `review`, `progress`). API types are generated from the backend's OpenAPI document with `openapi-typescript`, including the streamed `TurnEvent` union, so a backend change that breaks the UI fails `npm run typecheck` ([ADR 0006](adr/0006-generated-api-contract.md)).

## Quality gates (CI)

| Gate | Tool |
|---|---|
| Format and lint | ruff, ESLint, Prettier |
| Types | mypy `--strict`, `tsc` strict |
| Architecture | import-linter contracts |
| Tests | pytest (unit + HTTP integration), Vitest |
| Content | `conversa-content validate` (schema + cross-references) |
| API contract | committed `openapi.json` must equal the generated one |
| Agent harness | `conversa-evals --demo` (the eval pipeline itself runs end to end) |
| Image | Docker build |

Agent *quality* evals need a real model and a GPU, so they run locally, not in CI. See [agents.md](agents.md#evaluation).
