---
name: change-api
description: Add or change a backend HTTP endpoint or response shape and propagate it to the frontend through the generated OpenAPI types. Use for any change in backend/src/conversa/api/ or to a domain model that the API returns.
---

# Change the API, end to end

The OpenAPI document is the contract between backend and frontend. Frontend types are **generated** from it, never written by hand, and CI fails if the committed contract drifts from what the backend serves.

## Steps

1. **Backend.**
   - Use-case logic goes in `application/`, never in `api/routes.py`. Routes translate HTTP to use-case calls and nothing else.
   - Request/response models go in `api/schemas.py`. Reuse domain models when they are already the right public shape.
   - Domain errors are mapped to status codes in `main._register_errors`. Do not raise `HTTPException` from use cases.
   - Streaming (SSE) events: add the dataclass in `application/conversation.py`, the pydantic model in `api/schemas.py`, add it to the `TurnEventOut` union and to `to_event_out`. The union is published in OpenAPI as `TurnEvent`.
2. **Test it** in `backend/tests/integration/test_api.py` through `TestClient`.
3. **Regenerate the contract and types:**
   ```bash
   cd backend && uv run conversa-openapi > ../frontend/src/api/openapi.json
   cd ../frontend && npm run gen:api
   ```
4. **Frontend.** `npm run typecheck` now shows every place that must adapt. Use the types from `src/api/schema.d.ts` through `src/api/client.ts`.
5. **Gates:**
   ```bash
   cd backend && uv run pytest -q && uv run mypy && uv run lint-imports
   cd ../frontend && npm run typecheck && npm test && npm run lint
   ```
6. Commit `openapi.json` and `schema.d.ts` in the same commit as the backend change.

Breaking changes are acceptable before 1.0, but say so in the PR title (`feat(api)!: ...`).
