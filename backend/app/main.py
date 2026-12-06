"""LoopGuard FastAPI application entrypoint with optional embedded async queue worker."""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.incidents import router as incidents_router
from app.api.system import router as system_router
from app.config import get_settings
from app.db.session import get_session_factory
from app.llm.client import LLMClient
from app.worker import process_one_job

logging.basicConfig(
    level=logging.INFO,
    format='{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":"%(message)s"}',
)
logger = logging.getLogger("loopguard.api")


def _worker_thread_loop(stop_event: threading.Event) -> None:
    cfg = get_settings()
    factory = get_session_factory()
    try:
        client = LLMClient(settings=cfg)
    except Exception as exc:
        logger.error("Embedded worker could not initialize LLMClient: %s", exc)
        return

    logger.info("Embedded queue worker started (provider=%s)", cfg.llm_provider)
    while not stop_event.is_set():
        worked = False
        try:
            with factory() as db:
                worked = process_one_job(db, llm_client=client, settings=cfg)
        except Exception as exc:
            logger.exception("Embedded worker cycle error: %s", exc)
        if not worked:
            stop_event.wait(cfg.worker_poll_interval_s)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    stop_event = threading.Event()
    thread: threading.Thread | None = None
    if settings.embedded_worker:
        thread = threading.Thread(
            target=_worker_thread_loop,
            args=(stop_event,),
            daemon=True,
            name="loopguard-embedded-worker",
        )
        thread.start()
    try:
        yield
    finally:
        if thread is not None:
            stop_event.set()
            thread.join(timeout=3.0)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="LoopGuard API",
        version="0.1.0",
        description="Agentic L1/L2 ERP-style incident resolution (live AI + connectors).",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response

    app.include_router(auth_router)
    app.include_router(incidents_router)
    app.include_router(system_router)
    return app


app = create_app()
