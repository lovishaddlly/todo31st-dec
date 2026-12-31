from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI, HTTPException, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config.v1.settings import Settings, load_settings
from backend.core.v1.api.auth import router as auth_router
from backend.core.v1.api.health import router as health_router
from backend.core.v1.api.tasks import router as tasks_router
from backend.core.v1.api.tasks_notifications_guard import (
    router as tasks_notifications_guard_router,
)
from backend.model.database.v1.session import (
    create_session_factory,
    create_sqlite_engine,
)
from backend.utils.v1.clocks import AuthClock, BusinessClock

REPO_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIST_DIR = REPO_ROOT / "frontend" / "dist"
ALEMBIC_INI_PATH = REPO_ROOT / "backend" / "alembic.ini"
MIGRATIONS_DIR = REPO_ROOT / "backend" / "migrations"


def _run_migrations(database_url: str) -> None:
    alembic_cfg = Config(str(ALEMBIC_INI_PATH))
    alembic_cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    alembic_cfg.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(alembic_cfg, "head")


def create_application(
    settings: Settings | None = None,
    auth_clock: AuthClock | None = None,
    business_clock: BusinessClock | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        resolved_settings = settings or load_settings()
        resolved_settings.data_dir.mkdir(parents=True, exist_ok=True)
        engine = create_sqlite_engine(resolved_settings.db_path)
        _run_migrations(resolved_settings.database_url)
        app.state.settings = resolved_settings
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        app.state.auth_clock = auth_clock or AuthClock(
            isolated_acceptance=resolved_settings.isolated_acceptance,
            session_clock_file=resolved_settings.acceptance_session_clock_file,
        )
        app.state.business_clock = business_clock or BusinessClock(
            isolated_acceptance=resolved_settings.isolated_acceptance,
            clock_file=resolved_settings.acceptance_clock_file,
        )
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="Personal To-Do & Deadline Alert Web App", lifespan=lifespan)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(tasks_router)
    app.include_router(tasks_notifications_guard_router)

    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.api_route(
        "/api/{full_path:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    )
    def api_not_found(full_path: str) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": f"API route /api/{full_path} not found"},
        )

    @app.get("/{full_path:path}", response_model=None)
    def serve_spa(full_path: str) -> FileResponse:
        if not FRONTEND_DIST_DIR.is_dir():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Frontend build not found",
            )
        if full_path:
            candidate = (FRONTEND_DIST_DIR / full_path).resolve()
            dist_root = FRONTEND_DIST_DIR.resolve()
            if candidate.is_file() and candidate.is_relative_to(dist_root):
                return FileResponse(candidate)
        index_file = FRONTEND_DIST_DIR / "index.html"
        if not index_file.is_file():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Frontend index.html not found",
            )
        return FileResponse(index_file)

    return app
