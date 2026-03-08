"""Health check endpoints for production monitoring."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from fastapi import APIRouter

router = APIRouter(tags=["health"])


class HealthStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


@dataclass
class ComponentHealth:
    status: HealthStatus
    message: str
    details: dict[str, Any] | None = None


def check_database() -> ComponentHealth:
    """Check database connectivity."""
    try:
        import os
        from pathlib import Path

        db_path = os.environ.get("DATABASE_URL", "legal_intake.db")
        if db_path.startswith("sqlite:///"):
            db_path = db_path.replace("sqlite:///", "")

        if not Path(db_path).exists():
            return ComponentHealth(
                status=HealthStatus.UNHEALTHY,
                message="Database file not found",
            )

        import sqlite3

        conn = sqlite3.connect(db_path)
        conn.execute("SELECT 1")
        conn.close()
        return ComponentHealth(
            status=HealthStatus.HEALTHY,
            message="Database connection successful",
        )
    except Exception as e:
        return ComponentHealth(
            status=HealthStatus.UNHEALTHY,
            message=f"Database unavailable: {str(e)}",
        )


def check_llm() -> ComponentHealth:
    """Check LLM availability by checking config."""
    try:
        from legal_intake.core.config import settings

        api_key = settings.openai_api_key or settings.nvidia_api_key or settings.groq_api_key
        if api_key:
            return ComponentHealth(
                status=HealthStatus.HEALTHY,
                message="LLM configured",
            )
        return ComponentHealth(
            status=HealthStatus.DEGRADED,
            message="No LLM API key configured",
        )
    except Exception as e:
        return ComponentHealth(
            status=HealthStatus.UNHEALTHY,
            message=f"LLM config error: {str(e)}",
        )


@router.get("/health")
async def health_check() -> dict[str, Any]:
    """Basic health check endpoint."""
    return {
        "status": HealthStatus.HEALTHY,
        "service": "legal-intake-api",
    }


@router.get("/health/ready")
async def readiness_check() -> dict[str, Any]:
    """Readiness check - includes dependency health."""
    db_health = check_database()
    llm_health = check_llm()

    components = {
        "database": {
            "status": db_health.status.value,
            "message": db_health.message,
        },
        "llm": {
            "status": llm_health.status.value,
            "message": llm_health.message,
        },
    }

    if db_health.status == HealthStatus.UNHEALTHY:
        return {
            "status": HealthStatus.UNHEALTHY,
            "service": "legal-intake-api",
            "components": components,
        }

    return {
        "status": HealthStatus.HEALTHY,
        "service": "legal-intake-api",
        "components": components,
    }


@router.get("/health/live")
async def liveness_check() -> dict[str, str]:
    """Liveness check - simple service running check."""
    return {
        "status": "alive",
        "service": "legal-intake-api",
    }


@router.get("/metrics")
async def get_metrics() -> dict[str, Any]:
    """Get performance metrics."""
    from legal_intake.metrics import get_metrics_collector

    collector = get_metrics_collector()
    return {
        "timings": collector.get_all_stats(),
        "counters": collector.get_all_counters(),
    }
