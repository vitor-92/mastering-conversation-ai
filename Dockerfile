# syntax=docker/dockerfile:1.7
#
# One Dockerfile, several targets:
#   frontend-dev   Vite dev server (compose.dev.yaml)
#   backend-dev    API with dev tools + hot reload; runs tests and evals (compose.dev.yaml)
#   runtime        slim production image: API + built UI, non-root (compose.yaml, default)
#
# The image mirrors the repo layout (/app/backend, /app/content, /app/frontend/dist)
# so configuration defaults behave the same inside and outside Docker.

ARG PYTHON_VERSION=3.12
ARG NODE_VERSION=22
ARG UV_VERSION=0.13.5

# ------------------------------------------------------------------ frontend ---
FROM node:${NODE_VERSION}-alpine AS frontend-deps
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund

FROM frontend-deps AS frontend-dev
COPY frontend/ ./
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]

FROM frontend-deps AS frontend-build
COPY frontend/ ./
RUN npm run build

# ------------------------------------------------------------------- backend ---
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

FROM python:${PYTHON_VERSION}-slim AS backend-base
COPY --from=uv /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1
WORKDIR /app/backend
# Dependencies first (cached layer), then the project itself.
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project
COPY backend/src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

FROM backend-base AS backend-dev
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen
COPY backend/tests ./tests
COPY backend/evals ./evals
COPY content /app/content
ENV PATH="/app/backend/.venv/bin:${PATH}" \
    CONVERSA_HOST=0.0.0.0
EXPOSE 8000
CMD ["uvicorn", "conversa.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", \
     "--reload", "--reload-dir", "/app/backend/src"]

# ------------------------------------------------------------------- runtime ---
FROM python:${PYTHON_VERSION}-slim AS runtime
LABEL org.opencontainers.image.title="conversa" \
      org.opencontainers.image.description="Local-first conversation tutor backed by your own LLM" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.source="https://github.com/vitor-92/mastering-conversation-ai"
RUN useradd --create-home --uid 10001 conversa
WORKDIR /app
COPY --from=backend-base /app/backend /app/backend
COPY content /app/content
COPY backend/evals/datasets /app/backend/evals/datasets
COPY --from=frontend-build /app/frontend/dist /app/frontend/dist
RUN mkdir -p /app/data /app/backend/evals/reports \
    && chown -R conversa:conversa /app/data /app/backend/evals/reports
USER conversa
ENV PATH="/app/backend/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    CONVERSA_HOST=0.0.0.0
EXPOSE 8000
VOLUME ["/app/data"]
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]
CMD ["conversa"]
