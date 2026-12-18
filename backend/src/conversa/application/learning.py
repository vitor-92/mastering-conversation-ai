"""Review (spaced repetition) and progress use cases."""

from __future__ import annotations

from dataclasses import dataclass

from conversa.application.conversation import Clock, utcnow
from conversa.domain.srs import Grade, ReviewCard, schedule
from conversa.ports import ContentStore, Repository


class ReviewService:
    def __init__(self, repo: Repository, clock: Clock = utcnow) -> None:
        self._repo = repo
        self._clock = clock

    def due(self, limit: int = 20) -> list[ReviewCard]:
        return self._repo.due_cards(self._clock(), limit)

    def grade(self, card_id: str, grade: Grade) -> ReviewCard:
        card = schedule(self._repo.get_card(card_id), grade, self._clock())
        self._repo.update_card(card)
        return card


@dataclass(frozen=True, slots=True)
class CategoryProgress:
    category: str
    name: str
    count: int
    lesson_id: str | None


@dataclass(frozen=True, slots=True)
class Progress:
    sessions: int
    messages_sent: int
    messages_analysed: int
    messages_correct: int
    cards_total: int
    cards_due: int
    errors_by_category: list[CategoryProgress]


class ProgressService:
    def __init__(self, repo: Repository, content: ContentStore, clock: Clock = utcnow) -> None:
        self._repo = repo
        self._content = content
        self._clock = clock

    def overview(self) -> Progress:
        taxonomy = self._content.taxonomy
        errors = []
        for row in self._repo.error_counts():
            category = taxonomy.get(row.category)
            errors.append(
                CategoryProgress(
                    category=row.category,
                    name=category.name if category else row.category,
                    count=row.count,
                    lesson_id=category.lesson if category else None,
                )
            )
        analysed, correct = self._repo.count_corrections()
        return Progress(
            sessions=self._repo.count_sessions(),
            messages_sent=self._repo.count_user_messages(),
            messages_analysed=analysed,
            messages_correct=correct,
            cards_total=self._repo.count_cards(),
            cards_due=self._repo.count_due_cards(self._clock()),
            errors_by_category=errors,
        )
