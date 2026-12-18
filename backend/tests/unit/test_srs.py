from datetime import UTC, datetime, timedelta

import pytest

from conversa.domain.srs import MIN_EASE, RELEARN_DELAY, Grade, ReviewCard, schedule

NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)


def card(**kw: object) -> ReviewCard:
    base: dict[str, object] = {
        "id": "c1",
        "message_id": "m1",
        "prompt": "I have 20 years",
        "answer": "I am 20",
        "explanation": "",
        "categories": ["be-vs-have"],
        "due_at": NOW,
        "created_at": NOW,
    }
    return ReviewCard.model_validate(base | kw)


def test_good_answers_grow_interval_1_6_then_by_ease() -> None:
    c = schedule(card(), Grade.GOOD, NOW)
    assert (c.repetitions, c.interval_days) == (1, 1)
    c = schedule(c, Grade.GOOD, NOW)
    assert (c.repetitions, c.interval_days) == (2, 6)
    c = schedule(c, Grade.GOOD, NOW)
    assert c.interval_days == round(6 * c.ease)
    assert c.due_at == NOW + timedelta(days=c.interval_days)


def test_again_resets_streak_and_relearns_in_minutes() -> None:
    learned = card(repetitions=4, interval_days=30)
    c = schedule(learned, Grade.AGAIN, NOW)
    assert c.repetitions == 0
    assert c.interval_days == 0
    assert c.due_at == NOW + RELEARN_DELAY
    assert c.ease < learned.ease


def test_hard_is_shorter_than_good() -> None:
    base = card(repetitions=2, interval_days=6)
    assert (
        schedule(base, Grade.HARD, NOW).interval_days
        < schedule(base, Grade.GOOD, NOW).interval_days
    )


@pytest.mark.parametrize("grade", list(Grade))
def test_ease_never_drops_below_minimum(grade: Grade) -> None:
    c = card(ease=MIN_EASE)
    for _ in range(10):
        c = schedule(c, grade, NOW)
    assert c.ease >= MIN_EASE


def test_schedule_does_not_mutate_input() -> None:
    original = card()
    schedule(original, Grade.EASY, NOW)
    assert original.repetitions == 0
