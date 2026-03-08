"""Agent configuration - decoupled from domain specifics.

Each interview phase is configurable with:
- Target schema (Pydantic model)
- System prompt
- Questions to ask
- Validation rules

Domain classification is delegated to LLM, not string matching.
DumbLLM uses simple matching for tests only.

All configs are loaded from YAML files. This module provides Pydantic models
for type safety and delegation functions for backward compatibility.
"""

from legal_intake.config.models import (
    FIELD_TYPE_MAP,
    DomainDescription,
    DomainPhaseConfig,
    FieldConfig,
    PhaseConfig,
)

# Re-export for backward compatibility
__all__ = [
    "DomainDescription",
    "FieldConfig",
    "PhaseConfig",
    "DomainPhaseConfig",
    "FIELD_TYPE_MAP",
    "get_default_domain",
    "get_domain_descriptions_text",
    "get_phase_config",
    "get_domain_config",
    "get_domain_description",
    "get_all_domains",
    "register_domain_config",
]


def get_default_domain() -> str:
    """Get default domain from YAML config."""
    from legal_intake.config import get_default_domain as config_get_default_domain

    return config_get_default_domain()


def get_domain_descriptions_text() -> str:
    """Get formatted domain descriptions for LLM classification prompt."""
    import logging

    logger = logging.getLogger(__name__)

    try:
        from legal_intake.config import get_all_domain_summaries

        return get_all_domain_summaries()
    except Exception as e:
        logger.error(f"Failed to load domain descriptions: {e}")
        raise


def get_phase_config(phase: str) -> PhaseConfig | None:
    """Get configuration for a phase (delegates to YAML)."""
    import logging

    logger = logging.getLogger(__name__)

    try:
        from legal_intake.config import get_phase_config as yaml_get_phase_config

        config = yaml_get_phase_config(phase)
        if config:
            return PhaseConfig(
                name=config.name or phase,
                system_prompt=config.system_prompt,
                fields=[
                    FieldConfig(
                        name=f.name,
                        description=f.description,
                        question=f.question,
                        required=f.required,
                        type=f.type,
                        enum_values=f.enum_values,
                        extraction_hint=f.extraction_hint,
                    )
                    for f in config.fields
                ],
                confirmation_prompt=config.confirmation_prompt or "Please.",
                revision_prompt=config.revision_prompt or "What would you like to revise?",
            )
    except Exception as e:
        logger.error(f"Failed to load phase config for {phase}: {e}")
        raise
    return None


def get_domain_config(domain: str) -> DomainPhaseConfig | None:
    """Get configuration for a domain-specific phase (delegates to YAML)."""
    import logging

    logger = logging.getLogger(__name__)

    try:
        from legal_intake.config import get_domain_config as yaml_get_domain_config

        config = yaml_get_domain_config(domain)
        if config:
            return DomainPhaseConfig(
                domain=config.domain or domain,
                system_prompt=config.system_prompt,
                fields=[
                    FieldConfig(
                        name=f.name,
                        description=f.description,
                        question=f.question,
                        required=f.required,
                        type=f.type,
                        enum_values=f.enum_values,
                        extraction_hint=f.extraction_hint,
                    )
                    for f in config.fields
                ],
                pre_extract=config.pre_extract,
                next_steps=config.next_steps,
            )
    except Exception as e:
        logger.error(f"Failed to load domain config for {domain}: {e}")
        raise
    return None


def get_domain_description(domain: str) -> DomainDescription | None:
    """Get description for a domain (delegates to YAML)."""
    import logging

    logger = logging.getLogger(__name__)

    try:
        from legal_intake.config import get_domain_info

        info = get_domain_info(domain)
        if info:
            return DomainDescription(
                name=info.name,
                display_name=info.display_name,
                summary=info.summary,
                keywords=[],
            )
    except Exception as e:
        logger.error(f"Failed to load domain description for {domain}: {e}")
        raise
    return None


def get_all_domains() -> list[str]:
    """Get all available domain names (delegates to YAML)."""
    import logging

    logger = logging.getLogger(__name__)

    try:
        from legal_intake.config import get_all_domain_names

        return get_all_domain_names()
    except Exception as e:
        logger.error(f"Failed to load domain list: {e}")
        raise


def register_domain_config(domain: str, config: DomainPhaseConfig) -> None:
    """Register a new domain configuration (no-op, using YAML)."""
    pass
