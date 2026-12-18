# 0008. Docker Compose as the primary way to run everything

- Status: accepted
- Date: 2026-12-17

## Context

Running the app natively needs Python 3.12, uv, Node, npm and a model server with a downloaded model. Each is a place where a newcomer (a learner, a contributor, a reviewer evaluating the project) can get stuck, and Windows, macOS and Linux each fail differently.

## Decision

Every workflow has a Docker Compose path. A single multi-stage `Dockerfile` has targets for the frontend build, backend dev and the slim runtime image. Compose files are layered:

| File | Adds |
|---|---|
| `compose.yaml` | `ollama` + one-shot `ollama-pull` (downloads the model) + `app` (API serving the built UI) |
| `compose.gpu.yaml` | NVIDIA GPU reservation for `ollama` |
| `compose.demo.yaml` | runs `app` with the rule-based demo model: no model download, no GPU |
| `compose.host-llm.yaml` | uses a model server already running on the host (`host.docker.internal`) |
| `compose.claude.yaml` | uses Claude through a Claude subscription token, no model server (ADR 0009) |
| `compose.dev.yaml` | hot-reload backend (uvicorn `--reload`) and Vite dev server, with source bind mounts; also used to run tests and evals |

The native `uv`/`npm` path stays documented and supported. It is faster for day-to-day work on a machine that already has the tools.

## Consequences

- `docker compose -f compose.yaml -f compose.demo.yaml up` lets anyone see the app in about a minute, with no GPU.
- The runtime image mirrors the repository layout (`/app/backend`, `/app/content`, `/app/frontend/dist`), so configuration defaults are identical inside and outside Docker.
- GPU passthrough depends on the host (NVIDIA Container Toolkit on Linux, WSL2 on Windows). Apple Silicon cannot pass the GPU into containers, so Mac users get better speed with native Ollama plus `compose.host-llm.yaml`.
- The image is built and smoke-tested in CI.

## Alternatives considered

- **Native only**: fastest for experienced developers, worst first experience for everyone else.
- **Dev containers only**: good for VS Code users, but does not help someone who just wants to run the app.
- **Kubernetes manifests / Helm**: wrong scale for a single-user local app.
