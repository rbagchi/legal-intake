"""FastAPI application factory."""

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from legal_intake.api.endpoints import router
from legal_intake.api.health import router as health_router
from legal_intake.core.config import settings
from legal_intake.db.models import create_engine_and_tables
from legal_intake.llm.base import LLMError
from legal_intake.logging_config import configure_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(json_format=True)
    engine = create_engine_and_tables(settings.database_url)
    app.state.db_engine = engine
    yield
    engine.dispose()


class RequestTracingMiddleware(BaseHTTPMiddleware):
    """Middleware to add request IDs for tracing."""

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id

        start_time = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start_time) * 1000

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"

        return response


def create_app() -> FastAPI:
    """Create and configure FastAPI application.

    Returns:
        Configured FastAPI application
    """
    app = FastAPI(
        title="Legal Intake API",
        description="Multi-agent legal intake system",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(RequestTracingMiddleware)

    app.add_middleware(
        CORSMiddleware,  # type: ignore[arg-type]
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(LLMError)
    async def llm_error_handler(request: Request, exc: LLMError):
        return JSONResponse(
            status_code=503,
            content={
                "error": "LLM service unavailable",
                "detail": exc.message,
                "type": "llm_error",
            },
        )

    @app.exception_handler(Exception)
    async def general_error_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error",
                "detail": "An unexpected error occurred",
                "type": "internal_error",
            },
        )

    app.include_router(router, prefix="/api/v1")
    app.include_router(health_router, prefix="/api/v1")

    return app


def get_app() -> FastAPI:
    """Get the FastAPI application instance.

    Returns:
        FastAPI application
    """
    return create_app()
