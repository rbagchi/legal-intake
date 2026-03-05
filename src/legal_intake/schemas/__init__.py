"""Pydantic schemas for legal intake."""

from legal_intake.schemas.agent_config import (
    DomainDescription,
    DomainPhaseConfig,
    FieldConfig,
    PhaseConfig,
    get_default_domain,
    get_domain_config,
    get_phase_config,
)
from legal_intake.schemas.contact import ContactInfo
from legal_intake.schemas.intake import LegalIntake
from legal_intake.schemas.legal_issue import LegalIssue

__all__ = [
    # Agent config
    "PhaseConfig",
    "FieldConfig",
    "DomainPhaseConfig",
    "DomainDescription",
    "get_default_domain",
    "get_phase_config",
    "get_domain_config",
    # Schemas
    "ContactInfo",
    "LegalIssue",
    "LegalIntake",
]
