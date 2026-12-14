"""FastAPI entry point. Every route is mounted under /api."""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes import analyses, auth, dashboard, health, pull_requests, repositories
from app.config import get_settings
from app.db import SessionLocal
from app.errors import register_error_handlers
from app.services.analysis_jobs import recover_interrupted

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """On startup, fail analyses that a restart cut off (see analysis_jobs)."""
    try:
        with SessionLocal() as db:
            count = recover_interrupted(db)
        if count:
            logger.warning("Marked %d interrupted analyses as failed", count)
    except Exception:  # the database may not be up yet; /api/health reports that
        logger.exception("Could not check for interrupted analyses")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="MergeLens API",
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # Only the frontend's own origin may call the API from a browser.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_url],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def no_store(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        # Every answer is about one signed-in user. In production Vercel sits in front of
        # the API and may cache what it forwards, so tell it (and browsers) never to.
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    register_error_handlers(app)
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(repositories.router, prefix="/api")
    app.include_router(pull_requests.router, prefix="/api")
    app.include_router(analyses.router, prefix="/api")
    app.include_router(dashboard.router, prefix="/api")
    return app


app = create_app()
