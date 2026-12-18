"""Learning content: scenarios, lessons and the error taxonomy.

These models are the schema for the files under ``content/<target>/<native>/``.
The same models validate content in CI and are served by the API, so a content
file that loads here is guaranteed to render in the frontend.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

_KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _check_kebab(value: str) -> str:
    if not _KEBAB.match(value):
        raise ValueError(f"id must be kebab-case, got {value!r}")
    return value


KebabId = Annotated[str, AfterValidator(_check_kebab)]


class CEFRLevel(StrEnum):
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"


class _Strict(BaseModel):
    # Defaults are always serialised, so they are "required" in response schemas
    # (the generated TypeScript types then need no `?? []`).
    model_config = ConfigDict(
        extra="forbid", frozen=True, json_schema_serialization_defaults_required=True
    )


class Language(_Strict):
    code: str
    name: str


class LanguagePair(_Strict):
    target_language: Language
    native_language: Language


class ErrorExample(_Strict):
    wrong: str
    right: str


class ErrorCategory(_Strict):
    id: KebabId
    name: str
    description: str
    lesson: str | None = None
    examples: list[ErrorExample] = Field(default_factory=list)


class ErrorTaxonomy(_Strict):
    categories: list[ErrorCategory]

    @field_validator("categories")
    @classmethod
    def _unique_ids(cls, value: list[ErrorCategory]) -> list[ErrorCategory]:
        ids = [c.id for c in value]
        dupes = {i for i in ids if ids.count(i) > 1}
        if dupes:
            raise ValueError(f"duplicate category ids: {sorted(dupes)}")
        if "other" not in ids:
            raise ValueError("taxonomy must define an 'other' fallback category")
        return value

    @property
    def ids(self) -> list[str]:
        return [c.id for c in self.categories]

    def get(self, category_id: str) -> ErrorCategory | None:
        return next((c for c in self.categories if c.id == category_id), None)


class VocabItem(_Strict):
    term: str
    translation: str


class Scenario(_Strict):
    """A role-play situation. ``ai_role``/``setting`` are written in the target
    language because they go straight into the tutor prompt; ``title``,
    ``description`` and ``learner_goal`` are in the learner's native language."""

    id: KebabId
    title: str
    level: CEFRLevel
    description: str
    learner_goal: str
    ai_role: str
    setting: str
    opening_line: str
    vocabulary: list[VocabItem] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class LessonMeta(_Strict):
    id: KebabId
    title: str
    level: CEFRLevel
    categories: list[str] = Field(default_factory=list)
    summary: str


class Lesson(LessonMeta):
    body: str
