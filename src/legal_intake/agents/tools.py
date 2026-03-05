"""ReACT tools - wrappers around existing tools for agent use."""

from typing import Any

from legal_intake.agents.state_manager import update_state_field
from legal_intake.schemas.agent_config import get_domain_config, get_domain_description
from legal_intake.state.conversation import (
    AgentPhase,
    ConversationState,
    get_missing_fields_for_phase,
)
from legal_intake.tools.schema_tools import get_field_requirements
from legal_intake.tools.validation_tools import (
    sanitize_field_value,
    validate_field_value,
)


def get_missing_fields(state: ConversationState) -> dict[str, Any]:
    """Get missing required fields for current phase.

    Args:
        state: Current conversation state

    Returns:
        Dict with 'fields' list and 'phase' string
    """
    missing = get_missing_fields_for_phase(state)
    phase = state.get("phase", AgentPhase.CONTACT)
    return {
        "fields": missing,
        "phase": phase.value if isinstance(phase, AgentPhase) else phase,
        "count": len(missing),
    }


def ask_question(state: ConversationState) -> dict[str, Any]:
    """Get the next question to ask.

    Args:
        state: Current conversation state

    Returns:
        Dict with 'question' string and 'field' name
    """
    missing = state.get("missing_fields") or get_missing_fields_for_phase(state)
    if not missing:
        return {"question": None, "field": None}

    next_field = missing[0]
    phase = state.get("phase", AgentPhase.CONTACT)
    phase_str = phase.value if isinstance(phase, AgentPhase) else phase
    domain = state.get("issue_data", {}).get("legal_domain")

    field_info = get_field_requirements(next_field, phase_str, domain)
    question = field_info.get("question", f"What is your {next_field}?")

    # Format template with domain display name if applicable
    if "{domain}" in question and domain:
        domain_desc = get_domain_description(domain)
        domain_display = (
            domain_desc.display_name if domain_desc else domain.replace("_", " ").title()
        )
        question = question.format(domain=domain_display)

    return {
        "question": question,
        "field": next_field,
        "phase": phase_str,
    }


def validate_field(
    state: ConversationState,
    field_name: str,
    value: Any,
) -> dict[str, Any]:
    """Validate a field value.

    Args:
        state: Current conversation state
        field_name: Field to validate
        value: Value to validate

    Returns:
        Dict with 'is_valid' bool and 'error' string
    """
    phase = state.get("phase", AgentPhase.CONTACT)
    phase_str = phase.value if isinstance(phase, AgentPhase) else phase

    sanitized = sanitize_field_value(field_name, value)
    is_valid, error = validate_field_value(field_name, sanitized, phase_str)

    return {
        "is_valid": is_valid,
        "error": error,
        "sanitized_value": sanitized,
        "field": field_name,
    }


def normalize_field_name(field_name: str, domain: str | None = None) -> str:
    """Normalize field name by stripping common prefixes.

    Args:
        field_name: Raw field name from LLM
        domain: Current domain for domain-specific fields

    Returns:
        Normalized field name
    """
    normalized = field_name

    prefixes_to_strip = ("current_", "your_", "my_")
    for prefix in prefixes_to_strip:
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix) :]

    if domain:
        domain_config = get_domain_config(domain)
        if domain_config:
            domain_field_names = {f.name for f in domain_config.fields}
            if normalized in domain_field_names:
                return normalized
            for field in domain_config.fields:
                if field.name.replace("_", " ") in field_name.lower().replace("_", " "):
                    return field.name

    return normalized


def extract_and_store(
    state: ConversationState,
    field_name: str,
    value: Any,
    domain: str | None = None,
) -> dict[str, Any]:
    """Extract, validate, and store a field value.

    Args:
        state: Current conversation state
        field_name: Field to update
        value: Value to store
        domain: Current domain for domain-specific fields

    Returns:
        Dict with 'success' bool, 'error' string, and 'new_state'
    """
    normalized_name = normalize_field_name(field_name, domain)

    validation = validate_field(state, normalized_name, value)

    if not validation["is_valid"]:
        return {
            "success": False,
            "error": validation["error"],
            "field": field_name,
            "new_state": state,
        }

    new_state = update_state_field(state, normalized_name, validation["sanitized_value"], domain)

    return {
        "success": True,
        "error": "",
        "field": normalized_name,
        "new_state": new_state,
    }


REACT_TOOLS = {
    "get_missing_fields": get_missing_fields,
    "ask_question": ask_question,
    "validate_field": validate_field,
    "extract_and_store": extract_and_store,
}
