"""CivicLens API application factory."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from . import __version__
from .ai.base import AIProvider
from .ai.factory import build_provider
from .config import Settings
from .db import Base, make_engine, make_session_factory
from .enums import DEPARTMENTS
from .errors import install_error_handlers
from .models import Department
from .ratelimit import SlidingWindowLimiter
from .routers import auth, meta, officer, reports
from .services.reports import refresh_open_priorities

log = logging.getLogger("civiclens")
PRIORITY_REFRESH_SECONDS = 15 * 60


def ensure_departments(session_factory) -> None:
    with session_factory() as db:
        existing = {d.code for d in db.scalars(select(Department))}
        for d in DEPARTMENTS:
            if d["code"] not in existing:
                db.add(Department(code=d["code"], name=d["name"]))
        db.commit()


def create_app(settings: Settings | None = None, provider: AIProvider | None = None) -> FastAPI:
    settings = settings or Settings()
    ai = provider or build_provider(settings)  # raises AIConfigError for live mode without a key

    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    Base.metadata.create_all(engine)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    ensure_departments(session_factory)

    async def _refresher() -> None:
        while True:
            await asyncio.sleep(PRIORITY_REFRESH_SECONDS)
            try:
                def work():
                    with session_factory() as db:
                        refresh_open_priorities(db)
                await asyncio.to_thread(work)
            except Exception:  # noqa: BLE001 - never let the background task die
                log.exception("Priority refresh failed")

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        def initial():
            with session_factory() as db:
                refresh_open_priorities(db)
        await asyncio.to_thread(initial)
        task = asyncio.create_task(_refresher())
        yield
        task.cancel()
        engine.dispose()

    app = FastAPI(title="CivicLens API", version=__version__, lifespan=lifespan,
                  docs_url="/docs", redoc_url=None)
    app.state.settings = settings
    app.state.ai = ai
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.limiters = {
        "login": SlidingWindowLimiter(settings.login_attempts_per_15min, 15 * 60, "sign-in attempts"),
        "register": SlidingWindowLimiter(20, 60 * 60, "sign-up attempts"),
        "drafts_minute": SlidingWindowLimiter(settings.ai_drafts_per_minute, 60, "AI analyses"),
        "drafts_day": SlidingWindowLimiter(settings.ai_drafts_per_day, 24 * 3600, "AI analyses today"),
        "briefs": SlidingWindowLimiter(settings.ai_briefs_per_hour, 3600, "brief requests"),
    }

    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=False,
                       allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if not request.url.path.startswith("/docs") and not request.url.path.startswith("/openapi"):
            response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        return response

    install_error_handlers(app)
    for r in (meta.router, auth.router, reports.router, officer.router):
        app.include_router(r, prefix="/api")
    return app


def app_factory() -> FastAPI:  # `uvicorn app.main:app_factory --factory`
    return create_app()
