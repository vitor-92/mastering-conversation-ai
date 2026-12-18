import pytest

from conversa.evals.runner import tutor_checks


def test_good_reply_passes_every_check() -> None:
    checks = tutor_checks("Sure! A medium cappuccino. Would you like anything to eat?")
    assert all(checks.values()), checks


@pytest.mark.parametrize(
    ("reply", "failing"),
    [
        ("Claro! Você quer um café?", "english_only"),
        ("Great choice. Enjoy your coffee.", "keeps_conversation_going"),
        ("You should say 'a big coffee'. What else?", "does_not_correct"),
        ("As an AI, I can't drink coffee. Want one?", "stays_in_character"),
        ("One. Two. Three. Four. Five. Six?", "short"),
    ],
)
def test_each_check_catches_its_failure(reply: str, failing: str) -> None:
    assert tutor_checks(reply)[failing] is False
