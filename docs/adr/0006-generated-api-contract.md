# 0006. Frontend types generated from OpenAPI

- Status: accepted
- Date: 2026-12-17

## Context

Backend (Python) and frontend (TypeScript) share about 30 data shapes, including a discriminated union of streamed events. Hand-written TypeScript types drift silently: the backend renames a field and the UI breaks at runtime.

## Decision

The backend's OpenAPI document is the contract. `uv run conversa-openapi` writes it to `frontend/src/api/openapi.json`, and `npm run gen:api` (openapi-typescript) generates `schema.d.ts`. Both files are committed. FastAPI cannot express the SSE event union on its own, so it is injected into the OpenAPI components as `TurnEvent`, built from the same pydantic models that serialise the events. CI regenerates `openapi.json` and fails on any diff.

## Consequences

- A breaking backend change fails `npm run typecheck` in the same PR, not in production.
- Reviewers see contract changes as a diff of `openapi.json`.
- Changing the API takes one extra step (`change-api` skill).

## Alternatives considered

- **Hand-written TS types**: they drift.
- **Generated full client (orval, openapi-generator)**: more generated code than this small API needs; a thin typed `fetch` wrapper is enough.
- **tRPC / shared TS backend**: would force a TypeScript backend (see ADR 0007).
