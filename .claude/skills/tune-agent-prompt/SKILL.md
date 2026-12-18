---
name: tune-agent-prompt
description: Change a runtime agent's prompt (tutor, corrector, summarizer) in backend/src/conversa/agents/prompts/ using an eval-driven loop. Use whenever the user reports bad tutor/corrector behaviour, wants to support a new model, or asks to improve feedback quality. Never edit a prompt without running this loop.
---

# Tune an agent prompt, measured

Prompts are code with no compiler. The only way to know a prompt change helped is to measure it on a fixed dataset before and after. This skill is that loop.

## Ground rules

- **The dataset is ground truth.** Never change an `expect:` in `backend/evals/datasets/*.yaml` to make a prompt pass. If a label is genuinely wrong, fix it in a **separate commit** that explains why. A PreToolUse hook asks for confirmation on every dataset edit for this reason.
- **One hypothesis per iteration.** Change one thing, measure, keep or revert.
- **Bump `version`** in the prompt's front matter for every change that is kept. The version is logged with every call and written into eval reports (`corrector@v2`).
- Prompts are written in English even for native-language output: small models follow English instructions most reliably. Output language is controlled by `$native_language`.
- Check what code already does before adding prompt text: `CorrectorAgent._reconcile` already drops punctuation-only issues and maps unknown categories to `other`. Do not spend prompt tokens on what code guarantees.

## Loop

```bash
cd backend
# 0. The model you are tuning for must be running (default: Ollama + gemma3:4b).
uv run conversa-evals corrector                       # 1. baseline -> evals/reports/<ts>-corrector-<model>.json
# 2. read the failing cases in the report; group them by cause (the eval-analyst subagent does this well)
# 3. form ONE hypothesis, edit prompts/corrector.md, bump version
uv run conversa-evals corrector --compare evals/reports/<baseline>.json   # 4. measure
uv run pytest tests/unit/test_agents.py -q            # 5. prompt still renders, ids still match
```

Keep the change only if `score` improves and `false_positive_rate` does not rise. False positives are the worst failure for a learner, because being told a correct sentence is wrong destroys trust.

## Levers, roughly in order of payoff for 3-4B models

1. **Constrained decoding.** Make sure the backend honours `json_schema` (`CONVERSA_LLM_STRUCTURED_OUTPUT`). This fixes most format failures before any wording change.
2. **Few-shot examples.** They are generated from the taxonomy in `CorrectorAgent._examples`. Better taxonomy examples give better shots. Ablate with `--no-few-shot`.
3. **Explicit negative rules** ("do NOT flag capitalization") reduce false positives.
4. **Shorter system prompts.** Small models lose instructions in long prompts. Delete before you add.
5. **Temperature.** The corrector runs at 0.0, the tutor at 0.8. Change these in the agent constructors, not in prompts.
6. **A different or larger model** for one agent only: `CONVERSA_CORRECTOR_MODEL=qwen3:8b`. Per-agent routing exists for this.

## Report

In the PR, include a before/after table of the metrics from both reports, the prompt version change (`corrector@v1 -> v2`), the model and quantization used, and one or two example cases that flipped from fail to pass.
