"""The corrector: schema-constrained feedback on one learner message.

It runs as a separate call from the tutor on purpose (see ADR 0003): asking a
3-4B model to stay in character *and* emit structured corrections in the same
reply degrades both. Splitting them gives each call one job, its own prompt,
its own temperature and lets each be evaluated independently.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field

from conversa.agents.prompting import PromptTemplate, load_prompt
from conversa.agents.structured import complete_structured
from conversa.domain.content import CEFRLevel, ErrorTaxonomy, LanguagePair
from conversa.domain.conversation import Correction, Issue
from conversa.ports import ChatMessage, ChatModel

log = logging.getLogger(__name__)

SCHEMA_TITLE = "CorrectorOutput"
MIN_WORDS_TO_CHECK = 3


class IssueOutput(BaseModel):
    category: str
    original: str
    corrected: str
    explanation: str


class CorrectorOutput(BaseModel):
    is_correct: bool
    corrected_text: str
    issues: list[IssueOutput] = Field(default_factory=list)
    tip: str | None = None


@dataclass(frozen=True, slots=True)
class CorrectorResult:
    correction: Correction
    skipped: bool
    attempts: int
    latency_ms: int
    prompt_ref: str


def output_schema(category_ids: list[str]) -> dict[str, Any]:
    """JSON schema sent to the backend for constrained decoding.

    Written by hand (not ``model_json_schema()``) so it is flat, with no
    ``$ref``/``$defs``: grammar converters in local backends handle that best.
    ``category`` is an enum built from the taxonomy, so the model cannot invent
    categories.
    """
    return {
        "title": SCHEMA_TITLE,
        "type": "object",
        "properties": {
            "is_correct": {"type": "boolean"},
            "corrected_text": {"type": "string"},
            "issues": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "category": {"type": "string", "enum": category_ids},
                        "original": {"type": "string"},
                        "corrected": {"type": "string"},
                        "explanation": {"type": "string"},
                    },
                    "required": ["category", "original", "corrected", "explanation"],
                },
            },
            "tip": {"type": ["string", "null"]},
        },
        "required": ["is_correct", "corrected_text", "issues", "tip"],
    }


class CorrectorAgent:
    def __init__(
        self,
        model: ChatModel,
        pair: LanguagePair,
        taxonomy: ErrorTaxonomy,
        *,
        prompt: PromptTemplate | None = None,
        few_shot: bool = True,
    ) -> None:
        self._model = model
        self._pair = pair
        self._taxonomy = taxonomy
        self._few_shot = few_shot
        self.prompt = prompt or load_prompt("corrector")
        self._schema = output_schema(taxonomy.ids)

    @property
    def model_name(self) -> str:
        return self._model.model_name

    def build_messages(self, text: str, level: CEFRLevel, context: str | None) -> list[ChatMessage]:
        categories = "\n".join(f"- {c.id}: {c.description}" for c in self._taxonomy.categories)
        system = self.prompt.render(
            target_language=self._pair.target_language.name,
            native_language=self._pair.native_language.name,
            level=level.value,
            categories=categories,
        )
        messages = [ChatMessage("system", system)]
        if self._few_shot:
            messages += self._examples()
        messages.append(ChatMessage("user", format_input(text, context)))
        return messages

    async def correct(
        self, message_id: str, text: str, level: CEFRLevel, context: str | None = None
    ) -> CorrectorResult:
        if len(text.split()) < MIN_WORDS_TO_CHECK:
            # "Yes!", "Two, please" - nothing worth a model call. Saves ~1s per turn.
            return CorrectorResult(
                correction=Correction(message_id=message_id, is_correct=True, corrected_text=text),
                skipped=True,
                attempts=0,
                latency_ms=0,
                prompt_ref=self.prompt.ref,
            )

        result = await complete_structured(
            self._model,
            self.build_messages(text, level, context),
            CorrectorOutput,
            self._schema,
        )
        correction = self._reconcile(message_id, text, result.value)
        log.info(
            "corrector prompt=%s model=%s issues=%d attempts=%d latency_ms=%d",
            self.prompt.ref,
            self.model_name,
            len(correction.issues),
            result.attempts,
            result.latency_ms,
        )
        return CorrectorResult(
            correction=correction,
            skipped=False,
            attempts=result.attempts,
            latency_ms=result.latency_ms,
            prompt_ref=self.prompt.ref,
        )

    def _reconcile(self, message_id: str, text: str, out: CorrectorOutput) -> Correction:
        """Make the model's answer internally consistent.

        Small models often say ``is_correct: true`` while listing issues, flag
        punctuation-only changes, or return a category outside the enum when
        the backend ignores the schema. Code fixes what code can check.
        """
        issues: list[Issue] = []
        for item in out.issues:
            if normalize(item.original) == normalize(item.corrected):
                continue  # capitalization / punctuation only
            category = item.category if self._taxonomy.get(item.category) else "other"
            issues.append(
                Issue(
                    category=category,
                    original=item.original.strip(),
                    corrected=item.corrected.strip(),
                    explanation=item.explanation.strip(),
                )
            )
        if not issues:
            return Correction(
                message_id=message_id, is_correct=True, corrected_text=text, tip=out.tip
            )
        return Correction(
            message_id=message_id,
            is_correct=False,
            corrected_text=out.corrected_text.strip() or text,
            issues=issues,
            tip=out.tip,
        )

    def _examples(self) -> list[ChatMessage]:
        """Few-shot pairs generated from the taxonomy's own examples, so the
        examples always match the current category ids."""
        shots: list[ChatMessage] = []
        picked = [c for c in self._taxonomy.categories if c.examples and c.lesson][:2]
        for category in picked:
            ex = category.examples[0]
            answer = CorrectorOutput(
                is_correct=False,
                corrected_text=ex.right,
                issues=[
                    IssueOutput(
                        category=category.id,
                        original=ex.wrong,
                        corrected=ex.right,
                        explanation=category.description,
                    )
                ],
                tip=None,
            )
            shots += [
                ChatMessage("user", format_input(ex.wrong, None)),
                ChatMessage("assistant", answer.model_dump_json()),
            ]
        correct = "I usually work from home on Fridays."
        shots += [
            ChatMessage("user", format_input(correct, None)),
            ChatMessage(
                "assistant",
                CorrectorOutput(is_correct=True, corrected_text=correct).model_dump_json(),
            ),
        ]
        return shots


def format_input(text: str, context: str | None) -> str:
    previous = context or "(the learner starts the conversation)"
    return f"Previous message from the other person: {previous}\nLearner message: <<<{text}>>>"


_NON_WORD = re.compile(r"[^\w\s']")


def normalize(text: str) -> str:
    return " ".join(_NON_WORD.sub(" ", text.lower()).split())
