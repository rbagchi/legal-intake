"""FastAPI application factory."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from legal_intake.api.endpoints import router
from legal_intake.api.middleware import RateLimitMiddleware
from legal_intake.core.config import settings
from legal_intake.db.models import create_engine_and_tables


@asynccontextmanager
async def lifespan(app: FastAPI):

    engine = create_engine_and_tables(settings.database_url)
    app.state.db_engine = engine
    yield
    engine.dispose()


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

    app.add_middleware(
        CORSMiddleware,  # type: ignore[arg-type]
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(
        RateLimitMiddleware,  # type: ignore[arg-type]
        requests_per_minute=settings.rate_limit_per_minute,
    )

    app.include_router(router, prefix="/api/v1")

    return app


def get_app() -> FastAPI:
    """Get the FastAPI application instance.

    Returns:
        FastAPI application
    """
    return create_app()
