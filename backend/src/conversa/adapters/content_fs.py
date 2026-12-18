"""Loads learning content from ``content/<target>/<native>/`` on disk."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

from conversa.domain.content import (
    ErrorTaxonomy,
    LanguagePair,
    Lesson,
    LessonMeta,
    Scenario,
)
from conversa.ports import ContentNotFoundError

LEVEL_ORDER = ["A1", "A2", "B1", "B2", "C1"]


class ContentError(ValueError):
    """One or more content files are invalid."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass
class FileContentStore:
    """Reads and validates everything once at startup; serves from memory."""

    root: Path
    pair: LanguagePair = field(init=False)
    taxonomy: ErrorTaxonomy = field(init=False)
    _scenarios: dict[str, Scenario] = field(init=False, default_factory=dict)
    _lessons: dict[str, Lesson] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        problems: list[str] = []
        self.pair = _load(self.root / "pair.yaml", LanguagePair, problems) or _placeholder_pair()
        self.taxonomy = _load(
            self.root / "error-taxonomy.yaml", ErrorTaxonomy, problems
        ) or ErrorTaxonomy.model_construct(categories=[])

        for path in sorted((self.root / "scenarios").glob("*.yaml")):
            scenario = _load(path, Scenario, problems)
            if scenario:
                _check_id(path, scenario.id, problems)
                self._scenarios[scenario.id] = scenario

        for path in sorted((self.root / "lessons").glob("*.md")):
            lesson = _load_lesson(path, problems)
            if lesson:
                _check_id(path, lesson.id, problems)
                self._lessons[lesson.id] = lesson

        problems += self._cross_references()
        if problems:
            raise ContentError(problems)

    def _cross_references(self) -> list[str]:
        problems = []
        category_ids = set(self.taxonomy.ids)
        for c in self.taxonomy.categories:
            if c.lesson and c.lesson not in self._lessons:
                problems.append(
                    f"error-taxonomy.yaml: category '{c.id}' -> unknown lesson '{c.lesson}'"
                )
        for lesson in self._lessons.values():
            for cid in lesson.categories:
                if cid not in category_ids:
                    problems.append(f"lessons/{lesson.id}.md: unknown category '{cid}'")
        if not self._scenarios:
            problems.append("scenarios/: no scenarios found")
        return problems

    # --- ContentStore port -------------------------------------------------------

    def scenarios(self) -> list[Scenario]:
        return sorted(self._scenarios.values(), key=lambda s: (LEVEL_ORDER.index(s.level), s.id))

    def scenario(self, scenario_id: str) -> Scenario:
        try:
            return self._scenarios[scenario_id]
        except KeyError:
            raise ContentNotFoundError(f"scenario '{scenario_id}' not found") from None

    def lessons(self) -> list[LessonMeta]:
        metas = [
            LessonMeta(**lesson.model_dump(exclude={"body"})) for lesson in self._lessons.values()
        ]
        return sorted(metas, key=lambda m: (LEVEL_ORDER.index(m.level), m.title))

    def lesson(self, lesson_id: str) -> Lesson:
        try:
            return self._lessons[lesson_id]
        except KeyError:
            raise ContentNotFoundError(f"lesson '{lesson_id}' not found") from None


def _load[T: BaseModel](path: Path, model: type[T], problems: list[str]) -> T | None:
    try:
        data: Any = yaml.safe_load(path.read_text("utf-8"))
        return model.model_validate(data)
    except FileNotFoundError:
        problems.append(f"{path.name}: file not found")
    except yaml.YAMLError as exc:
        problems.append(f"{path.name}: invalid YAML: {exc}")
    except ValidationError as exc:
        problems += [
            f"{path.name}: {'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()
        ]
    return None


def _load_lesson(path: Path, problems: list[str]) -> Lesson | None:
    text = path.read_text("utf-8")
    if not text.startswith("---"):
        problems.append(f"lessons/{path.name}: missing YAML front matter")
        return None
    try:
        _, front, body = text.split("---", 2)
        meta = yaml.safe_load(front)
        return Lesson.model_validate({**meta, "body": body.strip()})
    except (ValueError, yaml.YAMLError) as exc:
        problems.append(f"lessons/{path.name}: {exc}")
    return None


def _check_id(path: Path, item_id: str, problems: list[str]) -> None:
    if path.stem != item_id:
        problems.append(f"{path.parent.name}/{path.name}: id '{item_id}' must match file name")


def _placeholder_pair() -> LanguagePair:
    return LanguagePair.model_validate(
        {
            "target_language": {"code": "?", "name": "?"},
            "native_language": {"code": "?", "name": "?"},
        }
    )
