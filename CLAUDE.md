# Conversa — agent guide

Local-first language tutor: the learner role-plays conversations with an LLM running on their own machine (Ollama, LM Studio, llama.cpp…). Every message gets structured feedback, mistakes become spaced-repetition cards, and each mistake links to a theory lesson. First language pair: English for Brazilian Portuguese speakers.

## Map

| Path | What | More |
|---|---|---|
| `backend/` | Python 3.12, FastAPI, hexagonal architecture | `backend/CLAUDE.md` |
| `backend/src/conversa/agents/` | Runtime agents: tutor, corrector, summarizer + versioned prompts | `docs/agents.md` |
| `backend/evals/` | Eval datasets + reports for the runtime agents | skill `tune-agent-prompt` |
| `frontend/` | React + TypeScript + Vite, types generated from OpenAPI | `frontend/CLAUDE.md` |
| `content/<target>/<native>/` | Scenarios, lessons, error taxonomy (data, not code) | `content/CLAUDE.md` |
| `docs/` | Architecture, agents, ADRs, roadmap | `docs/adr/README.md` |
| `.claude/` | Skills, subagents and hooks for developing this repo | this file |

## Commands

```bash
# backend (from backend/)
uv sync                                   # install
uv run conversa                           # API on :8000 (serves frontend/dist if built)
CONVERSA_LLM_PROVIDER=demo uv run conversa   # no LLM needed (rule-based stand-in)
uv run pytest -q                          # tests
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run lint-imports
uv run conversa-content validate          # content schema + cross-references
uv run conversa-evals corrector|tutor     # agent evals against the configured model

# frontend (from frontend/)
npm install && npm run dev                # :5173, proxies /api to :8000
npm run typecheck && npm run lint && npm test && npm run build
```

## Rules

1. **Dependency rule.** `domain` ← `ports` ← `agents`/`application` ← `adapters`/`api`. Inner layers never import outer ones. Concrete classes meet only in `backend/src/conversa/api/container.py`. `lint-imports` enforces this in CI.
2. **Don't ask the LLM for what code can compute.** Recommended lessons, category validity, consistency of `is_correct` and timings are computed. LLMs do language.
3. **Prompts are versioned code.** Any prompt edit bumps `version` in its front matter and comes with eval numbers (skill `tune-agent-prompt`).
4. **Eval datasets are ground truth.** Never weaken an expectation to make a prompt pass. A hook asks for confirmation on every dataset edit.
5. **The API contract is generated.** Backend change → `uv run conversa-openapi > ../frontend/src/api/openapi.json` → `npm run gen:api`. Never hand-write API types (skill `change-api`).
6. **Content is data.** A new scenario, lesson or language pair must not need code changes. If it does, write an ADR.
7. **Proportionate engineering.** Single-user, local app: no new services, queues or ORMs without an ADR.
8. Conventional Commits (`feat(agents): …`, `fix(api): …`, `docs(adr): …`). Code, comments and docs in English; learner-facing content and UI in the learner's native language.

## Skills (`.claude/skills/`)

| Skill | Use when |
|---|---|
| `author-lesson` | writing/revising a theory lesson |
| `author-scenario` | creating a role-play scenario |
| `add-error-category` | changing the error taxonomy (a cross-cutting contract) |
| `add-eval-case` | a behaviour bug was reported or fixed; new category/scenario |
| `tune-agent-prompt` | changing any runtime agent prompt (measure before/after) |
| `add-llm-provider` | supporting a model backend that is not OpenAI-compatible |
| `add-language-pair` | teaching a new language or serving a new native language |
| `change-api` | any endpoint or response-shape change, end to end |
| `write-adr` | recording an architecture decision |

## Subagents (`.claude/agents/`)

| Agent | Role | Writes? |
|---|---|---|
| `pedagogy-reviewer` | linguistic accuracy, CEFR fit, teaching quality of content | no |
| `eval-analyst` | runs evals, groups failures by root cause, proposes hypotheses | no |
| `prompt-engineer` | measured prompt iterations on runtime agents | prompts only |
| `architecture-reviewer` | layer boundaries, contracts, ADR coverage of a diff | no |

Typical pipelines: content change → `pedagogy-reviewer`. Agent-quality issue → `eval-analyst` → `prompt-engineer` → `eval-analyst` (confirm). Multi-layer change → `architecture-reviewer` before commit.

## Definition of done

Backend gates and frontend gates (commands above) pass; content validates; new behaviour has a test (code) or an eval case (agent behaviour); docs/ADR updated when a decision was made.
