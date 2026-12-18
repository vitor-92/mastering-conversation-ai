"""``conversa-openapi``: print the OpenAPI document (the API contract).

The frontend generates its TypeScript types from this file, and CI fails if
the committed copy drifts from what the backend actually serves.

    uv run conversa-openapi > ../frontend/src/api/openapi.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from conversa.adapters.llm_fake import DemoChatModel
from conversa.adapters.sqlite_repo import SqliteRepository
from conversa.api.container import build_container
from conversa.config import Settings
from conversa.main import create_app


def main() -> None:
    settings = Settings(database_path=Path(":memory:"), frontend_dist=Path("__none__"))
    container = build_container(
        settings, chat_model=DemoChatModel(), repo=SqliteRepository(":memory:")
    )
    schema = create_app(settings, container).openapi()
    sys.stdout.write(json.dumps(schema, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
