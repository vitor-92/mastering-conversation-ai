# 0009. Claude through the local Claude Code runtime, as an optional provider

- Status: accepted
- Date: 2026-12-18

## Context

The product is local-first: the learner's own machine runs the model (ADR 0002). That needs a GPU, or at least patience on a CPU, plus a model download. Some learners, including the maintainer during development, already pay for a Claude subscription and have Claude Code installed. For them a stronger model with no GPU is one setting away, if the app can use the Claude Code login.

Claude Code can be embedded as a library through the Claude Agent SDK (`claude-agent-sdk`, which bundles the CLI). It authenticates the way Claude Code does: the logged-in subscription, or a `CLAUDE_CODE_OAUTH_TOKEN` made with `claude setup-token` for headless use (Docker).

## Decision

Add a second `ChatModel` adapter, `adapters/llm_claude_code.py`, selected with `CONVERSA_LLM_PROVIDER=claude_code`. Model and effort come from `CONVERSA_CLAUDE_MODEL` (default `opus`) and `CONVERSA_CLAUDE_EFFORT`.

Claude Code is an agent runtime. The adapter reduces it to a plain chat model:

- `tools=[]`, `max_turns=1`, `setting_sources=[]` (no project CLAUDE.md, skills or hooks), and a neutral temporary `cwd`.
- Every call is a fresh, stateless session. The chat history is rendered into the prompt as a `<conversation>` transcript, because the SDK takes one prompt string.
- JSON output is requested in the system prompt with the agent's schema. The existing structured-output layer (extract → validate → one repair) does the rest, as for local models without grammar support.
- Starting the CLI costs about 1.5 s. A **warm pool** keeps up to 4 pre-connected sessions keyed by (model, system prompt). A conversation's system prompts are stable, so from the second turn on that cost is paid in the background while the current turn runs.

`claude_agent_sdk` is added to the import-linter contract that forbids it in `agents/` and `application/`. Only the adapter knows about it.

## Consequences

- No GPU and no model download; corrections are clearly better than 4–8B local models. Measured on the maintainer's machine with Opus: about 8–10 s for a full turn (streamed reply plus correction).
- `temperature` and `max_tokens` are ignored: the SDK does not expose them. The tutor's length is controlled by its prompt.
- Data leaves the machine. This contradicts local-first, so it is opt-in and the default stays `openai_compatible`.
- Claude Code adds account context to the session. In a probe the model greeted the maintainer by name even with `setting_sources=[]`. This is harmless for personal use, but it is a reason not to run a shared instance on one person's login.
- If `ANTHROPIC_API_KEY` is set, Claude Code bills that key instead of the subscription. `/api/health` warns about this.
- **Terms of use.** Anthropic's Agent SDK documentation says that, unless previously approved, third-party developers may not offer claude.ai login or rate limits in their products. This provider is meant for a user running the app for themselves with their own Claude Code login. It is not a way to share a subscription or to offer Claude to other users. Anyone distributing or hosting the app for others should use an API key with the official API or a local model.
- Docker: `compose.claude.yaml` passes `CLAUDE_CODE_OAUTH_TOKEN` from `.env`. The host login (`~/.claude`) is not mounted, to keep credentials out of the container filesystem.

## Alternatives considered

- **Anthropic API with an API key** (`anthropic` SDK): the right choice for anything shared, and possibly a future provider. It does not use the subscription the user already has, which was the point here.
- **Shelling out to `claude -p` per call**: simpler, but it pays the full start-up on every call and streams less cleanly than the SDK.
- **An OpenAI-compatible proxy in front of Claude Code**: would reuse the existing adapter, but adds a service to run (ADR-worthy by itself) and hides the start-up cost instead of managing it.
