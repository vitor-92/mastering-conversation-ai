"""Adapter that runs Claude through the local Claude Code runtime (Claude Agent SDK).

It authenticates the way Claude Code does on this machine: the logged-in
Claude subscription (``claude auth login``) or, headless / in Docker, a
``CLAUDE_CODE_OAUTH_TOKEN`` from ``claude setup-token``. No API key needed.
See ADR 0009 for the trade-offs and the terms-of-use caveat.

Design notes
------------
- Claude Code is an agent runtime; here it is reduced to a plain chat model:
  no tools, one turn, no project settings or CLAUDE.md, a neutral cwd.
- Every call is a fresh, stateless CLI session. Starting the CLI costs ~1.5 s,
  so a small **warm pool** keeps pre-connected sessions keyed by
  (model, system prompt). A conversation's system prompt is stable, so from
  the second turn on the start-up cost is paid in the background.
- The Agent SDK takes one prompt string, so the chat history is rendered into
  it as a transcript. JSON output is requested in the system prompt; the
  agents' structured-output layer validates and repairs as for any backend.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import sys
import tempfile
from collections import OrderedDict
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ClaudeSDKError,
    CLINotFoundError,
    ProcessError,
    ResultMessage,
    TextBlock,
)
from claude_agent_sdk.types import StreamEvent

from conversa.ports import ChatMessage, LLMError, ModelHealth

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class _SessionKey:
    model: str
    system: str


class ClaudeCodeChatModel:
    def __init__(
        self,
        model: str = "sonnet",
        *,
        timeout_s: float = 120.0,
        warm_pool_size: int = 4,
        effort: str | None = None,
    ) -> None:
        self._model = model
        self._timeout_s = timeout_s
        self._effort = effort
        self._pool_size = warm_pool_size
        self._idle: OrderedDict[_SessionKey, ClaudeSDKClient] = OrderedDict()
        self._warming: set[asyncio.Task[None]] = set()
        self._cwd = Path(tempfile.gettempdir()) / "conversa-claude"
        self._cwd.mkdir(parents=True, exist_ok=True)

    @property
    def model_name(self) -> str:
        return f"claude-code:{self._model}"

    # --- ChatModel port --------------------------------------------------------------

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.7,  # not exposed by Claude Code; ignored
        max_tokens: int | None = None,  # ignored; length is set by the prompt
    ) -> AsyncIterator[str]:
        system, prompt = render(messages, json_schema=None)
        async for chunk in self._run(system, prompt):
            yield chunk

    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        system, prompt = render(messages, json_schema=json_schema)
        return "".join([chunk async for chunk in self._run(system, prompt)])

    async def health(self) -> ModelHealth:
        if os.environ.get("ANTHROPIC_API_KEY"):
            return ModelHealth(
                reachable=True,
                model_available=True,
                detail="ANTHROPIC_API_KEY is set: Claude Code will bill the API key, "
                "not your subscription. Unset it to use the subscription.",
            )
        if credentials_present():
            return ModelHealth(reachable=True, model_available=True, detail="ok")
        return ModelHealth(
            reachable=True,
            model_available=False,
            detail="Claude Code is not logged in. Run `claude auth login` (native) or "
            "`claude setup-token` and set CLAUDE_CODE_OAUTH_TOKEN (Docker).",
        )

    async def aclose(self) -> None:
        for task in list(self._warming):
            task.cancel()
        while self._idle:
            _, client = self._idle.popitem()
            with contextlib.suppress(Exception):
                await client.disconnect()

    # --- internals --------------------------------------------------------------------

    async def _run(self, system: str, prompt: str) -> AsyncIterator[str]:
        key = _SessionKey(self._model, system)
        client: ClaudeSDKClient | None = None
        try:
            client = await self._acquire(key)
            self._replenish(key)  # warm the next turn while this one runs
            streamed = False
            fallback: list[str] = []
            async with asyncio.timeout(self._timeout_s):
                await client.query(prompt)
                async for message in client.receive_response():
                    if isinstance(message, StreamEvent):
                        delta = message.event.get("delta", {})
                        if (
                            message.event.get("type") == "content_block_delta"
                            and delta.get("type") == "text_delta"
                        ):
                            streamed = True
                            yield delta.get("text", "")
                    elif isinstance(message, AssistantMessage):
                        fallback += [b.text for b in message.content if isinstance(b, TextBlock)]
                    elif isinstance(message, ResultMessage) and message.is_error:
                        raise LLMError(
                            f"Claude Code returned an error: {message.result or message.subtype}"
                        )
            if not streamed and fallback:
                yield "".join(fallback)
        except CLINotFoundError as exc:
            raise LLMError("Claude Code CLI not found. Reinstall `claude-agent-sdk`.") from exc
        except ProcessError as exc:
            detail = (exc.stderr or str(exc)).strip()[:300]
            raise LLMError(f"Claude Code failed: {detail}") from exc
        except TimeoutError as exc:
            raise LLMError("Claude Code timed out.") from exc
        except ClaudeSDKError as exc:
            raise LLMError(f"Claude Code error: {exc}") from exc
        finally:
            if client is not None:
                with contextlib.suppress(Exception, asyncio.CancelledError):
                    await client.disconnect()

    async def _acquire(self, key: _SessionKey) -> ClaudeSDKClient:
        client = self._idle.pop(key, None)
        if client is not None:
            return client
        return await self._connect(key)

    def _replenish(self, key: _SessionKey) -> None:
        if self._pool_size <= 0 or key in self._idle:
            return

        async def warm() -> None:
            try:
                client = await self._connect(key)
            except Exception as exc:  # warming is best effort
                log.debug("warm-up failed: %s", exc)
                return
            old = self._idle.pop(key, None)
            self._idle[key] = client
            if old is not None:
                await _quiet_disconnect(old)
            while len(self._idle) > self._pool_size:
                _, evicted = self._idle.popitem(last=False)
                await _quiet_disconnect(evicted)

        task = asyncio.create_task(warm())
        self._warming.add(task)
        task.add_done_callback(self._warming.discard)

    async def _connect(self, key: _SessionKey) -> ClaudeSDKClient:
        options = ClaudeAgentOptions(
            system_prompt=key.system,
            model=key.model,
            tools=[],  # a chat model, not an agent: no built-in tools
            max_turns=1,
            setting_sources=[],  # ignore CLAUDE.md, skills, hooks of any project
            cwd=str(self._cwd),
            include_partial_messages=True,
            effort=self._effort,  # type: ignore[arg-type]
        )
        client = ClaudeSDKClient(options=options)
        await client.connect()
        return client


async def _quiet_disconnect(client: ClaudeSDKClient) -> None:
    with contextlib.suppress(Exception):
        await client.disconnect()


def credentials_present() -> bool:
    if os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        return True
    if sys.platform == "darwin":
        return True  # stored in the macOS keychain; cannot check cheaply
    config_dir = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    return (config_dir / ".credentials.json").exists()


def render(messages: Sequence[ChatMessage], json_schema: dict[str, Any] | None) -> tuple[str, str]:
    """Turn chat messages into (system prompt, single prompt string)."""
    system = "\n\n".join(m.content for m in messages if m.role == "system")
    turns = [m for m in messages if m.role != "system"]
    if json_schema is not None:
        system += (
            "\n\n# Output format\nReply with a single JSON object that validates against this "
            f"JSON schema. No prose, no code fences.\n{json.dumps(json_schema, ensure_ascii=False)}"
        )
    if len(turns) == 1 and turns[0].role == "user":
        return system, turns[0].content

    lines = ["<conversation>"]
    lines += [f"<{m.role}>{m.content}</{m.role}>" for m in turns]
    lines.append("</conversation>")
    what = "the JSON object" if json_schema is not None else "your reply"
    lines.append(
        f"\nYou are the assistant in the conversation above. Write {what} to the last user "
        "message. Output only that, without tags."
    )
    return system, "\n".join(lines)
