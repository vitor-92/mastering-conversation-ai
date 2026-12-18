# 0007. Python backend, React frontend, content as files

- Status: accepted
- Date: 2026-12-17

## Context

The product's core is LLM orchestration today, and speech (speech-to-text, text-to-speech, pronunciation) on the roadmap. The best local speech tooling (faster-whisper, Piper, phoneme alignment) is Python-first. The UI is an interactive single-page app with streaming. Learning content (lessons, scenarios, taxonomy) will be written by contributors who are teachers, not programmers.

## Decision

- **Backend: Python 3.12 + FastAPI + pydantic**, managed with `uv`. Pydantic models double as content schema, API schema and LLM output schema.
- **Frontend: React + TypeScript + Vite**, plain CSS with design tokens. No SSR: the app runs locally, and SEO is irrelevant.
- **Content: YAML and Markdown files in git**, validated in CI against the pydantic schemas.

## Consequences

- Voice features can be added in-process without a second runtime.
- One schema language (pydantic) for content, API and model output.
- Two toolchains (uv and npm). Contained by the generated API contract (ADR 0006) and by Docker (ADR 0008).
- Content changes are reviewable pull requests with diffs, and `conversa-content validate` catches broken references before merge.

## Alternatives considered

- **Full-stack TypeScript (Next.js / Node)**: one language, but weaker local speech ecosystem.
- **Content in the database with an admin UI**: needs an editor, auth and migrations for content. Files plus PRs give review and history for free.
- **Desktop shell (Tauri/Electron)**: a better install story later. Not needed to validate the product; the web UI can be wrapped later without changing the backend.
