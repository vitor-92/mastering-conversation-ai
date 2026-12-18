import pytest

from conversa.adapters.llm_openai import ReasoningFilter, strip_reasoning


def run(chunks: list[str]) -> str:
    f = ReasoningFilter()
    return "".join(f.feed(c) for c in chunks) + f.flush()


def test_plain_text_passes_through() -> None:
    assert run(["Hello ", "there!"]) == "Hello there!"


@pytest.mark.parametrize(
    "chunks",
    [
        ["<think>plan the reply</think>\n\nHi!"],
        ["<thi", "nk>plan", " the reply</th", "ink>", "\n\nHi!"],
        ["<", "t", "h", "i", "n", "k", ">", "x", "<", "/", "think>", "Hi!"],
    ],
)
def test_think_blocks_are_removed_even_when_split_across_chunks(chunks: list[str]) -> None:
    assert run(chunks) == "Hi!"


def test_unclosed_think_block_hides_everything() -> None:
    assert run(["<think>still thinking"]) == ""


def test_lone_angle_bracket_is_not_swallowed() -> None:
    assert run(["a <", " b"]) == "a < b"


def test_strip_reasoning_on_complete_text() -> None:
    assert strip_reasoning('<think>...</think>{"a": 1}') == '{"a": 1}'
