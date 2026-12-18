# Agents

This project has two kinds of agents:

1. **Runtime agents**: the LLM-powered components inside the product (tutor, corrector, summarizer).
2. **Development agents**: the Claude Code skills, subagents and hooks in `.claude/` that are used to build and maintain the product.

Both follow the same principles: narrow responsibilities, explicit contracts, measured behaviour, and code handling whatever code can guarantee.

---

## 1. Runtime agents

All three live in `backend/src/conversa/agents/`. They depend only on the `ChatModel` port, so they run unchanged on Ollama, LM Studio, llama.cpp, vLLM or a scripted test double.

| Agent | Job | Output | Temp. | Prompt |
|---|---|---|---|---|
| `TutorAgent` | stay in character, keep the conversation going at the learner's level | streamed text | 0.8 | `prompts/tutor.md` |
| `CorrectorAgent` | find mistakes in one learner message, explain them in the native language | JSON (schema-constrained) | 0.0 | `prompts/corrector.md` |
| `SummarizerAgent` | end-of-session feedback | JSON (schema-constrained) | 0.3 | `prompts/summarizer.md` |

### Why separate agents instead of one prompt

A 3–4B model asked to role-play *and* produce structured corrections in the same reply does both badly: it breaks character to correct, or forgets the JSON. Splitting gives each call one job, its own temperature, its own context window and its own eval set. The tutor prompt explicitly tells the model **not** to correct, because correction is someone else's job. [ADR 0003](adr/0003-separate-tutor-and-corrector-agents.md).

### Context engineering

- **Tutor.** System prompt = scenario (`ai_role`, `setting`, goal, vocabulary) + CEFR guidance + behaviour rules. Then a sliding window of the last N messages (`CONVERSA_HISTORY_WINDOW`, default 12). This keeps prompt processing time flat as the conversation grows, which matters on a laptop GPU. The tutor's opening line moves into the system prompt, and consecutive same-role turns are merged, because many chat templates (Gemma, Mistral) reject histories that do not strictly alternate user/assistant.
- **Corrector.** Sees only the learner's message and the previous partner line (for context such as "Two, please." being a valid answer). The taxonomy descriptions are listed in the prompt. Few-shot pairs are **generated from the taxonomy's own examples**, so they can never drift from the category ids.
- **Summarizer.** Full transcript plus the list of mistakes already found, so it does not have to re-detect them. Recommended lessons are **computed** from error counts, not generated.

### Reliable structured output from small models

`agents/structured.py` uses three layers:

1. **Constrained decoding.** The JSON schema goes to the backend (`response_format: json_schema`), which restricts sampling to valid tokens. The schema is hand-written and flat (no `$ref`) because local grammar converters handle that best. `category` is an `enum` built from the taxonomy.
2. **Tolerant extraction.** Strips code fences and chatter around the object.
3. **Validate and repair.** Pydantic validation; on failure the validation error is sent back once with a request to fix it.

Then `CorrectorAgent._reconcile` fixes what code can check: drops punctuation-only "issues", maps unknown categories to `other`, and derives `is_correct` from the issues instead of trusting the model's boolean.

### Cost and latency controls

- Messages under 3 words skip the corrector (no model call for "Yes, please").
- Per-agent model routing: `CONVERSA_CORRECTOR_MODEL` / `CONVERSA_SUMMARIZER_MODEL` can point to a different model than the tutor.
- Reasoning models: `<think>…</think>` blocks are filtered from the stream, even when the tags are split across chunks.
- Timings for each stage are returned to the UI and logged with the prompt version.

### Evaluation

`backend/evals/` holds versioned datasets and a runner (`uv run conversa-evals corrector|tutor`).

- **Corrector**: 35 cases (25 typical Brazilian-learner mistakes, 10 correct sentences near the boundary). Metrics: detection accuracy, category recall, fix rate, **false-positive rate** (the most damaging failure for a learner) and p50/p95 latency.
- **Tutor**: behavioural checks that are deterministic on purpose: English only, short, asks a question, does not correct, stays in character. An LLM-as-judge built on the same 4B model would be grading its own homework. [ADR 0005](adr/0005-deterministic-agent-evals.md).
- Every report records the **prompt version** (`corrector@v1`) and the model, and `--compare` diffs two runs.
- The rule-based demo model scores 0.65 on the corrector set. Any real model configuration has to beat that baseline to be worth its latency.

### Prompts as code

Prompts are Markdown files with front matter (`id`, `version`, `description`), rendered with `string.Template.substitute`, so a missing variable fails loudly instead of sending `$name` to the model. Unit tests render every prompt and check that no placeholder is left.

---

## 2. Development agents (Claude Code)

`.claude/` makes the repository *agent-ready*: an agent picking up a task finds the house rules, the right procedure and a reviewer for the result.

```
CLAUDE.md                  project map, commands, rules, index of skills/agents
backend/CLAUDE.md          layer table and backend conventions (loaded when working there)
frontend/CLAUDE.md         frontend conventions
content/CLAUDE.md          content conventions
.claude/
├── skills/                procedures: how to do a recurring task correctly
├── agents/                specialised subagents: who reviews or does focused work
├── hooks/                 deterministic guardrails
└── settings.json          permissions + hook wiring
```

### Skills: procedures

Each skill encodes a recurring task with its cross-cutting checklist: the files that must change together and the gate that proves it worked.

| Skill | Encodes |
|---|---|
| `author-lesson`, `author-scenario` | content formats, and how scenario fields become tutor prompt text |
| `add-error-category` | the taxonomy is a contract between the corrector schema, lessons, progress data and evals |
| `add-eval-case` | how to turn a behaviour bug into a regression case |
| `tune-agent-prompt` | eval-driven prompt iteration: baseline → one hypothesis → version bump → compare |
| `add-llm-provider` | implementing the `ChatModel` port with tests and no network |
| `add-language-pair` | adding a pair with zero code changes |
| `change-api` | backend → OpenAPI → generated TS types → UI, in one change |
| `write-adr` | when and how to record a decision |

### Subagents: roles with limited tools

| Subagent | Tools | Why it is separate |
|---|---|---|
| `pedagogy-reviewer` | read-only | domain-expert review (linguistics, CEFR) that the main agent should not grade itself |
| `eval-analyst` | read + run | turns raw eval reports into root-cause groups and hypotheses; does not edit, so it cannot game its own metrics |
| `prompt-engineer` | edit prompts only | bounded write scope; must follow the measured loop |
| `architecture-reviewer` | read + run checks | reviews boundaries and ADR coverage with fresh context, not anchored on the author's reasoning |

Separation of duties is deliberate: the agent that changes a prompt is never the one that judges it, and nobody with write access to prompts has write access to the eval datasets.

### Hooks: guardrails that do not depend on the model remembering

| Hook | Event | Effect |
|---|---|---|
| `guard_eval_datasets.py` | PreToolUse (Edit/Write) | any edit to `backend/evals/datasets/` needs explicit human confirmation |
| `format_file.py` | PostToolUse (Edit/Write) | ruff/prettier on the touched file, so diffs stay clean |

Permissions in `settings.json` pre-approve the read-only and test commands agents run all the time, deny reading `.env` files, and deny editing the initial migration.

### Typical flows

- **"The corrector flags correct sentences."** `add-eval-case` (reproduce) → `eval-analyst` (baseline + diagnosis) → `prompt-engineer` (measured iterations) → `eval-analyst` (confirm) → PR with a before/after table.
- **"Add a lesson about phrasal verbs."** `author-lesson` → `conversa-content validate` → `pedagogy-reviewer`.
- **"Show streak days in progress."** `change-api` → `architecture-reviewer` → gates.
