# 0003. Separate tutor and corrector agents, run sequentially

- Status: accepted
- Date: 2026-12-17

## Context

Each learner turn needs two things: an in-character reply that keeps the conversation going, and structured feedback on the learner's message (issues, categories, explanations in Portuguese). The target hardware is a consumer GPU with 4–8 GB of VRAM running a 3–4B quantized model. Such models handle one job per call well and two jobs badly. In a single combined prompt they break character to correct the learner, or drop the JSON format.

## Decision

We will use two agents with separate prompts and separate model calls:

- `TutorAgent`: streamed free text, temperature 0.8, instructed **not** to correct.
- `CorrectorAgent`: schema-constrained JSON, temperature 0.0, sees only the learner's message and the previous line.

They run **sequentially, tutor first**. The tutor's tokens stream to the UI immediately, and the correction arrives one to two seconds after the reply ends.

## Consequences

- Each agent has one job, one prompt, one temperature and its own eval set, so quality problems are attributable.
- The learner reads the reply while feedback is computed, so perceived latency is the tutor's time to first token.
- Two model calls per turn cost more total compute than one. Mitigated by skipping the corrector for messages under three words, and by bounded context windows.
- The agents can use different models (`CONVERSA_CORRECTOR_MODEL`), e.g. a larger model only for corrections.

## Alternatives considered

- **Single combined prompt**: fewer calls, but measurably worse on small models in both role-play and format adherence.
- **Parallel calls**: local servers usually process one request at a time (`OLLAMA_NUM_PARALLEL=1` on low VRAM), so the corrector could block the tutor and *increase* time to first token.
- **Correction before reply**: gives the tutor the corrections as context, but the learner waits for both before seeing anything.
