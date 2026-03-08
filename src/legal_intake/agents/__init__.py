"""ReACT agents for legal intake."""

import warnings
from typing import Any

from legal_intake.agents.base import AgentAction, AgentConfig, AgentResponse, BaseAgent
from legal_intake.agents.hybrid_react_agent import HybridReActAgent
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


class ReActInterviewAgent(HybridReActAgent):
    """DEPRECATED: Use HybridReActAgent instead.

    This class is kept for backward compatibility.
    All new code should use HybridReActAgent directly.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        warnings.warn(
            "ReActInterviewAgent is deprecated. Use HybridReActAgent instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        super().__init__(*args, **kwargs)


__all__ = [
    "BaseAgent",
    "AgentConfig",
    "AgentResponse",
    "AgentAction",
    "HybridReActAgent",  # Primary agent - use this
    "ReActInterviewAgent",  # Deprecated alias
    "StateManager",
    "get_data_key",
    "get_missing_fields",
    "ask_question",
    "validate_field",
    "extract_and_store",
    "update_state_field",
    "transition_phase",
    "get_data_key_for_phase",
]
