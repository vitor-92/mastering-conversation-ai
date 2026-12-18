"""PostToolUse hook: format the file Claude just wrote or edited.

Python under backend/ -> ruff format + ruff check --fix (imports)
TS/TSX/CSS/JSON under frontend/ -> prettier

Never blocks: formatting is a convenience, CI is the gate. Stdlib only, so it
runs with any Python 3 on any OS.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

PRETTIER_SUFFIXES = {".ts", ".tsx", ".css", ".json", ".html", ".md"}


def uv_cmd() -> list[str]:
    return ["uv"] if shutil.which("uv") else [sys.executable, "-m", "uv"]


def main() -> None:
    payload = json.load(sys.stdin)
    file_path = payload.get("tool_input", {}).get("file_path")
    if not file_path:
        return
    root = Path(payload.get("cwd") or ".").resolve()
    while not (root / ".git").exists() and root != root.parent:
        root = root.parent
    path = Path(file_path).resolve()
    try:
        rel = path.relative_to(root)
    except ValueError:
        return  # outside the repo

    if rel.parts[0] == "backend" and path.suffix == ".py":
        backend = root / "backend"
        run([*uv_cmd(), "run", "--project", str(backend), "ruff", "format", str(path)], backend)
        run(
            [*uv_cmd(), "run", "--project", str(backend), "ruff", "check", "--fix",
             "--select", "I", str(path)],
            backend,
        )
    elif (
        rel.parts[0] == "frontend"
        and path.suffix in PRETTIER_SUFFIXES
        and "src" in rel.parts
        and (root / "frontend" / "node_modules" / ".bin").exists()
        and path.name not in {"schema.d.ts", "openapi.json"}
    ):
        npx = shutil.which("npx") or "npx"
        run([npx, "--no-install", "prettier", "--write", str(path)], root / "frontend")


def run(cmd: list[str], cwd: Path) -> None:
    try:
        subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception:  # a formatting hook must never break the session
        pass
    sys.exit(0)
