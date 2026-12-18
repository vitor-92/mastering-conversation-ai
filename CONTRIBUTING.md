# Contributing

Thanks for helping! Contributions of all kinds are welcome: code, lessons, scenarios, eval cases, translations.

## Fastest setup: Docker

```bash
cp .env.example .env
docker compose -f compose.yaml -f compose.dev.yaml -f compose.demo.yaml up --build
# UI with hot reload: http://localhost:5173 · API docs: http://localhost:8000/docs
```

Run the gates inside the containers:

```bash
DEV="-f compose.yaml -f compose.dev.yaml -f compose.demo.yaml"
docker compose $DEV run --rm --no-deps app sh -c "ruff check . && mypy && lint-imports && pytest -q"
docker compose $DEV run --rm --no-deps web sh -c "npm run typecheck && npm run lint && npm test"
```

## Native setup

Requires Python 3.12 + [uv](https://docs.astral.sh/uv/) and Node 22.

```bash
cd backend && uv sync && uv run pytest -q
cd ../frontend && npm install && npm test
```

## Ground rules

- Read [`CLAUDE.md`](CLAUDE.md). It is written for AI agents but is the shortest accurate guide for humans too.
- Conventional Commits: `feat(agents): …`, `fix(api): …`, `content(lessons): …`, `docs(adr): …`.
- **Content:** original writing only. Explanations in the learner's native language. Follow the skill files in `.claude/skills/` (`author-lesson`, `author-scenario`).
- **Agent behaviour:** a bad correction is a bug. Report it with the "Wrong correction" issue template, or add an eval case (`.claude/skills/add-eval-case`). Prompt changes need before/after eval numbers.
- **Architecture:** decisions go in `docs/adr/`. The dependency rule is enforced by `lint-imports`.

## Using AI coding agents

The repo is set up for Claude Code: project rules in `CLAUDE.md`, procedures in `.claude/skills/`, reviewer subagents in `.claude/agents/`, and guardrail hooks in `.claude/settings.json`. See [`docs/agents.md`](docs/agents.md#2-development-agents-claude-code). Agent-written PRs follow the same gates as human ones.
