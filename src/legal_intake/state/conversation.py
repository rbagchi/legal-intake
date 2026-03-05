"""Conversation state management for multi-agent pipeline.

Uses TypedDict for LangGraph compatibility.
"""

from enum import StrEnum
from typing import Annotated, Any

from langgraph.graph import add_messages
from typing_extensions import TypedDict

from legal_intake.schemas.agent_config import get_domain_config

CONTACT_REQUIRED = ["full_name", "email", "phone", "preferred_contact"]
CLASSIFICATION_REQUIRED = ["issue_summary", "legal_domain"]

PHASE_WEIGHTS = {
    "contact": 25,
    "classification": 25,
    "domain": 40,
    "review": 10,
}


class AgentPhase(StrEnum):
    """Phases of the interview pipeline."""

    CONTACT = "contact"
    CLASSIFICATION = "classification"
    DOMAIN = "domain"
    REVIEW = "review"
    COMPLETE = "complete"


class ConversationState(TypedDict, total=False):
    """State passed between agents in the pipeline."""

    session_id: str
    phase: AgentPhase
    turn_count: int
    contact_data: dict[str, Any]
    issue_data: dict[str, Any]
    domain_data: dict[str, Any]
    messages: Annotated[list[dict[str, str]], add_messages]
    quality_score: int
    confidence_score: float
    llm_calls_this_minute: int
    llm_calls_this_session: int
    missing_fields: list[str]
    current_question: str
    revision_mode: bool
    reviewed_phases: list[str]
    awaiting_review_confirmation: bool


def create_initial_state(session_id: str) -> ConversationState:
    """Create initial state for a new session."""
    return ConversationState(
        session_id=session_id,
        phase=AgentPhase.CONTACT,
        turn_count=0,
        contact_data={},
        issue_data={},
        domain_data={},
        messages=[],
        quality_score=75,
        confidence_score=0.0,
        llm_calls_this_minute=0,
        llm_calls_this_session=0,
        missing_fields=[],
        current_question="",
        revision_mode=False,
        reviewed_phases=[],
        awaiting_review_confirmation=False,
    )


def _get_contact_missing(state: ConversationState) -> list[str]:
    """Get missing contact fields."""
    contact_data = state.get("contact_data", {})
    return [f for f in CONTACT_REQUIRED if f not in contact_data]


def _get_classification_missing(state: ConversationState) -> list[str]:
    """Get missing classification fields."""
    issue_data = state.get("issue_data", {})
    return [f for f in CLASSIFICATION_REQUIRED if f not in issue_data]


def _get_domain_missing(state: ConversationState) -> list[str]:
    """Get missing domain-specific fields."""
    domain_data = state.get("domain_data", {})
    domain = state.get("issue_data", {}).get("legal_domain", "")

    domain_config = get_domain_config(domain)
    if not domain_config:
        raise ValueError(f"No domain config found for domain: {domain}")

    required_fields = [f.name for f in domain_config.fields if f.required]
    return [f for f in required_fields if f not in domain_data]


def get_missing_fields_for_phase(state: ConversationState) -> list[str]:
    """Get missing required fields for current phase."""
    phase = state.get("phase", AgentPhase.CONTACT)
    if phase == AgentPhase.CONTACT:
        return _get_contact_missing(state)
    if phase == AgentPhase.CLASSIFICATION:
        return _get_classification_missing(state)
    if phase == AgentPhase.DOMAIN:
        return _get_domain_missing(state)
    if phase in [AgentPhase.REVIEW, AgentPhase.COMPLETE]:
        return []
    return []


def calculate_completion_percent(state: ConversationState) -> float:
    """Calculate completion percentage based on phase progress."""
    phase = state.get("phase", AgentPhase.CONTACT)
    if phase == AgentPhase.COMPLETE:
        return 100.0

    phase_order = [
        AgentPhase.CONTACT,
        AgentPhase.CLASSIFICATION,
        AgentPhase.DOMAIN,
        AgentPhase.REVIEW,
    ]
    current_idx = phase_order.index(phase) if phase in phase_order else 0

    base = sum(PHASE_WEIGHTS.get(p.value, 0) for i, p in enumerate(phase_order) if i < current_idx)

    missing = get_missing_fields_for_phase(state)
    phase_weight = PHASE_WEIGHTS.get(phase.value, 25)

    if phase == AgentPhase.CONTACT:
        total = len(missing) + len(state.get("contact_data", {}))
    else:
        domain = state.get("issue_data", {}).get("legal_domain")
        if domain:
            domain_config = get_domain_config(domain)
            if domain_config:
                total = len(domain_config.fields)
            else:
                total = max(len(missing), 1)
        else:
            total = max(len(missing), 1)

    filled = total - len(missing) if total > 0 else 0
    progress = (filled / total * phase_weight) if total > 0 else 0

    return min(100.0, base + progress)


def state_summary(state: ConversationState) -> str:
    """Generate human-readable state summary."""
    missing = get_missing_fields_for_phase(state)
    return "\n".join(
        [
            f"Session: {state.get('session_id', 'unknown')}",
            f"Phase: {state.get('phase', 'unknown')}",
            f"Turn: {state.get('turn_count', 0)}",
            f"Completion: {calculate_completion_percent(state):.0f}%",
            f"Quality: {state.get('quality_score', 75)}/100",
            f"Missing: {', '.join(missing) or 'none'}",
        ]
    )
