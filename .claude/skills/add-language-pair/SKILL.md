---
name: add-language-pair
description: Add a new target/native language combination (e.g. Spanish for Portuguese speakers, English for Spanish speakers) under content/. Use when the user wants the app to teach another language or serve learners with another native language.
---

# Add a language pair

The code is language-agnostic. A pair is a folder of content: `content/<target>/<native>/`. Agents read language names from `pair.yaml` and the error categories from the pair's own taxonomy, so adding a pair needs **no code change**. If you find you need one, stop and write an ADR first.

## What a pair needs

```
content/<target>/<native>/
├── pair.yaml               # language codes + display names
├── error-taxonomy.yaml     # mistakes typical of THIS native language learning THIS target
├── scenarios/*.yaml        # at least 3, covering A1-B1
└── lessons/*.md            # one per taxonomy category that has `lesson:`
```

## Steps

1. **Taxonomy first.** It is the heart of the pair. Errors come from the contrast between the two languages, so a Spanish speaker learning English makes different mistakes from a Brazilian (false friends differ, articles differ less). Research typical interference errors for the pair and write 10-18 categories. Always keep `other` last. Follow the `add-error-category` skill for each one.
2. `pair.yaml`: `code` uses BCP-47 (`en`, `pt-BR`, `es`); `name` is written in the learner's native language (it goes into prompts as "native language: ...").
3. Scenarios: use the `author-scenario` skill. `ai_role`, `setting`, `opening_line` are in the **target** language; `title`, `description`, `learner_goal` in the **native** language.
4. Lessons: use the `author-lesson` skill. Section headings must be translated into the native language.
5. Eval dataset: create `backend/evals/datasets/corrector.<target>-<native>.yaml` with 20+ cases (`add-eval-case` skill), and run it with `--dataset`.
6. Run it: `CONVERSA_TARGET_LANGUAGE=<target> CONVERSA_NATIVE_LANGUAGE=<native> uv run conversa`.
7. Validate: `uv run conversa-content validate` checks every pair it finds.
8. Ask the `pedagogy-reviewer` subagent to review the taxonomy and two lessons before opening the PR.

## Known limitation

The UI chrome is in Portuguese (pt-BR). A pair whose native language is not Portuguese also needs UI i18n, which is not built yet (see `docs/roadmap.md`). Flag this to the user instead of hard-coding strings.
