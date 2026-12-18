---
name: add-error-category
description: Add, rename, split or remove a category in error-taxonomy.yaml. Use when learners keep making a mistake the corrector files under "other", or when the user asks to track a new kind of error. The taxonomy is a cross-cutting contract, so this skill lists every place that must change together.
---

# Change the error taxonomy

`content/<target>/<native>/error-taxonomy.yaml` is a contract between four parts of the system. A change is only done when all four agree.

| Consumer | How it uses the taxonomy | What to do |
|---|---|---|
| Corrector agent | ids become the JSON-schema `enum` for `issues[].category`; descriptions are listed in the prompt; the first two categories with a lesson become few-shot examples | nothing in code: it is generated. But **re-run evals**, because the prompt changed |
| Lessons | `lesson:` links a category to theory; lessons list `categories:` back | create or update the lesson (skill: `author-lesson`) |
| Progress & review | errors are counted per category id in SQLite (`correction_issues.category`) | renaming an id orphans history. Prefer adding a new id over renaming |
| Eval dataset | `backend/evals/datasets/corrector.yaml` expects category ids | add 2+ cases for the new category; update ids on rename |

## Steps

1. **Check the need with data.** Run `uv run conversa-evals corrector` and look at the report in `backend/evals/reports/`. Find what is being misfiled or missed. A new category must be distinct enough that a 4B model can tell it apart from the existing ones from a one-line description.
2. Add the category:
   - `id` kebab-case; `name` short, in the native language; `description` one line in the native language (the model reads it).
   - At least one `examples` entry with a real, typical `wrong` sentence and its `right` version.
   - Keep `other` last: it is the fallback the code maps unknown categories to.
3. Write or link the lesson (`author-lesson` skill).
4. Add eval cases (`add-eval-case` skill): at least two error cases for the new category, plus one clean sentence near the boundary.
5. Validate and measure:
   ```bash
   cd backend
   uv run conversa-content validate
   uv run pytest -q
   uv run conversa-evals corrector --compare evals/reports/<last-report>.json
   ```
   The overall `score` must not drop. If `category_recall` drops for neighbouring categories, the descriptions overlap: sharpen them.
6. Mention the change in the PR description with the before/after metrics.

## Removing or renaming

Removing an id breaks nothing at runtime (the corrector maps unknown ids to `other`), but old progress data keeps the old id. When renaming, add a SQL migration in `backend/src/conversa/adapters/migrations/` that updates `correction_issues.category`, and write an ADR if the reason is not obvious.
