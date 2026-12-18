"""The tutor: an in-character conversation partner that streams its reply."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import Literal

from conversa.agents.prompting import PromptTemplate, load_prompt
from conversa.domain.content import CEFRLevel, LanguagePair, Scenario
from conversa.domain.conversation import Message, Role
from conversa.ports import ChatMessage, ChatModel

LEVEL_GUIDANCE: dict[CEFRLevel, str] = {
    CEFRLevel.A1: (
        "Use very simple, common words and short sentences in the present tense. "
        "Speak slowly and ask one simple question at a time."
    ),
    CEFRLevel.A2: (
        "Use simple everyday vocabulary, present and past tenses, and short sentences. "
        "Ask one question at a time."
    ),
    CEFRLevel.B1: (
        "Use natural everyday English with common phrasal verbs. "
        "You can ask follow-up questions about opinions and experiences."
    ),
    CEFRLevel.B2: "Speak naturally, including idioms that are common in daily life.",
    CEFRLevel.C1: "Speak as you would with a fluent speaker, at natural speed and register.",
}


class TutorAgent:
    """Builds the tutor's context window and streams its reply.

    Context strategy: system prompt (scenario + level + rules) followed by the
    last ``history_window`` messages. Local models have small context windows
    and slow prompt processing, so a bounded window keeps latency flat as the
    conversation grows.
    """

    def __init__(
        self,
        model: ChatModel,
        pair: LanguagePair,
        *,
        history_window: int = 12,
        temperature: float = 0.8,
        max_tokens: int = 200,
        prompt: PromptTemplate | None = None,
    ) -> None:
        self._model = model
        self._pair = pair
        self._history_window = history_window
        self._temperature = temperature
        self._max_tokens = max_tokens
        self.prompt = prompt or load_prompt("tutor")

    @property
    def model_name(self) -> str:
        return self._model.model_name

    def build_messages(
        self, scenario: Scenario, level: CEFRLevel, history: Sequence[Message]
    ) -> list[ChatMessage]:
        window = list(history)[-self._history_window :]

        # Many chat templates (Gemma, Mistral) require the turns after the
        # system prompt to start with "user" and to alternate strictly. The
        # tutor speaks first, so its opening line moves into the system prompt.
        leading_assistant: list[str] = []
        while window and window[0].role is Role.ASSISTANT:
            leading_assistant.append(window.pop(0).content)

        opening_note = ""
        if leading_assistant:
            said = " ".join(leading_assistant)
            opening_note = f'\nYou started the conversation by saying: "{said}"'

        system = self.prompt.render(
            ai_role=scenario.ai_role,
            setting=scenario.setting,
            target_language=self._pair.target_language.name,
            native_language=self._pair.native_language.name,
            level=level.value,
            level_guidance=LEVEL_GUIDANCE[level],
            learner_goal=scenario.learner_goal,
            vocabulary=", ".join(f'"{v.term}"' for v in scenario.vocabulary) or "(none)",
            opening_note=opening_note,
        )
        return [ChatMessage("system", system), *_alternate(window)]

    def reply(
        self, scenario: Scenario, level: CEFRLevel, history: Sequence[Message]
    ) -> AsyncIterator[str]:
        return self._model.stream(
            self.build_messages(scenario, level, history),
            temperature=self._temperature,
            max_tokens=self._max_tokens,
        )


def _alternate(messages: Sequence[Message]) -> list[ChatMessage]:
    """Merge consecutive same-role messages so roles strictly alternate.

    This happens when a tutor reply failed (model offline) and the learner
    sent another message: two user turns in a row.
    """
    merged: list[ChatMessage] = []
    for m in messages:
        role: Literal["user", "assistant"] = "user" if m.role is Role.USER else "assistant"
        if merged and merged[-1].role == role:
            merged[-1] = ChatMessage(role, f"{merged[-1].content}\n{m.content}")
        else:
            merged.append(ChatMessage(role, m.content))
    return merged
