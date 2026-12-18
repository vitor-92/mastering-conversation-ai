import json
from datetime import UTC, datetime

import pytest

from conversa.adapters.content_fs import FileContentStore
from conversa.adapters.llm_fake import ScriptedChatModel
from conversa.agents import CorrectorAgent, SummarizerAgent, TutorAgent
from conversa.agents.corrector import output_schema
from conversa.agents.prompting import load_prompt, parse_prompt
from conversa.domain.content import CEFRLevel
from conversa.domain.conversation import Correction, Issue, Message, Role

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def msg(role: Role, content: str, i: int = 0) -> Message:
    return Message(id=str(i), session_id="s", role=role, content=content, created_at=NOW)


# --- prompts ------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["tutor", "corrector", "summarizer"])
def test_prompt_files_have_matching_id_and_version(name: str) -> None:
    prompt = load_prompt(name)
    assert prompt.id == name
    assert prompt.version >= 1


def test_render_fails_loudly_on_missing_variable() -> None:
    prompt = parse_prompt("---\nid: t\nversion: 1\n---\nHello $name")
    with pytest.raises(KeyError):
        prompt.render()


# --- tutor --------------------------------------------------------------------------


def test_tutor_moves_opening_line_into_system_and_alternates(
    content: FileContentStore,
) -> None:
    tutor = TutorAgent(ScriptedChatModel(), content.pair)
    scenario = content.scenario("coffee-shop")
    history = [
        msg(Role.ASSISTANT, scenario.opening_line, 0),
        msg(Role.USER, "A latte please", 1),
        msg(Role.USER, "Medium size", 2),  # tutor failed in between: two user turns
    ]
    messages = tutor.build_messages(scenario, CEFRLevel.A1, history)

    assert messages[0].role == "system"
    assert scenario.opening_line in messages[0].content
    assert "$" not in messages[0].content  # every template variable was filled
    assert [m.role for m in messages[1:]] == ["user"]
    assert messages[1].content == "A latte please\nMedium size"


def test_tutor_keeps_only_the_history_window(content: FileContentStore) -> None:
    tutor = TutorAgent(ScriptedChatModel(), content.pair, history_window=4)
    scenario = content.scenario("coffee-shop")
    history = [msg(Role.USER if i % 2 else Role.ASSISTANT, f"m{i}", i) for i in range(20)]
    messages = tutor.build_messages(scenario, CEFRLevel.A1, history)
    contents = [m.content for m in messages[1:]]
    assert contents[-1] == "m19"
    assert len(contents) <= 4
    assert messages[1].role == "user"


# --- corrector ----------------------------------------------------------------------


def corrector_reply(**kw: object) -> str:
    base: dict[str, object] = {"is_correct": False, "corrected_text": "", "issues": [], "tip": None}
    return json.dumps(base | kw)


def test_schema_constrains_category_to_taxonomy(content: FileContentStore) -> None:
    schema = output_schema(content.taxonomy.ids)
    enum = schema["properties"]["issues"]["items"]["properties"]["category"]["enum"]
    assert enum == content.taxonomy.ids
    assert "$ref" not in json.dumps(schema)


async def test_corrector_skips_very_short_messages(content: FileContentStore) -> None:
    model = ScriptedChatModel()
    agent = CorrectorAgent(model, content.pair, content.taxonomy)
    result = await agent.correct("m1", "Yes, please", CEFRLevel.A1)
    assert result.skipped
    assert result.correction.is_correct
    assert model.calls == []


async def test_corrector_reconciles_inconsistent_model_output(content: FileContentStore) -> None:
    reply = corrector_reply(
        is_correct=True,  # contradicts the issues below
        corrected_text="I am 25 years old.",
        issues=[
            {
                "category": "be-vs-have",
                "original": "I have 25 years",
                "corrected": "I am 25 years old",
                "explanation": "Idade usa to be.",
            },
            {
                "category": "made-up-category",
                "original": "foo",
                "corrected": "bar",
                "explanation": "x",
            },
            {
                "category": "spelling",
                "original": "years.",
                "corrected": "Years",
                "explanation": "punctuation only",
            },
        ],
    )
    agent = CorrectorAgent(ScriptedChatModel([reply]), content.pair, content.taxonomy)
    c = (await agent.correct("m1", "I have 25 years.", CEFRLevel.A1)).correction

    assert c.is_correct is False
    assert [i.category for i in c.issues] == ["be-vs-have", "other"]


async def test_corrector_without_issues_keeps_learner_text(content: FileContentStore) -> None:
    reply = corrector_reply(is_correct=True, corrected_text="something else entirely")
    agent = CorrectorAgent(ScriptedChatModel([reply]), content.pair, content.taxonomy)
    c = (await agent.correct("m1", "I like coffee a lot.", CEFRLevel.A1)).correction
    assert c.is_correct
    assert c.corrected_text == "I like coffee a lot."


def test_corrector_few_shot_examples_come_from_taxonomy(content: FileContentStore) -> None:
    agent = CorrectorAgent(ScriptedChatModel(), content.pair, content.taxonomy)
    messages = agent.build_messages("I has a dog", CEFRLevel.A1, None)
    shots = [m for m in messages[1:-1] if m.role == "assistant"]
    assert len(shots) == 3
    for shot in shots:
        for issue in json.loads(shot.content)["issues"]:
            assert issue["category"] in content.taxonomy.ids
    assert "<<<I has a dog>>>" in messages[-1].content


# --- summarizer ---------------------------------------------------------------------


async def test_summarizer_recommends_lessons_from_error_counts(content: FileContentStore) -> None:
    reply = json.dumps({"overview": "Bom trabalho.", "strengths": ["a"], "focus_areas": []})
    agent = SummarizerAgent(ScriptedChatModel([reply]), content.pair, content.taxonomy)
    corrections = [
        Correction(
            message_id=str(i),
            is_correct=False,
            corrected_text="x",
            issues=[Issue(category=cat, original="a", corrected="b", explanation="e")],
        )
        for i, cat in enumerate(["articles", "prepositions", "prepositions"])
    ]
    summary = await agent.summarize(
        content.scenario("coffee-shop"), CEFRLevel.A1, [msg(Role.USER, "hi")], corrections
    )
    assert summary.recommended_lessons == ["prepositions-in-on-at", "articles"]
    assert summary.overview == "Bom trabalho."
