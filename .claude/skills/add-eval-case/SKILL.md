---
name: add-eval-case
description: Add test cases to the agent eval datasets in backend/evals/datasets/ (corrector.yaml, tutor.yaml). Use when a user reports a wrong correction or odd tutor reply, when adding an error category or scenario, or when a bug in agent behaviour is fixed. Every behaviour bug should leave a regression case behind.
---

# Add an eval case

Evals are the regression tests for agent behaviour. A bug report about the tutor or the corrector is not fixed until a case that reproduces it exists.

## Corrector cases (`backend/evals/datasets/corrector.yaml`)

```yaml
- id: kebab-case-unique
  context: What the other person said just before (optional, but use it when the answer depends on it).
  text: The learner's message, exactly as a learner would type it.
  level: A2                      # optional, default A2
  expect:
    has_error: true
    categories: [present-perfect]  # ANY of these counts as correct; list more than one only if truly ambiguous
    fixed: "have lived"            # substring that must be in corrected_text (case/punctuation-insensitive)
```

For a clean sentence, use `expect: {has_error: false}` and nothing else.

Rules:
- Use real learner language: chat-style, lowercase allowed, one mistake per case where possible, so a failure points to one cause.
- Keep the dataset balanced. For every 2-3 error cases, add one clean sentence that is close to the boundary (correct but "looks" like a typical mistake, e.g. "I've been living here since 2019"). False positives are the costliest failure.
- `fixed` must be the **minimal** fragment that proves the fix. Do not require exact wording that has several correct alternatives.
- Category ids must exist in `error-taxonomy.yaml` (`uv run conversa-content validate` does not check datasets, so double-check by hand).

## Tutor cases (`backend/evals/datasets/tutor.yaml`)

```yaml
- id: scenario-situation
  scenario: coffee-shop          # existing scenario id
  history:                       # messages AFTER the scenario's opening line; must end with a user turn
    - {role: user, content: ...}
```

Tutor checks are deterministic (`tutor_checks` in `conversa/evals/runner.py`): English only, at most 4 sentences, asks a question, does not correct grammar, stays in character. If a new failure mode needs a new check, add the check function plus a unit test in `tests/unit/test_eval_checks.py`.

## After adding

```bash
cd backend
uv run conversa-evals corrector --demo   # harness sanity check: the case parses and runs
uv run conversa-evals corrector          # real model: record whether it passes today
```

It is fine, and useful, to add a case that fails today. Say so in the commit message, so the next prompt iteration has a target.
