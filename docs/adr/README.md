# Architecture decision records

Why the system is the way it is. Format and process: `.claude/skills/write-adr/SKILL.md`.

| # | Decision | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | accepted |
| [0002](0002-openai-compatible-llm-port.md) | One OpenAI-compatible LLM port for every local runtime | accepted |
| [0003](0003-separate-tutor-and-corrector-agents.md) | Separate tutor and corrector agents, run sequentially | accepted |
| [0004](0004-sqlite-without-orm.md) | SQLite with plain SQL migrations, no ORM | accepted |
| [0005](0005-deterministic-agent-evals.md) | Deterministic agent evals instead of LLM-as-judge | accepted |
| [0006](0006-generated-api-contract.md) | Frontend types generated from OpenAPI | accepted |
| [0007](0007-python-backend-react-frontend.md) | Python backend, React frontend, content as files | accepted |
| [0008](0008-docker-compose-first.md) | Docker Compose as the primary way to run everything | accepted |
| [0009](0009-claude-code-provider.md) | Claude through the local Claude Code runtime, as an optional provider | accepted |
| [0010](0010-local-voice-in-process.md) | Voice conversation with local Whisper and Kokoro, in-process | accepted |
