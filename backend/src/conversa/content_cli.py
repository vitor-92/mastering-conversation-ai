"""``conversa-content``: validate and inspect learning content.

uv run conversa-content validate          # all language pairs
uv run conversa-content stats
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from conversa.adapters.content_fs import ContentError, FileContentStore
from conversa.config import Settings


def _pairs(content_dir: Path) -> list[Path]:
    return sorted(p.parent for p in content_dir.glob("*/*/pair.yaml"))


def validate(content_dir: Path) -> int:
    pairs = _pairs(content_dir)
    if not pairs:
        print(f"no language pairs found under {content_dir}", file=sys.stderr)
        return 1
    failed = False
    for root in pairs:
        label = "/".join(root.parts[-2:])
        try:
            store = FileContentStore(root)
        except ContentError as exc:
            failed = True
            print(f"FAIL {label}")
            for problem in exc.problems:
                print(f"  - {problem}")
            continue
        missing = [c.id for c in store.taxonomy.categories if c.lesson is None]
        print(
            f"ok   {label}: {len(store.scenarios())} scenarios, {len(store.lessons())} lessons, "
            f"{len(store.taxonomy.categories)} error categories"
            + (f" ({len(missing)} without lesson)" if missing else "")
        )
    return 1 if failed else 0


def stats(content_dir: Path) -> int:
    for root in _pairs(content_dir):
        store = FileContentStore(root)
        print("/".join(root.parts[-2:]))
        for kind, items in (("scenarios", store.scenarios()), ("lessons", store.lessons())):
            by_level = Counter(i.level.value for i in items)
            print(f"  {kind:10} " + "  ".join(f"{k}:{v}" for k, v in sorted(by_level.items())))
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="conversa-content")
    parser.add_argument("command", choices=["validate", "stats"])
    parser.add_argument("--content-dir", type=Path, default=Settings().content_dir)
    args = parser.parse_args(argv)
    handler = validate if args.command == "validate" else stats
    sys.exit(handler(args.content_dir))


if __name__ == "__main__":
    main()
