"""Pydantic schemas for legal intake."""

from legal_intake.schemas.agent_config import (
    DOMAIN_CONFIGS,
    DOMAIN_DESCRIPTIONS,
    DomainDescription,
    DomainPhaseConfig,
    FieldConfig,
    PhaseConfig,
)
from legal_intake.config import get_domain_config, get_phase_config, get_domain_descriptions_text
from legal_intake.schemas.contact import ContactInfo
from legal_intake.schemas.domain_data import (
    DOMAIN_SCHEMA_MAP,
    DomainData,
    EmploymentLawData,
    FamilyLawData,
    LandlordTenantData,
    PersonalInjuryData,
    get_domain_schema,
)
from legal_intake.schemas.intake import LegalIntake
from legal_intake.schemas.legal_issue import DOMAIN_KEYWORDS, LegalDomain, LegalIssue

__all__ = [
    # Agent config
    "PhaseConfig",
    "FieldConfig",
    "DomainPhaseConfig",
    "DomainDescription",
    "DOMAIN_CONFIGS",
    "DOMAIN_DESCRIPTIONS",
    "get_phase_config",
    "get_domain_config",
    "get_domain_descriptions_text",
    # Schemas
    "ContactInfo",
    "LegalDomain",
    "LegalIssue",
    "DOMAIN_KEYWORDS",
    "LandlordTenantData",
    "FamilyLawData",
    "PersonalInjuryData",
    "EmploymentLawData",
    "DomainData",
    "DOMAIN_SCHEMA_MAP",
    "get_domain_schema",
    "LegalIntake",
]
