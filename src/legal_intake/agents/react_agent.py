"""ReACT Interview Agent - Reason + Act + Observe pattern.

A single agent that handles all interview phases using the ReACT pattern.
Config-driven, not separate classes per phase.
Includes review/confirmation steps after each phase.
"""

from legal_intake.agents.base import (
    AgentAction,
    AgentConfig,
    AgentResponse,
    BaseAgent,
)
from legal_intake.agents.data_formatter import format_data_summary
from legal_intake.agents.domain_extender import DomainExtender
from legal_intake.agents.empathy_handler import EmpathyHandler
from legal_intake.agents.state_manager import (
    StateManager,
    transition_phase,
)
from legal_intake.agents.tools import (
    ask_question,
    extract_and_store,
    get_missing_fields,
)
from legal_intake.tools.schema_tools import get_field_requirements
from legal_intake.config import (
    get_default_domain,
    get_domain_config,
    get_domain_description,
    get_domain_info,
    get_interview_prompts,
    get_phase_config,
)
from legal_intake.llm.base import BaseLLM
from legal_intake.state.conversation import (
    AgentPhase,
    ConversationState,
    get_missing_fields_for_phase,
)


PHASE_NAMES = {
    AgentPhase.CONTACT: "contact information",
    AgentPhase.CLASSIFICATION: "issue classification",
    AgentPhase.DOMAIN: "case details",
    AgentPhase.REVIEW: "complete intake",
}

DATA_KEYS = {
    AgentPhase.CONTACT: "contact_data",
    AgentPhase.CLASSIFICATION: "issue_data",
    AgentPhase.DOMAIN: "domain_data",
}


def get_phase_name(phase: AgentPhase) -> str:
    """Get phase display name from config or fallback to defaults."""
    prompts = get_interview_prompts()
    phase_key = phase.value if isinstance(phase, AgentPhase) else phase
    if prompts.phase_names and phase_key in prompts.phase_names:
        return prompts.phase_names[phase_key]
    return PHASE_NAMES.get(phase, phase_key)


def get_data_key(phase: AgentPhase) -> str:
    """Get data key for phase from config or fallback to defaults."""
    prompts = get_interview_prompts()
    phase_key = phase.value if isinstance(phase, AgentPhase) else phase
    if prompts.data_keys and phase_key in prompts.data_keys:
        return prompts.data_keys[phase_key]
    return DATA_KEYS.get(phase, "")


class ReActInterviewAgent(BaseAgent):
    """ReACT agent for legal intake interviews.

    Uses the Reason-Act-Observe pattern:
    1. Reason about what's needed next
    2. Take an action (ask question, validate, store)
    3. Observe the result and continue

    Includes review/confirmation after each phase completes.
    Works with DumbLLM for tests or real LLM for demos.
    """

    def __init__(
        self,
        llm: BaseLLM,
        config: AgentConfig | None = None,
    ) -> None:
        super().__init__(llm, config)
        self._state_manager: StateManager | None = None
        self._domain_extender = DomainExtender(llm)

        empathy_config = self._load_empathy_config()
        self._empathy = EmpathyHandler(empathy_config)

        # Internal review state - tracks which phases have been confirmed
        self._reviewed_phases: set[AgentPhase] = set()
        self._awaiting_review_confirmation: bool = False
        # Track last processed phase for intro detection
        self._last_processed_phase: AgentPhase | None = None

    def _load_empathy_config(self):
        """Load empathy framework config from interview_prompts.yaml."""
        prompts = get_interview_prompts()
        return getattr(prompts, "empathy_framework", None)

    def _get_interview_config(self, phase: AgentPhase):
        """Get interview config for the current phase."""
        from legal_intake.config import get_phase_config, get_domain_config, get_default_domain

        phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)

        if phase_str == "domain":
            domain = get_default_domain()
            config = get_domain_config(domain)
        else:
            config = get_phase_config(phase_str)

        if config and config.interview_config:
            return config.interview_config
        return None

    def _get_next_fields_for_strategy(
        self, missing_fields: list[str], strategy: str | None, state: ConversationState
    ) -> list[str]:
        """Get the next fields to ask about based on gather strategy.

        Args:
            missing_fields: List of missing required fields
            strategy: gather_strategy from config (sequential, batch, adaptive)
            state: Current conversation state

        Returns:
            List of field names to ask about
        """
        if not strategy or strategy == "sequential":
            return missing_fields[:1] if missing_fields else []
        elif strategy == "batch":
            return missing_fields
        elif strategy == "adaptive":
            turn_count = state.get("turn_count", 0)
            if turn_count < 2:
                return missing_fields[:2] if len(missing_fields) >= 2 else missing_fields
            return missing_fields[:1]
        return missing_fields[:1]

    async def process_turn(
        self,
        state: ConversationState,
        user_message: str,
    ) -> tuple[ConversationState, AgentResponse]:
        """Process one conversation turn using ReACT pattern."""
        self._state_manager = StateManager(state)
        self.clear_reasoning_trace()

        turn_count = state.get("turn_count", 0)
        if turn_count == 0:
            self._last_emotion_type = ""
            self._acknowledgment_count = 0

        phase = state.get("phase", AgentPhase.CONTACT)
        self._awaiting_review_confirmation = state.get("awaiting_review_confirmation", False)
        reviewed_list = state.get("reviewed_phases", [])
        self._reviewed_phases = {
            AgentPhase(p) for p in reviewed_list if p in [e.value for e in AgentPhase]
        }

        # Check if this is the first message in a new phase (phase transition)
        # If so, generate a contextual intro response directly
        # Only generate intro if we haven't processed this phase yet AND no user message
        # Don't generate intro if phase is already reviewed (should transition instead)
        phase_in_reviewed = phase.value in state.get("reviewed_phases", [])

        should_generate_intro = (
            (turn_count == 0 or self._is_new_phase_start(state, phase))
            and not user_message
            and not phase_in_reviewed
        )

        if should_generate_intro:
            intro_response = await self._generate_contextual_intro(state, phase)
            if intro_response:
                # Track that we've processed this phase
                self._last_processed_phase = phase
                # Add agent intro to messages
                messages = state.get("messages", [])
                messages.append({"role": "agent", "content": intro_response.content})
                state["messages"] = messages

                # Increment turn count and return the intro
                state["turn_count"] = state.get("turn_count", 0) + 1
                return state, intro_response

        # Track the phase we're about to process
        self._last_processed_phase = phase

        missing_result = get_missing_fields(state)
        self._add_reasoning(
            thought=f"Checking what fields are needed for phase {phase}",
            action="get_missing_fields",
            observation=f"Missing: {missing_result['fields']}",
        )

        if user_message:
            messages = state.get("messages", [])
            messages.append({"role": "user", "content": user_message})
            state["messages"] = messages

            if self._awaiting_review_confirmation:
                state, review_response = await self._handle_review_response(
                    state, user_message, phase
                )
                if review_response:
                    return state, review_response
            else:
                state = await self._extract_and_process(state, user_message)

        # Check if we need to show review
        missing = get_missing_fields_for_phase(state)
        reviewed_phases = state.get("reviewed_phases", [])
        phase_in_reviewed = phase.value in reviewed_phases

        # Check for emotional content before showing review - show empathy first
        messages = state.get("messages", [])
        last_user_message = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                last_user_message = msg.get("content", "")
                break

        domain_context = state.get("issue_data", {}).get("legal_domain")
        emotional_state = self._empathy.detect_emotional_state(last_user_message)

        if (
            not missing
            and not phase_in_reviewed
            and phase not in [AgentPhase.REVIEW, AgentPhase.COMPLETE]
        ):
            # If emotional content detected, generate acknowledgment before review
            if emotional_state and any(emotional_state.values()):
                turn_count = state.get("turn_count", 0)
                acknowledgment = self._empathy.generate_acknowledgment(
                    last_user_message,
                    emotional_state,
                    domain_context,
                    turn_count,
                )
                if acknowledgment:
                    interview_config = self._get_interview_config(phase)
                    review_strategy = (
                        interview_config.review_strategy if interview_config else "confirm"
                    )

                    if review_strategy != "skip":
                        self._awaiting_review_confirmation = True
                        state["awaiting_review_confirmation"] = True

                        # Generate review with acknowledgment
                        summary = format_data_summary(
                            state.get(get_data_key(phase), {}),
                            phase.value,
                            domain_context,
                        )
                        response = (
                            f"{acknowledgment}\n\n"
                            f"Let me review your {get_phase_name(phase)}:\n\n"
                            f"{summary}\n\n"
                            f"Is this correct, or would you like to make any changes?"
                        )
                        messages = state.get("messages", [])
                        messages.append({"role": "agent", "content": response})
                        state["messages"] = messages
                        state["turn_count"] = state.get("turn_count", 0) + 1
                        return state, AgentResponse(
                            content=response,
                            action_taken=AgentAction.SHOW_REVIEW,
                            reasoning=self._get_last_reasoning(),
                        )

            # No emotional content or skip review - proceed normally
            interview_config = self._get_interview_config(phase)
            review_strategy = interview_config.review_strategy if interview_config else "confirm"

            if review_strategy == "skip":
                state["reviewed_phases"] = list(self._reviewed_phases) + [
                    phase.value if isinstance(phase, AgentPhase) else phase
                ]
                if phase == AgentPhase.DOMAIN:
                    state["reviewed_phases"] = state.get("reviewed_phases", []) + [
                        "contact",
                        "classification",
                        "domain",
                    ]
                self._reviewed_phases.add(phase)
            else:
                self._awaiting_review_confirmation = True
                state["awaiting_review_confirmation"] = True
                return self._generate_review_response(state, phase)

        # Check if we can transition
        if await self._can_transition(state):
            state = transition_phase(state)
            self._add_reasoning(
                thought="Phase complete and reviewed, transitioning",
                action="transition_phase",
                observation=f"New phase: {state.get('phase')}",
            )

            # Generate intro for the new phase
            new_phase = state.get("phase", AgentPhase.CONTACT)
            if new_phase not in [AgentPhase.REVIEW, AgentPhase.COMPLETE]:
                intro_response = await self._generate_contextual_intro(state, new_phase)
                if intro_response:
                    self._last_processed_phase = new_phase
                    messages = state.get("messages", [])
                    messages.append({"role": "agent", "content": intro_response.content})
                    state["messages"] = messages
                    state["turn_count"] = state.get("turn_count", 0) + 1
                    return state, intro_response

        # Handle REVIEW phase - show final summary for confirmation
        phase = state.get("phase", AgentPhase.CONTACT)
        if phase == AgentPhase.REVIEW:
            reviewed_phases = state.get("reviewed_phases", [])
            if "review" not in reviewed_phases and not self._awaiting_review_confirmation:
                self._awaiting_review_confirmation = True
                state["awaiting_review_confirmation"] = True
                return self._generate_review_response(state, AgentPhase.REVIEW)
            elif "review" in reviewed_phases and not self._awaiting_review_confirmation:
                state = transition_phase(state)
                self._add_reasoning(
                    thought="Review confirmed, transitioning to complete",
                    action="transition_phase",
                    observation=f"New phase: {state.get('phase')}",
                )

        if state.get("phase") == AgentPhase.COMPLETE:
            domain = state.get("issue_data", {}).get("legal_domain")
            domain_config = get_domain_config(domain) if domain else None
            next_steps = (
                domain_config.next_steps
                if domain_config and hasattr(domain_config, "next_steps")
                else None
            )

            if next_steps:
                return state, AgentResponse(
                    content=next_steps,
                    action_taken=AgentAction.TRANSITION_PHASE,
                    is_complete=True,
                )
            else:
                return state, AgentResponse(
                    content="Thank you for completing the intake. We'll be in touch soon.",
                    action_taken=AgentAction.TRANSITION_PHASE,
                    is_complete=True,
                )

        question_result = ask_question(state)
        question_text = (
            question_result["question"] or "I have all the information I need. Let me review."
        )

        current_phase = state.get("phase", AgentPhase.CONTACT)
        interview_config = self._get_interview_config(current_phase)
        gather_strategy = interview_config.gather_strategy if interview_config else "sequential"

        if gather_strategy == "batch":
            missing = get_missing_fields_for_phase(state)
            if len(missing) > 1:
                additional_fields = missing[1:]
                additional_questions = []
                for field in additional_fields:
                    field_info = get_field_requirements(
                        field,
                        current_phase.value
                        if isinstance(current_phase, AgentPhase)
                        else str(current_phase),
                        None,
                    )
                    additional_questions.append(
                        field_info.get("question", f"What is your {field}?")
                    )
                if additional_questions:
                    question_text = question_text + "\n\n" + "\n\n".join(additional_questions)

        domain_context = state.get("issue_data", {}).get("legal_domain")
        if domain_context:
            field_name = question_result.get("field")
            if field_name:
                question_text = self._domain_extender.enrich_question(
                    question_text,
                    field_name,
                    domain_context,
                    dict(state),
                )

        messages = state.get("messages", [])
        last_user_message = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                last_user_message = msg.get("content", "")
                break

        emotional_state = self._empathy.detect_emotional_state(last_user_message)
        turn_count = state.get("turn_count", 0)

        acknowledgment = self._empathy.generate_acknowledgment(
            last_user_message,
            emotional_state,
            domain_context,
            turn_count,
        )

        response_text = self._empathy.blend_question_with_context(question_text, acknowledgment)

        messages = state.get("messages", [])
        messages.append({"role": "agent", "content": response_text})
        state["messages"] = messages

        state["turn_count"] = state.get("turn_count", 0) + 1
        state["current_question"] = response_text

        return state, AgentResponse(
            content=response_text,
            action_taken=AgentAction.ASK_QUESTION,
            reasoning=self._get_last_reasoning(),
        )

    def _generate_review_response(
        self, state: ConversationState, phase: AgentPhase
    ) -> tuple[ConversationState, AgentResponse]:
        """Generate a review/confirmation response for the current phase."""
        data = state.get(get_data_key(phase), {})

        if phase == AgentPhase.DOMAIN:
            issue_data = state.get("issue_data", {})
            domain = issue_data.get("legal_domain", get_default_domain())
            summary = format_data_summary(data, phase.value, domain)
        else:
            summary = format_data_summary(data, phase.value)

        if phase == AgentPhase.REVIEW:
            # Final review - show all collected data
            contact_data = state.get("contact_data", {})
            issue_data = state.get("issue_data", {})
            domain_data = state.get("domain_data", {})

            domain = issue_data.get("legal_domain", "")
            get_domain_description(domain)

            response = (
                "Here's a summary of all the information I've collected:\n\n"
                f"CONTACT INFORMATION:\n{format_data_summary(contact_data, 'contact')}\n\n"
                f"ISSUE DETAILS:\n{format_data_summary(issue_data, 'classification')}\n\n"
                f"CASE DETAILS:\n{format_data_summary(domain_data, 'domain', domain)}\n\n"
                "Is everything correct, or would you like to make any changes?"
            )
        else:
            response = (
                f"Let me review your {get_phase_name(phase)}:\n\n"
                f"{summary}\n\n"
                f"Is this correct, or would you like to make any changes?"
            )

        state["turn_count"] = state.get("turn_count", 0) + 1
        state["current_question"] = response

        return state, AgentResponse(
            content=response,
            action_taken=AgentAction.ASK_QUESTION,
            reasoning="Reviewing collected data with user",
        )

    async def _can_transition(self, state: ConversationState) -> bool:
        """Check if should transition to next phase."""
        missing = get_missing_fields_for_phase(state)
        if missing:
            return False

        phase = state.get("phase", AgentPhase.CONTACT)
        reviewed = state.get("reviewed_phases", [])
        return phase.value in reviewed

    async def should_transition(self, state: ConversationState) -> bool:
        """Check if should transition to next phase (public interface)."""
        return await self._can_transition(state)

    async def _extract_and_process(
        self,
        state: ConversationState,
        user_message: str,
    ) -> ConversationState:
        """Extract fields from user message and process."""
        phase = state.get("phase", AgentPhase.CONTACT)
        phase_str = phase.value if isinstance(phase, AgentPhase) else phase

        missing = get_missing_fields_for_phase(state)
        if not missing:
            return state

        domain = None
        if phase_str == "domain":
            issue_data = state.get("issue_data", {})
            domain = issue_data.get("legal_domain")

        fields_to_extract = missing.copy()
        extracted = await self.llm.extract_fields(
            user_message, fields_to_extract, phase_str, domain
        )

        self._add_reasoning(
            thought=f"Extracting fields {fields_to_extract} from user message",
            action="extract_fields",
            observation=f"Extracted: {list(extracted.keys())}",
        )

        for field_name, value in extracted.items():
            if value is not None:
                result = extract_and_store(state, field_name, value, domain)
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

    async def _handle_review_response(
        self,
        state: ConversationState,
        user_message: str,
        phase: AgentPhase,
    ) -> tuple[ConversationState, AgentResponse | None]:
        """Handle user response to review confirmation using LLM classification.

        Returns:
            Tuple of (updated_state, optional_response).
            If response is not None, it should be returned immediately.
        """
        data_key = get_data_key(phase)
        current_data = state.get(data_key, {})

        domain = state.get("issue_data", {}).get("legal_domain")

        classification = await self.llm.classify_review_response(
            user_message=user_message,
            phase=phase.value,
            current_data=current_data,
            domain=domain,
        )

        self._add_reasoning(
            thought="Classified user review response",
            action="classify_review_response",
            observation=f"affirmative={classification.is_affirmative}, "
            f"corrections={classification.corrections}",
        )

        if classification.is_affirmative:
            reviewed = list(state.get("reviewed_phases", []))
            if phase.value not in reviewed:
                reviewed.append(phase.value)
            state["reviewed_phases"] = reviewed
            self._awaiting_review_confirmation = False
            state["awaiting_review_confirmation"] = False
            self._add_reasoning(
                thought="User confirmed data is correct",
                action="confirm_review",
                observation=f"Phase {phase.value} reviewed and confirmed",
            )
            return state, None
        elif classification.corrections:
            reviewed = list(state.get("reviewed_phases", []))
            if phase.value in reviewed:
                reviewed.remove(phase.value)
            state["reviewed_phases"] = reviewed

            domain = state.get("issue_data", {}).get("legal_domain")
            for field_name, value in classification.corrections.items():
                result = extract_and_store(state, field_name, value, domain)
                if result["success"]:
                    state = result["new_state"]
                    self._add_reasoning(
                        thought=f"Applied correction for {field_name}",
                        action="apply_correction",
                        observation=f"Updated {field_name}={value}",
                    )

            self._awaiting_review_confirmation = True
            state["awaiting_review_confirmation"] = True
            self._add_reasoning(
                thought="User provided corrections, showing updated review",
                action="revision_request",
                observation=f"Applied corrections: {list(classification.corrections.keys())}",
            )
            state, response = self._generate_review_response(state, phase)
            return state, response
        elif classification.needs_clarification:
            self._add_reasoning(
                thought="User response ambiguous",
                action="needs_clarification",
                observation="Asking for clarification",
            )
            return state, None

        return state, None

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

    def _is_new_phase_start(self, state: ConversationState, current_phase: AgentPhase) -> bool:
        """Check if this is the first turn in a new phase."""
        # Turn 0: first message ever - this is the contact phase start
        messages = state.get("messages", [])
        if not messages:
            return True

        # Check if we've already processed this phase
        # If _last_processed_phase matches current_phase, we're continuing, not starting new
        if self._last_processed_phase == current_phase:
            return False

        # Check if phase has changed since we last processed
        # This indicates a phase transition
        if self._last_processed_phase is not None and self._last_processed_phase != current_phase:
            return True

        # Check if we just transitioned to this phase (phase data is empty but we have messages)
        # This happens when transitioning from one phase to another
        data_key = get_data_key(current_phase)
        phase_data = state.get(data_key, {})

        # If phase data is empty and we have messages, this is likely a new phase
        if not phase_data and len(messages) > 0:
            # But only if we haven't processed this phase yet
            # Check reviewed_phases to see if we've been here before
            reviewed_phases = state.get("reviewed_phases", [])
            if current_phase.value not in reviewed_phases:
                return True

        return False

    async def _generate_contextual_intro(
        self, state: ConversationState, phase: AgentPhase
    ) -> AgentResponse | None:
        """Generate contextual intro for phase transitions using config-driven templates."""
        phase_value = phase.value if isinstance(phase, AgentPhase) else phase

        # Get interview prompts config which contains phase intros
        prompts = get_interview_prompts()

        # Get context data
        contact_data = state.get("contact_data", {})
        issue_data = state.get("issue_data", {})

        # Select appropriate template based on phase
        if phase == AgentPhase.CONTACT:
            template = prompts.phase_intros.get("contact", "")
            intro_text = template.strip()

        elif phase == AgentPhase.CLASSIFICATION:
            template = prompts.phase_intros.get("classification", "")
            # Format with user's name
            name = contact_data.get("full_name", "there")
            first_name = name.split()[0] if " " in name else name
            intro_text = template.format(first_name=first_name).strip()

        elif phase == AgentPhase.DOMAIN:
            domain = issue_data.get("legal_domain", "")
            # Select domain-specific template
            domain_key = f"domain_{domain}"
            template = prompts.phase_intros.get(domain_key, "")

            if not template:
                # Use default domain template
                template = prompts.phase_intros.get("domain_default", "")
                domain_info = get_domain_info(domain)
                domain_display = (
                    domain_info.display_name if domain_info else domain.replace("_", " ").title()
                )
                intro_text = template.format(domain_display=domain_display).strip()
            else:
                intro_text = template.strip()
        else:
            return None

        if intro_text:
            return AgentResponse(
                content=intro_text,
                action_taken=AgentAction.ASK_QUESTION,
                reasoning=f"Generated contextual intro for {phase_value} phase from config",
            )

        return None

    def get_system_prompt(self, state: ConversationState) -> str:
        """Get the system prompt for current phase."""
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
