## What and why

<!-- One or two sentences. Link the issue if there is one. -->

## How it was verified

- [ ] Backend gates: `uv run ruff check . && uv run mypy && uv run lint-imports && uv run pytest -q`
- [ ] Frontend gates: `npm run typecheck && npm run lint && npm test && npm run build`
- [ ] Content: `uv run conversa-content validate` (if `content/` changed)
- [ ] API contract regenerated (if the API changed): `openapi.json` + `schema.d.ts`

## Agent behaviour (if prompts, taxonomy or models changed)

| Metric | Before | After |
|---|---|---|
| prompt version | | |
| model | | |
| score | | |
| false_positive_rate | | |

## Decisions

- [ ] No architectural decision, or an ADR was added in `docs/adr/`
