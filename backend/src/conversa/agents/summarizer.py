"""The summarizer: end-of-session feedback in the learner's native language."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel, Field

from conversa.agents.prompting import PromptTemplate, load_prompt
from conversa.agents.structured import complete_structured
from conversa.domain.content import CEFRLevel, ErrorTaxonomy, LanguagePair, Scenario
from conversa.domain.conversation import Correction, Message, Role, SessionSummary
from conversa.ports import ChatMessage, ChatModel

SCHEMA_TITLE = "SummaryOutput"
MAX_RECOMMENDED_LESSONS = 3

SUMMARY_SCHEMA: dict[str, Any] = {
    "title": SCHEMA_TITLE,
    "type": "object",
    "properties": {
        "overview": {"type": "string"},
        "strengths": {"type": "array", "items": {"type": "string"}},
        "focus_areas": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["overview", "strengths", "focus_areas"],
}


class SummaryOutput(BaseModel):
    overview: str
    strengths: list[str] = Field(default_factory=list)
    focus_areas: list[str] = Field(default_factory=list)


class SummarizerAgent:
    def __init__(
        self,
        model: ChatModel,
        pair: LanguagePair,
        taxonomy: ErrorTaxonomy,
        *,
        prompt: PromptTemplate | None = None,
    ) -> None:
        self._model = model
        self._pair = pair
        self._taxonomy = taxonomy
        self.prompt = prompt or load_prompt("summarizer")

    def build_messages(
        self,
        scenario: Scenario,
        level: CEFRLevel,
        messages: Sequence[Message],
        corrections: Sequence[Correction],
    ) -> list[ChatMessage]:
        system = self.prompt.render(
            target_language=self._pair.target_language.name,
            native_language=self._pair.native_language.name,
            level=level.value,
            scenario_title=scenario.title,
            learner_goal=scenario.learner_goal,
        )
        transcript = "\n".join(
            f"{'Learner' if m.role is Role.USER else 'Partner'}: {m.content}" for m in messages
        )
        mistakes = (
            "\n".join(
                f"- [{i.category}] {i.original} -> {i.corrected}"
                for c in corrections
                for i in c.issues
            )
            or "(no mistakes found)"
        )
        user = f"# Transcript\n{transcript}\n\n# Mistakes found\n{mistakes}"
        return [ChatMessage("system", system), ChatMessage("user", user)]

    async def summarize(
        self,
        scenario: Scenario,
        level: CEFRLevel,
        messages: Sequence[Message],
        corrections: Sequence[Correction],
    ) -> SessionSummary:
        result = await complete_structured(
            self._model,
            self.build_messages(scenario, level, messages, corrections),
            SummaryOutput,
            SUMMARY_SCHEMA,
            temperature=0.3,
        )
        out = result.value
        return SessionSummary(
            overview=out.overview,
            strengths=out.strengths[:3],
            focus_areas=out.focus_areas[:3],
            # Computed, not generated: what code can derive exactly, the LLM
            # should not guess.
            recommended_lessons=self.recommend_lessons(corrections),
        )

    def recommend_lessons(self, corrections: Sequence[Correction]) -> list[str]:
        counts = Counter(i.category for c in corrections for i in c.issues)
        lessons: list[str] = []
        for category_id, _ in counts.most_common():
            category = self._taxonomy.get(category_id)
            if category and category.lesson and category.lesson not in lessons:
                lessons.append(category.lesson)
        return lessons[:MAX_RECOMMENDED_LESSONS]
