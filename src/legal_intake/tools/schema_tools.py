"""Schema tools for agent introspection.

Tools that allow agents to query schema metadata:
- Get required fields for a phase
- Get field requirements and types
- Get next question to ask
"""

from typing import Any

from legal_intake.schemas.agent_config import (
    DomainPhaseConfig,
    FieldConfig,
    PhaseConfig,
    get_domain_config,
    get_phase_config,
)
from legal_intake.state.conversation import (
    CLASSIFICATION_REQUIRED,
    CONTACT_REQUIRED,
    LANDLORD_TENANT_REQUIRED,
    AgentPhase,
    ConversationState,
)


def get_required_fields(phase: str, domain: str | None = None) -> list[str]:
    """Get list of required field names for a phase.

    Args:
        phase: Phase name (contact, classification, domain)
        domain: Domain name if phase is 'domain'

    Returns:
        List of required field names
    """
    if phase == "contact":
        return CONTACT_REQUIRED.copy()
    if phase == "classification":
        return CLASSIFICATION_REQUIRED.copy()
    if phase == "domain" and domain:
        if domain == "landlord_tenant":
            return LANDLORD_TENANT_REQUIRED.copy()
        config = get_domain_config(domain)
        if config:
            return [f.name for f in config.fields if f.required]
        return []
    return []


def get_phase_fields(phase: str, domain: str | None = None) -> list[FieldConfig]:
    """Get field configurations for a phase.

    Args:
        phase: Phase name
        domain: Domain name for domain phase

    Returns:
        List of FieldConfig objects
    """
    if phase == "domain" and domain:
        config = get_domain_config(domain)
        if config:
            return config.fields
        return []

    config = get_phase_config(phase)
    if config:
        return config.fields
    return []


def get_field_requirements(
    field_name: str, phase: str, domain: str | None = None
) -> dict[str, Any]:
    """Get requirements and metadata for a specific field.

    Args:
        field_name: Name of the field
        phase: Phase name
        domain: Domain name for domain phase

    Returns:
        Dict with field metadata (type, required, description, etc.)
    """
    fields = get_phase_fields(phase, domain)
    for field in fields:
        if field.name == field_name:
            return {
                "name": field.name,
                "type": field.type,
                "required": field.required,
                "description": field.description,
                "question": field.question,
                "enum_values": field.enum_values,
                "extraction_hint": field.extraction_hint,
            }
    return {}


def get_next_question(state: ConversationState) -> str | None:
    """Get the next question to ask based on current state.

    Args:
        state: Current conversation state

    Returns:
        Question string or None if all required fields complete
    """
    phase = state.get("phase", AgentPhase.CONTACT)
    domain = state.get("issue_data", {}).get("legal_domain")

    missing = state.get("missing_fields", [])
    if not missing:
        return None

    next_field = missing[0]
    phase_str = phase.value if isinstance(phase, AgentPhase) else phase

    field_info = get_field_requirements(next_field, phase_str, domain)
    return field_info.get("question")


def get_phase_config_for_state(
    state: ConversationState,
) -> PhaseConfig | DomainPhaseConfig | None:
    """Get the appropriate phase config for current state.

    Args:
        state: Current conversation state

    Returns:
        PhaseConfig or DomainPhaseConfig for current phase
    """
    phase = state.get("phase", AgentPhase.CONTACT)

    if phase == AgentPhase.DOMAIN:
        domain = state.get("issue_data", {}).get("legal_domain", "")
        return get_domain_config(domain)

    return get_phase_config(phase.value)


def get_field_extraction_hints(phase: str, domain: str | None = None) -> dict[str, str]:
    """Get extraction hints for all fields in a phase.

    Args:
        phase: Phase name
        domain: Domain name for domain phase

    Returns:
        Dict mapping field names to extraction hints
    """
    fields = get_phase_fields(phase, domain)
    return {f.name: f.extraction_hint for f in fields if f.extraction_hint}


def is_field_valid_for_phase(
    field_name: str, phase: str, domain: str | None = None
) -> bool:
    """Check if a field belongs to a phase.

    Args:
        field_name: Field name to check
        phase: Phase name
        domain: Domain name for domain phase

    Returns:
        True if field belongs to phase
    """
    fields = get_phase_fields(phase, domain)
    return any(f.name == field_name for f in fields)
