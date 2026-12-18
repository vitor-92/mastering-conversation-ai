"""Claude Code adapter: prompt rendering and auth detection. Never starts the CLI."""

from __future__ import annotations

from pathlib import Path

import pytest

from conversa.adapters import llm_claude_code as cc
from conversa.ports import ChatMessage


def test_single_user_turn_is_passed_through() -> None:
    system, prompt = cc.render(
        [
            ChatMessage(role="system", content="Be a barista."),
            ChatMessage(role="user", content="Hi"),
        ],
        json_schema=None,
    )
    assert system == "Be a barista."
    assert prompt == "Hi"


def test_history_is_rendered_as_transcript() -> None:
    _, prompt = cc.render(
        [
            ChatMessage(role="system", content="s"),
            ChatMessage(role="assistant", content="What can I get you?"),
            ChatMessage(role="user", content="A coffee, please."),
        ],
        json_schema=None,
    )
    assert "<assistant>What can I get you?</assistant>" in prompt
    assert "<user>A coffee, please.</user>" in prompt
    assert prompt.index("<assistant>") < prompt.index("<user>")
    assert "your reply" in prompt


def test_json_schema_goes_into_system_prompt() -> None:
    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}}
    system, prompt = cc.render(
        [ChatMessage(role="system", content="Correct it."), ChatMessage(role="user", content="x")],
        json_schema=schema,
    )
    assert system.startswith("Correct it.")
    assert '"ok"' in system
    assert prompt == "x"


def test_credentials_from_oauth_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "tok")
    assert cc.credentials_present()


def test_credentials_from_config_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    monkeypatch.setattr(cc.sys, "platform", "linux")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    assert not cc.credentials_present()
    (tmp_path / ".credentials.json").write_text("{}")
    assert cc.credentials_present()


async def test_health_warns_when_api_key_would_take_precedence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    health = await cc.ClaudeCodeChatModel("haiku").health()
    assert "ANTHROPIC_API_KEY" in health.detail


async def test_health_reports_missing_login(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    monkeypatch.setattr(cc.sys, "platform", "linux")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    model = cc.ClaudeCodeChatModel("haiku")
    health = await model.health()
    assert not health.model_available
    assert model.model_name == "claude-code:haiku"
