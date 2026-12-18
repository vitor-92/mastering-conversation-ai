# 0002. One OpenAI-compatible LLM port for every local runtime

- Status: accepted
- Date: 2026-12-17

## Context

Learners run different local model servers: Ollama, LM Studio, llama.cpp `llama-server`, vLLM, Jan. Each has a native API, but all of them also expose the OpenAI `chat/completions` API, including streaming, and most support `response_format` with a JSON schema. The product must run on whatever the learner already has, and tests must run without a GPU.

## Decision

We will define a minimal `ChatModel` port (`stream`, `complete(json_schema=…)`, `health`) and implement it once, as `OpenAICompatibleChatModel` over `httpx`. The backend is selected by `CONVERSA_LLM_BASE_URL` and `CONVERSA_LLM_MODEL`. Structured-output support varies, so `CONVERSA_LLM_STRUCTURED_OUTPUT` chooses `json_schema`, `json_object` or `none`, and the agents tolerate all three (extraction + repair). Test doubles (`ScriptedChatModel`, `DemoChatModel`) implement the same port. (Later, ADR 0009 added an optional Claude Code adapter behind the same port.)

## Consequences

- One adapter covers every mainstream runtime; adding a backend is usually configuration, not code.
- Agents and use cases are testable without a model or network.
- We give up runtime-specific features (Ollama `keep_alive`, llama.cpp grammar files, logprobs). If one becomes necessary, it goes in a dedicated adapter behind the same port (`add-llm-provider` skill).
- No SDK dependency: around 200 lines of `httpx` we fully control, including `<think>` filtering for reasoning models.

## Alternatives considered

- **Official `openai` SDK**: adds a dependency for little gain, and its typing assumes OpenAI's own feature set.
- **LangChain / LiteLLM**: large abstractions for a problem that needs three methods; harder to debug, and they hide the prompt.
- **Ollama native API only**: excludes LM Studio and llama.cpp users.
