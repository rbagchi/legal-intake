"""State management utilities for agents."""

from copy import deepcopy
from typing import Any

from legal_intake.config import get_domain_config, get_interview_prompts
from legal_intake.config.loader import ConfigError
from legal_intake.state.conversation import (
    AgentPhase,
    ConversationState,
    get_missing_fields_for_phase,
)

CONTACT_FIELDS = {"full_name", "email", "phone", "preferred_contact"}
CLASSIFICATION_FIELDS = {"issue_summary", "legal_domain"}


def get_data_key(phase: AgentPhase) -> str:
    """Get data key for phase from config.

    Raises:
        ConfigError: If data_keys not configured for core phases (contact/classification/domain)
    """
    prompts = get_interview_prompts()
    phase_key = phase.value if isinstance(phase, AgentPhase) else phase

    # Core phases must be in config
    core_phases = {"contact", "classification", "domain"}
    if phase_key in core_phases:
        if not prompts.data_keys or phase_key not in prompts.data_keys:
            raise ConfigError(
                f"data_keys not configured in interview_prompts.yaml for phase '{phase_key}'. "
                f"Add 'data_keys' mapping with keys: contact, classification, domain"
            )
        return prompts.data_keys[phase_key]

    # Non-core phases use sensible defaults (no config needed)
    fallback = {
        AgentPhase.REVIEW: "review_data",
        AgentPhase.COMPLETE: "complete_data",
    }
    return fallback.get(phase, "unknown_data")


def get_data_key_for_field(
    field_name: str, domain: str | None = None, state: ConversationState | None = None
) -> str:
    """Get the data key for a field based on which phase it belongs to.

    Args:
        field_name: Name of the field
        domain: Current domain for domain-specific fields
        state: Current conversation state (used to derive domain if not provided)

    Returns:
        Key name for storing field data
    """
    if field_name in CLASSIFICATION_FIELDS:
        return "issue_data"
    if field_name in CONTACT_FIELDS:
        return "contact_data"

    resolved_domain = domain
    if not resolved_domain and state:
        resolved_domain = state.get("issue_data", {}).get("legal_domain")

    if resolved_domain:
        domain_config = get_domain_config(resolved_domain)
        if domain_config:
            domain_field_names = {f.name for f in domain_config.fields}
            if field_name in domain_field_names:
                return "domain_data"

    return "contact_data"


def get_data_key_for_phase(phase: AgentPhase) -> str:
    """Get the data key for a phase.

    Args:
        phase: Current phase

    Returns:
        Key name for storing phase data
    """
    phase_keys = {
        AgentPhase.CONTACT: "contact_data",
        AgentPhase.CLASSIFICATION: "issue_data",
        AgentPhase.DOMAIN: "domain_data",
    }
    return phase_keys.get(phase, "contact_data")


def update_state_field(
    state: ConversationState,
    field_name: str,
    value: Any,
    domain: str | None = None,
) -> ConversationState:
    """Update a field in the conversation state.

    Creates a new state object (immutable pattern).

    Args:
        state: Current state
        field_name: Field to update
        value: New value
        domain: Current domain for domain-specific fields

    Returns:
        New state with updated field
    """
    new_state = deepcopy(state)
    data_key = get_data_key_for_field(field_name, domain, new_state)

    data = dict(new_state.get(data_key, {}))
    data[field_name] = value
    new_state[data_key] = data  # type: ignore[assignment]

    missing = get_missing_fields_for_phase(new_state)
    new_state["missing_fields"] = missing

    return new_state


def transition_phase(state: ConversationState) -> ConversationState:
    """Transition to the next phase.

    Args:
        state: Current state

    Returns:
        New state with updated phase
    """
    new_state = deepcopy(state)
    current_phase = state.get("phase", AgentPhase.CONTACT)

    phase_order = [
        AgentPhase.CONTACT,
        AgentPhase.CLASSIFICATION,
        AgentPhase.DOMAIN,
        AgentPhase.REVIEW,
        AgentPhase.COMPLETE,
    ]

    current_idx = phase_order.index(current_phase) if current_phase in phase_order else 0

    if current_idx < len(phase_order) - 1:
        new_state["phase"] = phase_order[current_idx + 1]

    missing = get_missing_fields_for_phase(new_state)
    new_state["missing_fields"] = missing

    return new_state


class StateManager:
    """Manages conversation state for an agent."""

    def __init__(self, initial_state: ConversationState) -> None:
        self._state = initial_state

    @property
    def state(self) -> ConversationState:
        """Get current state."""
        return self._state

    def update_field(self, field_name: str, value: Any) -> None:
        """Update a field in the current phase."""
        self._state = update_state_field(self._state, field_name, value)

    def transition(self) -> bool:
        """Transition to next phase if current is complete.

        Returns:
            True if transitioned, False otherwise
        """
        missing = get_missing_fields_for_phase(self._state)
        if not missing:
            self._state = transition_phase(self._state)
            return True
        return False

    def get_missing_fields(self) -> list[str]:
        """Get missing required fields for current phase."""
        return get_missing_fields_for_phase(self._state)

    def is_complete(self) -> bool:
        """Check if entire interview is complete."""
        return self._state.get("phase") == AgentPhase.COMPLETE
