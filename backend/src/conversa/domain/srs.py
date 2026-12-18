"""Spaced repetition: review cards and an SM-2 style scheduler.

Every corrected learner sentence becomes a card ("fix this sentence"). The
scheduler is a pure function so it is trivial to test and to swap for FSRS later.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

MIN_EASE = 1.3
DEFAULT_EASE = 2.5
RELEARN_DELAY = timedelta(minutes=10)


class _Model(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


class Grade(StrEnum):
    """What the learner pressed after revealing the answer."""

    AGAIN = "again"
    HARD = "hard"
    GOOD = "good"
    EASY = "easy"

    @property
    def quality(self) -> int:
        """SM-2 quality score (0-5)."""
        return {"again": 1, "hard": 3, "good": 4, "easy": 5}[self.value]


class ReviewCard(_Model):
    id: str
    message_id: str
    prompt: str = Field(description="The learner's original (wrong) sentence.")
    answer: str = Field(description="The corrected sentence.")
    explanation: str
    categories: list[str]
    ease: float = DEFAULT_EASE
    interval_days: int = 0
    repetitions: int = 0
    due_at: datetime
    created_at: datetime


def schedule(card: ReviewCard, grade: Grade, now: datetime) -> ReviewCard:
    """Return a new card with its next review date, following SM-2.

    - A failed recall (``AGAIN``) resets the streak and shows the card again in
      a few minutes, so it comes back in the same study session.
    - Successful recalls grow the interval 1 day -> 6 days -> interval x ease.
    - Ease drifts with answer quality and never drops below ``MIN_EASE``.
    """
    q = grade.quality
    ease = max(MIN_EASE, card.ease + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))

    if grade is Grade.AGAIN:
        return card.model_copy(
            update={
                "ease": ease,
                "repetitions": 0,
                "interval_days": 0,
                "due_at": now + RELEARN_DELAY,
            }
        )

    if card.repetitions == 0:
        interval = 1
    elif card.repetitions == 1:
        interval = 6
    else:
        interval = max(1, round(card.interval_days * ease))

    if grade is Grade.HARD:
        interval = max(1, round(interval * 0.6))

    return card.model_copy(
        update={
            "ease": ease,
            "repetitions": card.repetitions + 1,
            "interval_days": interval,
            "due_at": now + timedelta(days=interval),
        }
    )
