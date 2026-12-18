# 0001. Record architecture decisions

- Status: accepted
- Date: 2026-12-17

## Context

This is an open-source project that humans and AI coding agents will both work on. Neither can ask the original author why something is the way it is. Without a record, decisions get relitigated, or quietly reversed by someone "cleaning up".

## Decision

We will keep lightweight Architecture Decision Records in `docs/adr/`, numbered, in the Nygard format (context, decision, consequences, alternatives). The `write-adr` skill describes when one is needed and how to write it. ADRs are never deleted; a reversed decision is marked `superseded by NNNN`.

## Consequences

- Onboarding, for people and agents, starts from the reasons, not just the code.
- The `architecture-reviewer` subagent can check a change against recorded decisions.
- Small cost per decision. Mitigated by keeping ADRs under ~60 lines and skipping them for local refactors.

## Alternatives considered

- **Design docs in a wiki**: drift away from the code and are invisible to agents working in the repo.
- **Comments only**: explain *what* locally, but not cross-cutting *why*.
