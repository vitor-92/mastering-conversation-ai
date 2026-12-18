from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from conversa.adapters.content_fs import FileContentStore
from conversa.adapters.sqlite_repo import SqliteRepository
from conversa.config import REPO_ROOT

CONTENT_ROOT = REPO_ROOT / "content" / "en" / "pt-BR"


@pytest.fixture(scope="session")
def content() -> FileContentStore:
    return FileContentStore(CONTENT_ROOT)


@pytest.fixture
def repo(tmp_path: Path) -> Iterator[SqliteRepository]:
    r = SqliteRepository(tmp_path / "test.db")
    yield r
    r.close()
