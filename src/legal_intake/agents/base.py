"""Base agent interface for ReACT agents."""

from abc import ABC, abstractmethod
from enum import StrEnum
from typing import Any

from pydantic import BaseModel

from legal_intake.llm.base import BaseLLM
from legal_intake.state.conversation import ConversationState


class AgentAction(StrEnum):
    """Actions the agent can take."""

    GET_MISSING = "get_missing_fields"
    ASK_QUESTION = "ask_question"
    VALIDATE_FIELD = "validate_field"
    EXTRACT_AND_STORE = "extract_and_store"
    TRANSITION_PHASE = "transition_phase"
    SHOW_REVIEW = "show_review"
    RESPOND = "respond"


class AgentConfig(BaseModel):
    """Configuration for a ReACT agent."""

    max_turns: int = 50
    max_iterations_per_turn: int = 5
    enable_reasoning_trace: bool = False


class AgentResponse(BaseModel):
    """Response from processing a turn."""

    content: str
    action_taken: AgentAction = AgentAction.RESPOND
    reasoning: str = ""
    tool_result: dict[str, Any] | None = None
    should_transition: bool = False
    is_complete: bool = False


class BaseAgent(ABC):
    """Abstract base class for interview agents."""

    def __init__(
        self,
        llm: BaseLLM,
        config: AgentConfig | None = None,
    ) -> None:
        self.llm = llm
        self.config = config or AgentConfig()
        self._reasoning_trace: list[dict[str, Any]] = []

    @abstractmethod
    async def process_turn(
        self,
        state: ConversationState,
        user_message: str,
    ) -> tuple[ConversationState, AgentResponse]:
        """Process one conversation turn.

        Args:
            state: Current conversation state
            user_message: User's message

        Returns:
            Tuple of (updated_state, agent_response)
        """
        pass

    @abstractmethod
    async def should_transition(self, state: ConversationState) -> bool:
        """Check if should transition to next phase.

        Args:
            state: Current conversation state

        Returns:
            True if phase is complete and should transition
        """
        pass

    def get_reasoning_trace(self) -> list[dict[str, Any]]:
        """Get the reasoning trace for debugging."""
        return self._reasoning_trace.copy()

    def clear_reasoning_trace(self) -> None:
        """Clear the reasoning trace."""
        self._reasoning_trace.clear()

    def _add_reasoning(self, thought: str, action: str, observation: str) -> None:
        """Add a reasoning step to the trace."""
        if self.config.enable_reasoning_trace:
            self._reasoning_trace.append(
                {
                    "thought": thought,
                    "action": action,
                    "observation": observation,
                }
            )
