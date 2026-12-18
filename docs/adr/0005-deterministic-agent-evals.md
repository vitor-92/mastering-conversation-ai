# 0005. Deterministic agent evals instead of LLM-as-judge

- Status: accepted
- Date: 2026-12-17

## Context

Prompt and model changes need to be measured, or every change is a guess. A common approach is LLM-as-judge: another model grades the output. Here the only model available to most contributors is the same small local model under test. A 4B judge grading its own family's output is unreliable and correlated with the failures we want to catch.

## Decision

We will evaluate agents with versioned datasets and **deterministic** checks:

- **Corrector**: labelled cases (`has_error`, acceptable `categories`, a required `fixed` substring). Metrics: detection accuracy, category recall, fix rate, false-positive rate, latency.
- **Tutor**: rule-based behavioural checks (English only, length, asks a question, does not correct, stays in character).

Reports record prompt version and model, and runs can be compared (`--compare`). Quality evals run locally against a real model. CI runs the harness against the demo model, to keep the pipeline itself working.

## Consequences

- Reproducible and free to run; a failure points to a specific check.
- Subtle quality (warmth, naturalness of the explanation) is not measured. Covered by human review and the `pedagogy-reviewer` subagent for now.
- Labels can be gamed by editing expectations. Mitigated by a PreToolUse hook that requires human confirmation for dataset edits, and by separating the `eval-analyst` and `prompt-engineer` roles.

## Alternatives considered

- **LLM-as-judge with the local model**: unreliable at 4B.
- **LLM-as-judge with a hosted frontier model**: good quality, but breaks local-first and makes evals cost money. Could be added later as an optional, opt-in judge for the subjective dimensions.
- **Manual review only**: does not scale, and is not comparable across runs.
