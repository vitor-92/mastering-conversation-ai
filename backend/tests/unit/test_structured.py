import pytest
from pydantic import BaseModel

from conversa.adapters.llm_fake import ScriptedChatModel
from conversa.agents.structured import StructuredOutputError, complete_structured, extract_json
from conversa.ports import ChatMessage

SCHEMA = {"title": "Out", "type": "object"}


class Out(BaseModel):
    answer: str
    score: int


@pytest.mark.parametrize(
    "raw",
    [
        '{"answer": "x", "score": 1}',
        '```json\n{"answer": "x", "score": 1}\n```',
        'Sure! Here it is: {"answer": "x", "score": 1} Hope it helps.',
    ],
)
def test_extract_json_tolerates_small_model_habits(raw: str) -> None:
    assert Out.model_validate_json(extract_json(raw)) == Out(answer="x", score=1)


def test_extract_json_raises_without_object() -> None:
    with pytest.raises(ValueError, match="no JSON"):
        extract_json("I cannot help with that.")


async def test_valid_output_needs_one_attempt_and_sends_schema() -> None:
    model = ScriptedChatModel(['{"answer": "ok", "score": 3}'])
    result = await complete_structured(model, [ChatMessage("user", "hi")], Out, SCHEMA)
    assert result.value == Out(answer="ok", score=3)
    assert result.attempts == 1
    assert model.calls[0]["json_schema"] == SCHEMA


async def test_invalid_output_is_repaired_with_the_validation_error() -> None:
    model = ScriptedChatModel(['{"answer": "ok"}', '{"answer": "ok", "score": 2}'])
    result = await complete_structured(model, [ChatMessage("user", "hi")], Out, SCHEMA)
    assert result.attempts == 2
    repair_request = model.calls[1]["messages"][-1].content
    assert "score" in repair_request  # the model is told what was wrong


async def test_gives_up_after_max_repairs() -> None:
    model = ScriptedChatModel(["nope", "still nope"])
    with pytest.raises(StructuredOutputError):
        await complete_structured(model, [ChatMessage("user", "hi")], Out, SCHEMA, max_repairs=1)
