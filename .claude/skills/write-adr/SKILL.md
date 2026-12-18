---
name: write-adr
description: Record an architecture decision in docs/adr/. Use when a change introduces or replaces a dependency, a layer, a storage or protocol choice, a cross-cutting convention, or anything a future contributor would ask "why is it like this?" about. Also use when the user asks to document a decision.
---

# Write an ADR

ADRs record **why**, at the moment of deciding, in a form that survives the people who decided. Format: lightweight Michael Nygard style.

## When an ADR is needed

Yes: a new runtime dependency or service; changing a port interface; storage, protocol or framework choices; anything that trades one quality for another (latency vs VRAM, simplicity vs flexibility); reversing an earlier ADR.
No: bug fixes, refactors inside one module, content changes, prompt wording (that is what prompt versions and eval reports are for).

## Steps

1. Next number: `ls docs/adr/` and take the highest `NNNN` + 1.
2. Create `docs/adr/NNNN-short-kebab-title.md`:

```markdown
# NNNN. Title in sentence case

- Status: accepted            <!-- proposed | accepted | superseded by NNNN -->
- Date: YYYY-MM-DD

## Context
The forces at play: constraints, requirements, what hurts today. Facts, not the solution.

## Decision
"We will ...". One decision, stated plainly.

## Consequences
What becomes easier, what becomes harder, what we now have to watch. Include the downsides honestly.

## Alternatives considered
Each option in one or two lines, and why it lost.
```

3. Keep it under ~60 lines. If it is longer, it is probably two decisions.
4. If it supersedes an earlier ADR, change the old one's status to `superseded by NNNN`. Never delete an ADR.
5. Add a line to the index in `docs/adr/README.md`.
