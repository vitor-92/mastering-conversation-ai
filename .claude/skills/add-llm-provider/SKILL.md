---
name: add-llm-provider
description: Support a new model backend (a local runtime without an OpenAI-compatible API, or a special case of one) by implementing the ChatModel port. Use when the user wants to run on something other than Ollama/LM Studio/llama.cpp/vLLM, or a backend needs special handling.
---

# Add an LLM provider

First check whether a new provider is needed at all. `OpenAICompatibleChatModel` already covers Ollama, LM Studio, llama.cpp `llama-server`, vLLM, Jan, LocalAI and hosted OpenAI-compatible APIs, by changing `CONVERSA_LLM_BASE_URL` and `CONVERSA_LLM_MODEL`. If the backend only lacks JSON-schema support, set `CONVERSA_LLM_STRUCTURED_OUTPUT=json_object` or `none`; the structured-output layer still extracts and repairs JSON.

For a worked example of a provider that is *not* OpenAI-compatible, read `adapters/llm_claude_code.py` (ADR 0009). It renders chat history into a single prompt, asks for JSON in the system prompt when there is no native constrained decoding, maps SDK errors to `LLMError`, and hides process start-up behind a warm pool.

Write a new adapter only when the wire protocol differs.

## The contract

`ChatModel` in `backend/src/conversa/ports.py`:

- `model_name` (property): shown in the UI and recorded in eval reports.
- `stream(messages, temperature, max_tokens)`: async iterator of **visible** text chunks. Hide reasoning/thinking output (reuse `ReasoningFilter` from `llm_openai.py`).
- `complete(messages, temperature, max_tokens, json_schema)`: full text. When `json_schema` is given, use the backend's constrained decoding if it has one.
- `health()`: never raises. Returns `ModelHealth(reachable, model_available, detail)`; `detail` must tell the user what to do.
- Every transport failure must surface as `LLMError` with a human-readable message, so the UI shows it instead of a 500.

## Steps

1. Create `backend/src/conversa/adapters/llm_<name>.py`. Adapters may import `httpx`. They must not import `fastapi` or `conversa.api`; `lint-imports` enforces this.
2. Tests in `backend/tests/integration/test_<name>_adapter.py` with `httpx.MockTransport`, so there is no network in CI. Copy the shape of `test_openai_adapter.py`: streaming, reasoning hidden, schema forwarded, HTTP error and connection error raise `LLMError`, health when down.
3. Add the provider to `LLMProvider` in `config.py` and to `model_for()` in `api/container.py`. This is the only wiring point.
4. Document the env vars in `.env.example` and the README "Choosing a model" section.
5. Run the evals against it and put the numbers in the PR: `uv run conversa-evals corrector && uv run conversa-evals tutor`.
6. Quality gates: `uv run ruff check . && uv run mypy && uv run lint-imports && uv run pytest`.
