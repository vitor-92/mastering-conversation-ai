"""PreToolUse hook: ask for human confirmation before an eval dataset changes.

Eval datasets are ground truth for agent quality. An agent iterating on a
prompt has an incentive to "fix" a failing case by editing its expectation;
this guard turns that silent failure mode into an explicit human decision.
Adding new cases is still allowed, but the human sees every change.
"""

from __future__ import annotations

import json
import sys
from pathlib import PurePath

GUARDED = ("backend", "evals", "datasets")


def main() -> None:
    payload = json.load(sys.stdin)
    file_path = payload.get("tool_input", {}).get("file_path", "")
    parts = PurePath(file_path.replace("\\", "/")).parts
    guarded = any(parts[i : i + len(GUARDED)] == GUARDED for i in range(len(parts)))
    if not guarded:
        return
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "ask",
                    "permissionDecisionReason": (
                        "Eval datasets are ground truth. Adding cases is fine; changing an "
                        "existing `expect` to make a prompt pass is not. Confirm this edit "
                        "only adds cases or fixes a label that is genuinely wrong."
                    ),
                }
            }
        )
    )


if __name__ == "__main__":
    main()
    sys.exit(0)
