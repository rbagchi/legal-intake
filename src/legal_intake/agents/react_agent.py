"""ReACT Interview Agent - Reason + Act + Observe pattern.

A single agent that handles all interview phases using the ReACT pattern.
Config-driven, not separate classes per phase.
Includes review/confirmation steps after each phase.
"""

import json
import random

from legal_intake.agents.base import (
    AgentAction,
    AgentConfig,
    AgentResponse,
    BaseAgent,
)
from legal_intake.agents.domain_extender import DomainExtender
from legal_intake.agents.state_manager import (
    StateManager,
    transition_phase,
)
from legal_intake.agents.tools import (
    ask_question,
    extract_and_store,
    get_missing_fields,
)
from legal_intake.config import (
    get_default_domain,
    get_domain_config,
    get_domain_description,
    get_domain_info,
    get_phase_config,
)
from legal_intake.llm.base import BaseLLM
from legal_intake.state.conversation import (
    AgentPhase,
    ConversationState,
    get_missing_fields_for_phase,
)


class EmpathyMixin:
    """Mixin to add empathy to agent responses."""

    ACKNOWLEDGMENT_PATTERNS = [
        "I understand this must be a difficult time for you.",
        "Thank you for reaching out. I'm here to help you through this.",
        "I can hear the concern in your message, and I want you to know we're here to support you.",
    ]

    VALIDATION_PATTERNS = [
        "That sounds really stressful.",
        "I can understand why you'd be worried about that.",
        "It's completely normal to feel overwhelmed in this situation.",
    ]

    REASSURANCE_PATTERNS = [
        "You've taken the right first step by reaching out.",
        "We'll work through this together.",
        "Our team has helped many people in similar situations.",
    ]

    _last_emotion_type: str = ""
    _acknowledgment_count: int = 0
    _max_acknowledgments_per_conversation: int = 2

    def _detect_emotional_state(self, message: str) -> dict[str, bool]:
        """Detect emotional indicators in user message."""
        indicators = {
            "stress": [
                "worried",
                "stressed",
                "anxious",
                "scared",
                "afraid",
                "nervous",
                "overwhelmed",
                "panicking",
            ],
            "urgency": [
                "urgent",
                "asap",
                "deadline",
                "soon",
                "immediately",
                "next month",
                "expiring",
            ],
            "frustration": [
                "frustrated",
                "angry",
                "tired of",
                "fed up",
                "won't",
                "refusing",
                "ignoring",
            ],
            "confusion": [
                "confused",
                "don't understand",
                "not sure",
                "don't know what",
                "overwhelmed",
                "don't know where",
            ],
            "crisis": [
                "emergency",
                "crisis",
                "desperate",
                "nowhere to go",
                "arrested",
                "first offense",
                "first time ever",
            ],
        }

        detected = {}
        message_lower = message.lower()

        for emotion, keywords in indicators.items():
            if any(kw in message_lower for kw in keywords):
                detected[emotion] = True

        return detected

    def _generate_acknowledgment(
        self,
        user_message: str,
        emotional_state: dict[str, bool],
        domain_context: str | None = None,
        turn_count: int = 0,
    ) -> str:
        """Generate empathetic acknowledgment."""
        if self._acknowledgment_count >= self._max_acknowledgments_per_conversation:
            return ""

        if not emotional_state and not domain_context:
            return ""

        same_emotion_as_last = False
        for emotion in emotional_state:
            if emotion == self._last_emotion_type:
                same_emotion_as_last = True
                break

        if same_emotion_as_last and self._acknowledgment_count > 0:
            return ""

        parts = []

        if emotional_state.get("crisis"):
            parts.append(
                "I can hear that you're in a really difficult situation. "
                "I want you to know that you've taken an important step by "
                "reaching out, and we're here to help you through this."
            )
            self._last_emotion_type = "crisis"
            self._acknowledgment_count += 1
            return " ".join(parts)

        if emotional_state.get("stress"):
            parts.append(random.choice(self.ACKNOWLEDGMENT_PATTERNS))
            parts.append(random.choice(self.VALIDATION_PATTERNS))
            self._last_emotion_type = "stress"
            self._acknowledgment_count += 1
            return " ".join(parts)

        if emotional_state.get("urgency"):
            parts.append(
                "I understand this feels urgent, and I'm going to help you as quickly as I can."
            )
            self._last_emotion_type = "urgency"
            self._acknowledgment_count += 1
            return " ".join(parts)

        if emotional_state.get("frustration"):
            parts.append(random.choice(self.VALIDATION_PATTERNS))
            parts.append("Let me help you find a path forward.")
            self._last_emotion_type = "frustration"
            self._acknowledgment_count += 1
            return " ".join(parts)

        if emotional_state.get("confusion"):
            parts.append(
                "I know this can feel overwhelming - there's a lot to navigate "
                "in these situations. Don't worry, we'll take it step by step."
            )
            self._last_emotion_type = "confusion"
            self._acknowledgment_count += 1
            return " ".join(parts)

        if domain_context and turn_count <= 1:
            domain_name = domain_context.replace("_", " ").title()
            acknowledgment = (
                f"Thank you for reaching out about your {domain_name} matter. I'm here to help you."
            )
            self._last_emotion_type = "domain"
            self._acknowledgment_count += 1
            return acknowledgment

        return ""

    def _generate_initial_acknowledgment(
        self,
        user_message: str,
        domain_context: str | None = None,
    ) -> str:
        """Generate acknowledgment for initial user message before contact phase."""
        if not user_message:
            return ""

        emotional_state = self._detect_emotional_state(user_message)
        return self._generate_acknowledgment(
            user_message, emotional_state, domain_context, turn_count=0
        )

    def _blend_question_with_context(
        self,
        question: str,
        acknowledgment: str,
    ) -> str:
        """Blend acknowledgment and question naturally."""
        if acknowledgment:
            return f"{acknowledgment} {question}"
        return question


def format_data_summary(data: dict, phase: str, domain: str | None = None) -> str:
    """Format data for review display."""
    if phase == "contact":
        return (
            f"Name: {data.get('full_name', 'N/A')}\n"
            f"Email: {data.get('email', 'N/A')}\n"
            f"Phone: {data.get('phone', 'N/A')}\n"
            f"Preferred Contact: {data.get('preferred_contact', 'N/A')}"
        )
    elif phase == "classification":
        domain = domain or data.get("legal_domain", "N/A")
        domain_desc = get_domain_info(domain)
        domain_display = domain_desc.display_name if domain_desc else domain
        return f"Issue Summary: {data.get('issue_summary', 'N/A')}\nLegal Domain: {domain_display}"
    elif phase == "domain":
        domain = domain or get_default_domain()
        domain_config = get_domain_config(domain)
        if domain_config:
            lines = []
            for field in domain_config.fields:
                value = data.get(field.name)
                if isinstance(value, bool):
                    display_value = "Yes" if value else "No"
                elif value is None:
                    display_value = "Not specified"
                else:
                    display_value = str(value)
                lines.append(f"{field.description}: {display_value}")
            return "\n".join(lines)
        return json.dumps(data, indent=2)
    return json.dumps(data, indent=2)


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


class ReActInterviewAgent(BaseAgent, EmpathyMixin):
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
        # Internal review state - tracks which phases have been confirmed
        self._reviewed_phases: set[AgentPhase] = set()
        self._awaiting_review_confirmation: bool = False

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
        if (
            not missing
            and not phase_in_reviewed
            and phase not in [AgentPhase.REVIEW, AgentPhase.COMPLETE]
        ):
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
            return state, AgentResponse(
                content="Thank you for completing the intake. We'll be in touch soon.",
                action_taken=AgentAction.TRANSITION_PHASE,
                is_complete=True,
            )

        question_result = ask_question(state)
        question_text = (
            question_result["question"] or "I have all the information I need. Let me review."
        )

        domain_context = state.get("issue_data", {}).get("legal_domain")
        if domain_context:
            field_name = question_result.get("field")
            if field_name:
                question_text = self._domain_extender.enrich_question(
                    question_text,
                    field_name,
                    domain_context,
                    state,
                )

        messages = state.get("messages", [])
        last_user_message = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                last_user_message = msg.get("content", "")
                break

        emotional_state = self._detect_emotional_state(last_user_message)
        turn_count = state.get("turn_count", 0)

        acknowledgment = self._generate_acknowledgment(
            last_user_message,
            emotional_state,
            domain_context,
            turn_count,
        )

        response_text = self._blend_question_with_context(question_text, acknowledgment)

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
        data = state.get(DATA_KEYS.get(phase, ""), {})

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
                f"Let me review your {PHASE_NAMES.get(phase, 'information')}:\n\n"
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
        data_key = DATA_KEYS.get(phase, "")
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
