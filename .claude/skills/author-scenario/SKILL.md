---
name: author-scenario
description: Create or revise a role-play conversation scenario in content/<target>/<native>/scenarios/. Use when the user asks for a new situation to practise (ordering food, job interview, etc.) or wants to change how the tutor behaves in an existing one.
---

# Author a scenario

A scenario is the only per-conversation input the tutor agent gets besides the history. Its fields are injected straight into `backend/src/conversa/agents/prompts/tutor.md`, so writing a scenario is prompt engineering. Write it with that in mind.

## Fields and who reads them

| Field | Language | Read by | Purpose |
|---|---|---|---|
| `id` | kebab-case, = file name | everyone | stable key, stored in sessions |
| `title`, `description`, `learner_goal` | **native** | learner (UI), summarizer | what the learner sees and is judged against |
| `level` | CEFR | tutor prompt, corrector | controls vocabulary/complexity of replies |
| `ai_role` | **target** | tutor prompt | "You are $ai_role." Must read naturally after "You are" |
| `setting` | **target** | tutor prompt | place, situation and what the AI should do |
| `opening_line` | **target** | UI + tutor (as "you started by saying") | first message, ends with a question |
| `vocabulary` | term: target, translation: native | UI sidebar + tutor prompt | expressions the tutor tries to use |
| `tags` | kebab-case | UI filters | free-form |

Template: `content/en/pt-BR/scenarios/coffee-shop.yaml`.

## Rules that make the tutor behave

- `ai_role` is a person, not a teacher: "a friendly barista at...", never "an English tutor". The tutor must not correct mistakes (a separate agent does), and a teacher persona pulls the model toward correcting.
- `setting` should say **what the AI should do**: which questions to ask, what to offer, so a 4B model has a plan. One to three sentences.
- `learner_goal` must be checkable from a transcript ("pedir uma bebida e pagar"), because the summarizer judges whether it was reached.
- `opening_line` must end with a question the learner can answer at the scenario's level.
- 3-6 vocabulary items. They must be useful for *this* situation and right for the level.
- Prefer situations Brazilian learners actually face: travel, work in international teams, interviews, daily life abroad.

## Verify

1. `cd backend && uv run conversa-content validate`
2. Add one case for the scenario to `backend/evals/datasets/tutor.yaml` (a realistic first learner message, ideally with a typical mistake) and run `uv run conversa-evals tutor`. Every check must pass for the new case. If it fails, fix the `setting`/`ai_role` wording, not the eval.
3. Try it in the app: `CONVERSA_LLM_PROVIDER=demo` is enough to check the UI; use a real model to check behaviour.
