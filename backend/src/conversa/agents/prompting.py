"""Versioned prompt templates stored as Markdown files next to the agents.

Prompts are code: they live in git, carry a version in their front matter and
that version is logged with every call and recorded in eval reports, so a
regression can always be traced to the prompt change that caused it.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from importlib import resources
from string import Template

import yaml


@dataclass(frozen=True, slots=True)
class PromptTemplate:
    id: str
    version: int
    description: str
    template: str

    @property
    def ref(self) -> str:
        """Stable identifier for logs and eval reports, e.g. ``tutor@v1``."""
        return f"{self.id}@v{self.version}"

    def render(self, **variables: str) -> str:
        # ``substitute`` (not ``safe_substitute``) fails loudly on a missing
        # variable instead of shipping a literal ``$name`` to the model.
        return Template(self.template).substitute(**variables).strip()


def parse_prompt(text: str) -> PromptTemplate:
    if not text.startswith("---"):
        raise ValueError("prompt file must start with YAML front matter")
    _, front, body = text.split("---", 2)
    meta = yaml.safe_load(front)
    return PromptTemplate(
        id=str(meta["id"]),
        version=int(meta["version"]),
        description=str(meta.get("description", "")),
        template=body.strip("\n"),
    )


@cache
def load_prompt(name: str) -> PromptTemplate:
    text = resources.files("conversa.agents").joinpath("prompts", f"{name}.md").read_text("utf-8")
    prompt = parse_prompt(text)
    if prompt.id != name:
        raise ValueError(f"prompt file {name}.md declares id {prompt.id!r}")
    return prompt
