"""ReACT Interview Agent - Reason + Act + Observe pattern.

A single agent that handles all interview phases using the ReACT pattern.
Config-driven, not separate classes per phase.
"""

from legal_intake.agents.base import (
    AgentAction,
    AgentConfig,
    AgentResponse,
    BaseAgent,
)
from legal_intake.agents.state_manager import (
    StateManager,
    transition_phase,
)
from legal_intake.agents.tools import (
    ask_question,
    extract_and_store,
    get_missing_fields,
)
from legal_intake.llm.base import BaseLLM
from legal_intake.schemas.agent_config import (
    get_domain_config,
    get_phase_config,
)
from legal_intake.state.conversation import (
    AgentPhase,
    ConversationState,
    get_missing_fields_for_phase,
)


class ReActInterviewAgent(BaseAgent):
    """ReACT agent for legal intake interviews.

    Uses the Reason-Act-Observe pattern:
    1. Reason about what's needed next
    2. Take an action (ask question, validate, store)
    3. Observe the result and continue

    Works with DumbLLM for tests or real LLM for demos.
    """

    def __init__(
        self,
        llm: BaseLLM,
        config: AgentConfig | None = None,
    ) -> None:
        super().__init__(llm, config)
        self._state_manager: StateManager | None = None

    async def process_turn(
        self,
        state: ConversationState,
        user_message: str,
    ) -> tuple[ConversationState, AgentResponse]:
        """Process one conversation turn using ReACT pattern.

        Args:
            state: Current conversation state
            user_message: User's message

        Returns:
            Tuple of (updated_state, agent_response)
        """
        self._state_manager = StateManager(state)
        self.clear_reasoning_trace()

        missing_result = get_missing_fields(state)
        self._add_reasoning(
            thought=f"Checking what fields are needed for phase {state.get('phase')}",
            action="get_missing_fields",
            observation=f"Missing: {missing_result['fields']}",
        )

        if user_message:
            state = await self._extract_and_process(state, user_message)

        if await self.should_transition(state):
            state = transition_phase(state)
            self._add_reasoning(
                thought="Phase complete, transitioning",
                action="transition_phase",
                observation=f"New phase: {state.get('phase')}",
            )

            if state.get("phase") == AgentPhase.COMPLETE:
                return state, AgentResponse(
                    content="Thank you for completing the intake. We'll be in touch soon.",
                    action_taken=AgentAction.TRANSITION_PHASE,
                    is_complete=True,
                )

            missing_result = get_missing_fields(state)

        question_result = ask_question(state)

        if question_result["question"]:
            response_text = question_result["question"]
        else:
            response_text = "I have all the information I need. Let me review."

        state["turn_count"] = state.get("turn_count", 0) + 1
        state["current_question"] = response_text

        return state, AgentResponse(
            content=response_text,
            action_taken=AgentAction.ASK_QUESTION,
            reasoning=self._get_last_reasoning(),
        )

    async def should_transition(self, state: ConversationState) -> bool:
        """Check if should transition to next phase.

        Args:
            state: Current conversation state

        Returns:
            True if phase is complete
        """
        missing = get_missing_fields_for_phase(state)
        return len(missing) == 0

    async def _extract_and_process(
        self,
        state: ConversationState,
        user_message: str,
    ) -> ConversationState:
        """Extract fields from user message and process.

        Args:
            state: Current state
            user_message: User's message

        Returns:
            Updated state
        """
        phase = state.get("phase", AgentPhase.CONTACT)
        phase_str = phase.value if isinstance(phase, AgentPhase) else phase

        missing = get_missing_fields_for_phase(state)
        if not missing:
            return state

        fields_to_extract = missing.copy()

        extracted = await self.llm.extract_fields(
            user_message, fields_to_extract, phase_str
        )

        self._add_reasoning(
            thought=f"Extracting fields {fields_to_extract} from user message",
            action="extract_fields",
            observation=f"Extracted: {list(extracted.keys())}",
        )

        for field_name, value in extracted.items():
            if value is not None:
                result = extract_and_store(state, field_name, value)
                if result["success"]:
                    state = result["new_state"]
                    self._add_reasoning(
                        thought=f"Validating and storing {field_name}",
                        action="extract_and_store",
                        observation=f"Stored: {field_name}={value}",
                    )
                else:
                    self._add_reasoning(
                        thought=f"Validation failed for {field_name}",
                        action="extract_and_store",
                        observation=f"Error: {result['error']}",
                    )

        return state

    def _get_last_reasoning(self) -> str:
        """Get the last reasoning step as a string."""
        if self._reasoning_trace:
            last = self._reasoning_trace[-1]
            return (
                f"Thought: {last['thought']}\n"
                f"Action: {last['action']}\n"
                f"Observation: {last['observation']}"
            )
        return ""

    def get_system_prompt(self, state: ConversationState) -> str:
        """Get the system prompt for current phase.

        Args:
            state: Current conversation state

        Returns:
            System prompt string
        """
        phase = state.get("phase", AgentPhase.CONTACT)
        phase_str = phase.value if isinstance(phase, AgentPhase) else phase

        if phase == AgentPhase.DOMAIN:
            domain = state.get("issue_data", {}).get("legal_domain", "")
            config = get_domain_config(domain)
            if config:
                return config.system_prompt

        config = get_phase_config(phase_str)
        if config:
            return config.system_prompt

        return "You are a helpful legal intake assistant."
