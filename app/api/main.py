"""FastAPI application factory and safe application error mapping."""

import logging
from collections.abc import Callable
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.dependencies import ApiServices, build_default_services
from app.api.routes.agent import router as agent_router
from app.api.routes.dossier import router as dossier_router
from app.api.routes.health import router as health_router
from app.api.routes.interviews import router as interviews_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.kits import router as kits_router
from app.api.routes.library import router as library_router
from app.api.routes.resume import router as resume_router
from app.api.routes.tracking import router as tracking_router
from app.api.routes.variants import router as variants_router
from app.core.config import PROJECT_ROOT
from app.core.exceptions import (
    BatchAnalysisError,
    ConfigurationError,
    GapAnalysisError,
    JobGroundingError,
    JobPilotError,
    MatchCalculationError,
    ModelCallError,
    ResumeGroundingError,
    ResumeReadError,
    RetrievalError,
    StructuredOutputError,
)
from app.core.logging import configure_logging, log_event, request_id_context
from app.services.library import LibraryStore
from app.services.memo import Memo

logger = configure_logging()


def create_app(
    services: ApiServices | None = None,
    *,
    services_factory: Callable[[], ApiServices] = build_default_services,
    library_path: Path | None = None,
) -> FastAPI:
    application = FastAPI(title="JobPilot API", version="1.1.0")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    application.state.services = services
    application.state.instant_reports = Memo("instant", 12)
    application.state.services_factory = services_factory
    from os import getenv

    configured_path = getenv("JOBPILOT_LIBRARY_PATH")
    application.state.library = LibraryStore(
        library_path
        or (
            Path(configured_path)
            if configured_path
            else PROJECT_ROOT / "data" / "private" / "jobpilot.sqlite3"
        )
    )
    application.include_router(resume_router)
    application.include_router(jobs_router)
    application.include_router(agent_router)
    application.include_router(health_router)
    application.include_router(library_router)
    application.include_router(dossier_router)
    application.include_router(variants_router)
    application.include_router(kits_router)
    application.include_router(tracking_router)
    application.include_router(interviews_router)

    @application.middleware("http")
    async def request_logging(request: Request, call_next):
        started = perf_counter()
        request_id = str(uuid4())
        request.state.request_id = request_id
        token = request_id_context.set(request_id)
        try:
            response = await call_next(request)
        except Exception as exc:
            log_event(
                logger,
                "api.request.failed",
                level=logging.ERROR,
                request_id=request_id,
                node=request.url.path,
                status="failed",
                duration_ms=round((perf_counter() - started) * 1000, 2),
                error_type=type(exc).__name__,
            )
            request_id_context.reset(token)
            raise
        response.headers["X-Request-ID"] = request_id
        log_event(
            logger,
            "api.request.completed",
            request_id=request_id,
            node=request.url.path,
            status="success" if response.status_code < 400 else "failed",
            duration_ms=round((perf_counter() - started) * 1000, 2),
        )
        request_id_context.reset(token)
        return response

    @application.exception_handler(JobPilotError)
    async def handle_jobpilot_error(_request: Request, exc: JobPilotError) -> JSONResponse:
        status = _status_for(exc)
        return JSONResponse(
            status_code=status,
            content={
                "detail": {
                    "code": type(exc).__name__,
                    "message": str(exc),
                    "request_id": _request.state.request_id,
                }
            },
        )

    @application.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        return JSONResponse(
            status_code=500,
            headers={"X-Request-ID": request_id},
            content={
                "detail": {
                    "code": "InternalError",
                    "message": "Unexpected failure; inspect logs with request_id.",
                    "request_id": request_id,
                }
            },
        )

    web = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if (web / "index.html").is_file():
        application.mount("/", StaticFiles(directory=web, html=True), name="web")
    return application


def _status_for(exc: JobPilotError) -> int:
    if isinstance(exc, ConfigurationError):
        return 503
    if isinstance(exc, ResumeReadError):
        return 413 if "exceeds the 5 MB" in str(exc) else 400
    if isinstance(
        exc,
        (ModelCallError, StructuredOutputError, ResumeGroundingError, JobGroundingError),
    ):
        return 502
    if isinstance(
        exc,
        (MatchCalculationError, GapAnalysisError, BatchAnalysisError, RetrievalError),
    ):
        return 500
    return 400


app = create_app()
