"""Application factory and ``conversa`` CLI entry point."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from conversa import __version__
from conversa.api.container import Container, build_container
from conversa.api.routes import router
from conversa.api.schemas import TURN_EVENT_ADAPTER
from conversa.application.conversation import SessionClosedError
from conversa.config import Settings
from conversa.ports import (
    ContentNotFoundError,
    InvalidAudioError,
    LLMError,
    NotFoundError,
    SpeechError,
)

log = logging.getLogger("conversa")


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    settings = settings or Settings()
    container = container or build_container(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        log.info(
            "conversa %s | provider=%s model=%s | content=%s",
            __version__,
            settings.llm_provider.value,
            container.chat_model.model_name,
            settings.content_root,
        )
        warm_up = None
        if settings.speech_preload:
            warm_up = asyncio.create_task(container.warm_up_speech())
        yield
        if warm_up is not None:
            warm_up.cancel()
        await container.aclose()

    app = FastAPI(
        title="Conversa API",
        version=__version__,
        summary="Local-first conversation tutor backed by your own LLM.",
        lifespan=lifespan,
    )
    app.state.container = container
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    _register_errors(app)
    _register_openapi(app)
    _mount_frontend(app, settings)
    return app


def _register_errors(app: FastAPI) -> None:
    def handler(code: int) -> Any:
        async def handle(_: Request, exc: Exception) -> JSONResponse:
            return JSONResponse(status_code=code, content={"detail": str(exc)})

        return handle

    app.add_exception_handler(NotFoundError, handler(404))
    app.add_exception_handler(ContentNotFoundError, handler(404))
    app.add_exception_handler(SessionClosedError, handler(409))
    app.add_exception_handler(LLMError, handler(502))
    app.add_exception_handler(InvalidAudioError, handler(422))
    app.add_exception_handler(SpeechError, handler(503))


def _register_openapi(app: FastAPI) -> None:
    """Add the SSE ``TurnEvent`` union to the OpenAPI components so the
    frontend's generated types include every streamed event shape."""

    def openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title, version=app.version, summary=app.summary, routes=app.routes
        )
        events = TURN_EVENT_ADAPTER.json_schema(
            mode="serialization", ref_template="#/components/schemas/{model}"
        )
        components = schema.setdefault("components", {}).setdefault("schemas", {})
        components.update(events.pop("$defs", {}))
        components["TurnEvent"] = events
        app.openapi_schema = schema
        return schema

    app.openapi = openapi  # type: ignore[method-assign]


def _mount_frontend(app: FastAPI, settings: Settings) -> None:
    """Serve the built SPA from the same origin when it exists (Docker / prod)."""
    dist = settings.frontend_dist
    index = dist / "index.html"
    if not index.exists():
        return
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str) -> FileResponse:
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and dist.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index)


def run() -> None:
    import uvicorn

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    settings = Settings()
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)


if __name__ == "__main__":
    run()
