"""API module for Legal Intake Agent."""

from legal_intake.api.app import create_app
from legal_intake.api.endpoints import router

__all__ = ["create_app", "router"]
