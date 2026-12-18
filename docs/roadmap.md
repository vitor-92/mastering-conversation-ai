# Roadmap

| Milestone | Scope | Status |
|---|---|---|
| **M0 Foundation** | repo structure, CI, Docker, ADRs, agent-ready `.claude/` | ✅ done |
| **M1 Text conversation** | scenarios, streaming tutor, structured corrections in Portuguese, demo mode | ✅ done |
| **M3 Learning loop** | mistakes → SM-2 review cards, session summary, progress by category | ✅ done (basic) |
| **M4 Theory** | 14 grammar lessons A1–B1 linked to error categories | ✅ first set |
| **M5 Evals** | corrector + tutor datasets, metrics, compare reports | ✅ harness; baselines per model to publish |
| **M2 Voice** | push-to-talk → faster-whisper (CPU) → tutor → Kokoro TTS streamed per sentence ([ADR 0010](adr/0010-local-voice-in-process.md)) | ✅ done; hands-free mode (VAD) next |
| M6 Polish | demo GIF in README, onboarding (level test), UI i18n, streak/goals | planned |
| M7 Second language pair | e.g. `es/pt-BR` with its own taxonomy, zero code changes | planned |
| M8 Pronunciation | phoneme-level feedback (Whisper hides pronunciation errors by design) | research |

## Next concrete steps

1. Publish baseline eval numbers for `gemma3:4b`, `qwen3:4b` and `llama3.2:3b` in the README (`eval-analyst` subagent).
2. Voice, next steps: hands-free turn-taking (voice activity detection instead of push-to-talk), a speech eval set (learner recordings with known errors → does the transcript keep them?), and per-voice quality notes from Kokoro's grades.
3. Placement test: 10 short prompts that estimate the CEFR level and pick the first scenarios.
4. Apply the remaining findings from the first `pedagogy-reviewer` pass (the one blocker is already fixed):
   - `word-order` vs `questions-negatives`: decide which category owns missing do/does in wh-questions ("What you want?"); align taxonomy descriptions and eval labels.
   - `present-perfect`: state in the taxonomy that informal US past simple with ever/yet/just is not an error.
   - `subject-pronouns-it`: separate referential "it" from dummy "it"; add "there is/are" (from "tem/há").
   - `adjectives`, `word-order`: move A2/B1 material (one/ones, indirect questions) out of lower-level lessons.
   - `verb-to-be`: add "I am with hunger"; `prepositions-in-on-at`: exercises must not repeat example sentences; `past-simple`: consonant doubling only for stressed final syllables.
5. FSRS instead of SM-2 once there is enough review data.
