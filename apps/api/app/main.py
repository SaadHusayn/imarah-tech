import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import engine
from app.core.errors import register_error_handlers
from app.core.logging import RequestContextMiddleware, SecurityHeadersMiddleware, configure_logging
from app.core.storage import S3Storage
from app.modules.attendance.router import router as attendance_router
from app.modules.auth.router import router as auth_router
from app.modules.contractors.router import router as contractors_router
from app.modules.files.router import router as files_router
from app.modules.insurance.router import router as insurance_router
from app.modules.materials.router import router as materials_router
from app.modules.orgs.router import router as orgs_router
from app.modules.payroll.router import router as payroll_router
from app.modules.progress.router import router as progress_router
from app.modules.projects.router import router as projects_router
from app.modules.safety.router import router as safety_router
from app.modules.users.router import router as users_router
from app.modules.workforce.router import router as workforce_router

log = logging.getLogger("imarah")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if settings.environment == "local":
        # Hosted buckets are provisioned once by hand; locally create it on first run.
        try:
            S3Storage().ensure_bucket()
        except Exception:
            log.warning("object storage not reachable; uploads will fail until it is up")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    settings.assert_safe_for_production()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        openapi_url=f"{settings.api_prefix}/openapi.json",
        docs_url="/docs",
        redoc_url=None,
        lifespan=lifespan,
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    register_error_handlers(app)

    for router in (
        auth_router,
        orgs_router,
        users_router,
        files_router,
        projects_router,
        contractors_router,
        workforce_router,
        attendance_router,
        payroll_router,
        materials_router,
        insurance_router,
        progress_router,
        safety_router,
    ):
        app.include_router(router, prefix=settings.api_prefix)

    @app.get("/healthz", tags=["ops"], include_in_schema=False)
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", tags=["ops"], include_in_schema=False)
    def readyz() -> dict[str, str]:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ready"}

    return app


app = create_app()
