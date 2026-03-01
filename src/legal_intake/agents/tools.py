"""ReACT tools - wrappers around existing tools for agent use."""

from typing import Any

from legal_intake.agents.state_manager import update_state_field
from legal_intake.schemas.agent_config import get_domain_description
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


def extract_and_store(
    state: ConversationState,
    field_name: str,
    value: Any,
) -> dict[str, Any]:
    """Extract, validate, and store a field value.

    Args:
        state: Current conversation state
        field_name: Field to update
        value: Value to store

    Returns:
        Dict with 'success' bool, 'error' string, and 'new_state'
    """
    validation = validate_field(state, field_name, value)

    if not validation["is_valid"]:
        return {
            "success": False,
            "error": validation["error"],
            "field": field_name,
            "new_state": state,
        }

    new_state = update_state_field(state, field_name, validation["sanitized_value"])

    return {
        "success": True,
        "error": "",
        "field": field_name,
        "new_state": new_state,
    }


REACT_TOOLS = {
    "get_missing_fields": get_missing_fields,
    "ask_question": ask_question,
    "validate_field": validate_field,
    "extract_and_store": extract_and_store,
}
