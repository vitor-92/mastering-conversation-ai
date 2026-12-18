# Frontend: guidance for agents

React 18 + TypeScript (strict) + Vite. No CSS framework, no state library.

## Commands (run from `frontend/`)

| Task                                                  | Command                                                 |
| ----------------------------------------------------- | ------------------------------------------------------- |
| Dev server (proxies `/api` to `127.0.0.1:8000`)       | `npm run dev`                                           |
| Regenerate API types                                  | `npm run gen:api`                                       |
| Type check / lint / format                            | `npm run typecheck` · `npm run lint` · `npm run format` |
| Tests (Vitest + Testing Library)                      | `npm test`                                              |
| Production build (served by the backend from `dist/`) | `npm run build`                                         |

Before finishing, all of these must pass: `typecheck`, `lint`, `format:check`, `test`, `build`.

## The API contract

- `src/api/openapi.json` is exported from the backend (`uv run conversa-openapi`). `src/api/schema.d.ts` is **generated** from it.
- Never hand-write API request or response types. Import them from `src/api/types.ts`, which only aliases `components["schemas"]`.
- After any backend API change, re-export `openapi.json`, run `npm run gen:api` and fix the type errors. CI fails if the committed files drift. See the `change-api` skill.
- Backend models serialise defaults as required (`json_schema_serialization_defaults_required`), so list fields are never `undefined` in responses.
- A conversation turn is a server-sent event stream. `src/api/sse.ts` parses it into the generated `TurnEvent` union. `features/chat/turnReducer.ts` folds events into screen state. Keep both pure and unit-tested.

## Folder conventions

- `src/api/`: HTTP client, SSE parser, generated types. No React here.
- `src/features/<feature>/`: one folder per screen (home, practice, chat, lessons, review, progress, settings). The feature's components, hooks and tests live together.
- `src/features/voice/`: microphone recording (`useRecorder`), sentence splitting for streamed speech (`sentences.ts`, pure and tested) and the `VoicePlayer` that voices replies through `/api/speech/synthesis` (browser voices as fallback).
- `src/components/`: shared UI only (layout, banners, loading and error states).
- `src/lib/`: small framework-light helpers (`useAsync`, formatting, contexts, learner `preferences` in localStorage).
- Tests sit next to the file they test: `*.test.ts(x)`.

## UI rules

- All UI text is **Brazilian Portuguese**. Content in the target language (messages, examples) gets `lang="en"`.
- The app is **dark only**. Use the colour tokens in `src/styles.css` (`--accent`, `--surface`…), never hard-coded colours; re-theming means changing the accent tokens.
- Icons come from `lucide-react` (decorative ones get `aria-hidden`). The font is Inter, bundled with `@fontsource-variable/inter` (no requests to font CDNs: the app works offline).
- Shell: a left icon rail (bottom tab bar under 760px). Page titles use `components/PageHeader`.
- Accessibility: every input has a label, buttons are `<button>`, status changes use `role="status"`/`aria-live`, and `:focus-visible` styling stays.
- Layouts must work at phone width (≤ 760px breakpoint).
