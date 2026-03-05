"""LangGraph StateGraph pipeline for legal intake.

Orchestrates the interview phases using LangGraph:
- CONTACT -> CLASSIFICATION -> DOMAIN -> REVIEW -> COMPLETE

Each phase is a node that uses ReActInterviewAgent.
"""

from typing import Any

from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph

from legal_intake.agents.base import AgentConfig, AgentResponse
from legal_intake.agents.react_agent import ReActInterviewAgent
from legal_intake.llm.base import BaseLLM
from legal_intake.schemas.agent_config import get_domain_config
from legal_intake.state.conversation import (
    CLASSIFICATION_REQUIRED,
    CONTACT_REQUIRED,
    AgentPhase,
    ConversationState,
    create_initial_state,
)


def _get_missing_contact(state: ConversationState) -> list[str]:
    """Get missing contact fields."""
    contact_data = state.get("contact_data", {})
    return [f for f in CONTACT_REQUIRED if f not in contact_data]


def _get_missing_classification(state: ConversationState) -> list[str]:
    """Get missing classification fields."""
    issue_data = state.get("issue_data", {})
    return [f for f in CLASSIFICATION_REQUIRED if f not in issue_data]


def _get_missing_domain(state: ConversationState) -> list[str]:
    """Get missing domain-specific fields."""
    domain_data = state.get("domain_data", {})
    domain = state.get("issue_data", {}).get("legal_domain", "")

    domain_config = get_domain_config(domain)
    if not domain_config:
        raise ValueError(f"No domain config found for domain: {domain}")

    required_fields = [f.name for f in domain_config.fields if f.required]
    return [f for f in required_fields if f not in domain_data]


def _get_missing_for_phase(state: ConversationState, phase: AgentPhase) -> list[str]:
    """Get missing fields for a specific phase."""
    if phase == AgentPhase.CONTACT:
        return _get_missing_contact(state)
    if phase == AgentPhase.CLASSIFICATION:
        return _get_missing_classification(state)
    if phase == AgentPhase.DOMAIN:
        return _get_missing_domain(state)
    return []


def create_intake_pipeline(llm: BaseLLM, config: AgentConfig | None = None) -> CompiledStateGraph:
    """Create the intake pipeline graph.

    Args:
        llm: LLM instance (DumbLLM for tests, real LLM for production)
        config: Optional agent configuration

    Returns:
        Compiled StateGraph ready for execution
    """
    _ = ReActInterviewAgent(llm, config)

    def contact_node(state: ConversationState) -> dict[str, Any]:
        new_state = dict(state)
        new_state["phase"] = AgentPhase.CONTACT
        return new_state

    def classification_node(state: ConversationState) -> dict[str, Any]:
        new_state = dict(state)
        new_state["phase"] = AgentPhase.CLASSIFICATION
        return new_state

    def domain_node(state: ConversationState) -> dict[str, Any]:
        new_state = dict(state)
        new_state["phase"] = AgentPhase.DOMAIN
        return new_state

    def review_node(state: ConversationState) -> dict[str, Any]:
        new_state = dict(state)
        new_state["phase"] = AgentPhase.REVIEW
        return new_state

    def complete_node(state: ConversationState) -> dict[str, Any]:
        new_state = dict(state)
        new_state["phase"] = AgentPhase.COMPLETE
        return new_state

    def route_from_contact(state: ConversationState) -> str:
        missing = _get_missing_for_phase(state, AgentPhase.CONTACT)
        return "classification" if not missing else "contact"

    def route_from_classification(state: ConversationState) -> str:
        missing = _get_missing_for_phase(state, AgentPhase.CLASSIFICATION)
        return "domain" if not missing else "classification"

    def route_from_domain(state: ConversationState) -> str:
        missing = _get_missing_for_phase(state, AgentPhase.DOMAIN)
        return "review" if not missing else "domain"

    def route_from_review(state: ConversationState) -> str:
        return "complete"

    builder: StateGraph = StateGraph(ConversationState)  # type: ignore[arg-type]

    builder.add_node("contact", contact_node)
    builder.add_node("classification", classification_node)
    builder.add_node("domain", domain_node)
    builder.add_node("review", review_node)
    builder.add_node("complete", complete_node)

    builder.add_conditional_edges("contact", route_from_contact)
    builder.add_conditional_edges("classification", route_from_classification)
    builder.add_conditional_edges("domain", route_from_domain)
    builder.add_conditional_edges("review", route_from_review)
    builder.add_edge("complete", END)

    builder.set_entry_point("contact")

    return builder.compile()


class IntakePipeline:
    """High-level interface for running the intake pipeline."""

    def __init__(self, llm: BaseLLM, config: AgentConfig | None = None) -> None:
        self.llm = llm
        self.config = config or AgentConfig()
        self.agent = ReActInterviewAgent(llm, self.config)
        self.graph = create_intake_pipeline(llm, self.config)

    async def process_message(
        self,
        state: ConversationState,
        user_message: str,
    ) -> tuple[ConversationState, AgentResponse]:
        """Process a user message through the pipeline.

        Args:
            state: Current conversation state
            user_message: User's message

        Returns:
            Tuple of (updated_state, agent_response)
        """
        return await self.agent.process_turn(state, user_message)

    async def run_to_completion(
        self,
        state: ConversationState,
        messages: list[str],
    ) -> ConversationState:
        """Run pipeline with a list of messages until completion.

        Args:
            state: Initial state
            messages: List of user messages

        Returns:
            Final state after processing all messages
        """
        current_state = state
        for msg in messages:
            current_state, _ = await self.agent.process_turn(current_state, msg)
        return current_state

    def get_state_summary(self, state: ConversationState) -> dict[str, Any]:
        """Get a summary of the current state.

        Args:
            state: Current state

        Returns:
            Dict with phase, completion %, missing fields
        """
        from legal_intake.state.conversation import calculate_completion_percent

        phase = state.get("phase", AgentPhase.CONTACT)
        missing = _get_missing_for_phase(state, phase)

        return {
            "phase": phase.value if isinstance(phase, AgentPhase) else phase,
            "completion_percent": calculate_completion_percent(state),
            "missing_fields": missing,
            "turn_count": state.get("turn_count", 0),
        }


async def run_intake(
    session_id: str,
    llm: BaseLLM,
    initial_message: str | None = None,
    config: AgentConfig | None = None,
) -> ConversationState:
    """Run a complete intake session.

    Convenience function for starting a new session.

    Args:
        session_id: Unique session identifier
        llm: LLM instance
        initial_message: Optional first message from user
        config: Optional agent configuration

    Returns:
        Initial state (caller should use IntakePipeline for multi-turn)
    """
    state = create_initial_state(session_id)
    pipeline = IntakePipeline(llm, config)

    if initial_message:
        state, _ = await pipeline.process_message(state, initial_message)

    return state
