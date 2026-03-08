"""ReACT agents for legal intake."""

from legal_intake.agents.base import AgentAction, AgentConfig, AgentResponse, BaseAgent
from legal_intake.agents.react_agent import ReActInterviewAgent
from legal_intake.agents.state_manager import (
    StateManager,
    get_data_key,
    get_data_key_for_phase,
    transition_phase,
    update_state_field,
)
from legal_intake.agents.tools import (
    ask_question,
    extract_and_store,
    get_missing_fields,
    validate_field,
)

__all__ = [
    "BaseAgent",
    "AgentConfig",
    "AgentResponse",
    "AgentAction",
    "ReActInterviewAgent",
    "StateManager",
    "get_data_key",
    "get_data_key",
    "get_missing_fields",
    "ask_question",
    "validate_field",
    "extract_and_store",
    "update_state_field",
    "transition_phase",
    "get_data_key_for_phase",
]
