from pathlib import Path
from shutil import copytree

import pytest

from conversa.adapters.content_fs import ContentError, FileContentStore
from conversa.domain.content import CEFRLevel
from conversa.ports import ContentNotFoundError
from tests.conftest import CONTENT_ROOT


def test_shipped_content_is_valid(content: FileContentStore) -> None:
    assert content.scenarios()
    assert content.lessons()
    assert "other" in content.taxonomy.ids


def test_every_taxonomy_lesson_link_resolves(content: FileContentStore) -> None:
    for category in content.taxonomy.categories:
        if category.lesson:
            assert content.lesson(category.lesson).id == category.lesson


def test_scenarios_are_sorted_by_level(content: FileContentStore) -> None:
    levels = [s.level for s in content.scenarios()]
    order = list(CEFRLevel)
    assert levels == sorted(levels, key=order.index)


def test_unknown_ids_raise_not_found(content: FileContentStore) -> None:
    with pytest.raises(ContentNotFoundError):
        content.scenario("nope")
    with pytest.raises(ContentNotFoundError):
        content.lesson("nope")


@pytest.fixture
def broken_content(tmp_path: Path) -> Path:
    root = tmp_path / "en" / "pt-BR"
    copytree(CONTENT_ROOT, root)
    return root


def test_broken_cross_reference_is_reported(broken_content: Path) -> None:
    (broken_content / "lessons" / "articles.md").unlink()
    with pytest.raises(ContentError) as err:
        FileContentStore(broken_content)
    assert any("unknown lesson 'articles'" in p for p in err.value.problems)


def test_id_must_match_file_name(broken_content: Path) -> None:
    src = broken_content / "scenarios" / "coffee-shop.yaml"
    src.rename(src.with_name("cafe.yaml"))
    with pytest.raises(ContentError) as err:
        FileContentStore(broken_content)
    assert any("must match file name" in p for p in err.value.problems)


def test_schema_violations_are_reported_with_field(broken_content: Path) -> None:
    path = broken_content / "scenarios" / "coffee-shop.yaml"
    path.write_text(path.read_text("utf-8").replace("level: A1", "level: Z9"), "utf-8")
    with pytest.raises(ContentError) as err:
        FileContentStore(broken_content)
    assert any("coffee-shop.yaml: level" in p for p in err.value.problems)
