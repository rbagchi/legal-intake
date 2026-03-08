"""Hybrid ReAct Interview Agent.

A hybrid approach:
- 3 phases in series (contact → classification → domain) - hard boundaries
- Within each phase, uses ReAct-style tool calling for flexibility

The LLM can choose to:
- Extract fields from user's message
- Ask questions
- Check if ready for review
- Add empathy responses
- Summarize progress
"""

import logging
from contextlib import suppress
from typing import Any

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
from legal_intake.config import (
    get_domain_config,
    get_domain_info,
    get_interview_prompts,
    get_phase_config,
)
from legal_intake.llm.base import BaseLLM, LLMError
from legal_intake.state.conversation import (
    AgentPhase,
    ConversationState,
    get_missing_fields_for_phase,
)
from legal_intake.tools.schema_tools import get_field_requirements


class HybridReActAgent(BaseAgent):
    """Hybrid ReAct agent - 3 phases in series, ReAct within each phase.

    Uses tool-based decision making within each phase while keeping
    the overall 3-phase structure for consistency.
    """

    def get_system_prompt(self, state: ConversationState) -> str:
        """Get the system prompt for current phase."""
        phase = state.get("phase", AgentPhase.CONTACT)
        phase_str = phase.value if isinstance(phase, AgentPhase) else phase

        if phase == AgentPhase.DOMAIN:
            domain = state.get("issue_data", {}).get("legal_domain") or ""
            if domain:
                config = get_domain_config(domain)
                if config:
                    return config.system_prompt

        config = get_phase_config(phase_str)
        if config:
            return config.system_prompt

        return "You are a compassionate legal intake assistant."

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

        self._reviewed_phases: set[AgentPhase] = set()
        self._last_processed_phase: AgentPhase | None = None

    def _load_empathy_config(self):
        prompts = get_interview_prompts()
        return getattr(prompts, "empathy_framework", None)

    async def process_turn(
        self,
        state: ConversationState,
        user_message: str,
    ) -> tuple[ConversationState, AgentResponse]:
        """Process one turn using hybrid approach.

        Uses ReAct-style tool selection within phase boundaries.
        """
        self._state_manager = StateManager(state)
        self.clear_reasoning_trace()

        turn_count = state.get("turn_count", 0)
        if turn_count == 0:
            self._last_emotion_type = ""
            self._acknowledgment_count = 0

        phase = state.get("phase", AgentPhase.CONTACT)

        reviewed_list = state.get("reviewed_phases", [])
        self._reviewed_phases = {
            AgentPhase(p) for p in reviewed_list if p in [e.value for e in AgentPhase]
        }

        # Generate intro on first turn
        if turn_count == 0 and not user_message:
            intro = await self.generate_intro(state, phase)
            if intro:
                messages = state.get("messages", [])
                messages.append({"role": "agent", "content": intro.content})
                state["messages"] = messages
                state["turn_count"] = turn_count + 1
                return state, intro

        self._last_processed_phase = phase

        # Use the hybrid approach: analyze what to do
        action_result = await self._decide_and_act(state, user_message)

        return action_result

    async def _decide_and_act(
        self, state: ConversationState, user_message: str
    ) -> tuple[ConversationState, AgentResponse]:
        """Decide what action to take using tool-like thinking."""

        phase = state.get("phase", AgentPhase.CONTACT)

        # If already complete, just acknowledge
        if phase == AgentPhase.COMPLETE:
            prompts = get_interview_prompts()
            completion_msg = (
                getattr(prompts, "completion_message", None)
                or "Thank you for completing the intake. We'll be in touch soon."
            )
            return state, AgentResponse(
                content=completion_msg,
                action_taken=AgentAction.TRANSITION_PHASE,
                is_complete=True,
            )

        phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)

        # Check if this is a review response (only if waiting for confirmation)
        awaiting_confirmation = state.get("awaiting_review_confirmation", False)
        is_confirmation = awaiting_confirmation and self._is_confirmation(user_message)
        if is_confirmation:
            return await self._handle_confirmation(state, user_message)

        # Check if this is a correction
        is_correction = self._is_correction(user_message)
        if is_correction:
            corrections = self._extract_corrections(user_message, state)
            if corrections:
                return await self._handle_corrections(state, corrections)

        # Get domain for extraction
        domain = state.get("issue_data", {}).get("legal_domain")

        # Extract any fields from user message using LLM
        extracted = {}
        try:
            missing = get_missing_fields_for_phase(state)
            if missing:
                # For DumbLLM compatibility, pass just the user message
                # For real LLM, we could include context for better extraction
                extraction_text = user_message

                extracted = await self.llm.extract_fields(
                    extraction_text,
                    missing,
                    phase_str,
                    domain,
                )
                if extracted:
                    # Auto-derive legal_domain if issue_summary exists but legal_domain doesn't
                    if "issue_summary" in extracted and not extracted.get("legal_domain"):
                        from legal_intake.config.loader import classify_domain_from_text

                        derived = await classify_domain_from_text(
                            extracted["issue_summary"], self.llm
                        )
                        if derived:
                            extracted["legal_domain"] = derived
                            extracted["domain_confirmed"] = False

                    state = self._update_state_with_extracted(state, extracted)
        except LLMError as e:
            logging.warning(f"LLM error in extraction, falling back to simple extraction: {e}")
            extracted = self._extract_fields_from_message(user_message, state)
            if extracted:
                state = self._update_state_with_extracted(state, extracted)
        except Exception as e:
            logging.warning(f"Extraction failed, falling back to simple extraction: {e}")
            extracted = self._extract_fields_from_message(user_message, state)
            if extracted:
                state = self._update_state_with_extracted(state, extracted)

        # Check missing fields
        missing = get_missing_fields_for_phase(state)

        # Detect emotional content and add empathy using LLM
        emotional_state = await self._empathy.detect_emotional_state_async(user_message, self.llm)
        acknowledgment = ""
        if emotional_state and any(emotional_state.values()):
            acknowledgment = self._empathy.generate_acknowledgment(
                user_message,
                emotional_state,
                state.get("issue_data", {}).get("legal_domain"),
                state.get("turn_count", 0),
            )

        # Check if ready for review
        if not missing:
            return await self._generate_review(state, phase, acknowledgment)

        # Ask next question
        return await self._ask_next_question(state, missing, acknowledgment)

    def _is_confirmation(self, message: str) -> bool:
        """Check if message is confirming review."""
        message_lower = message.lower().strip()
        confirm_words = [
            "yes",
            "correct",
            "right",
            "looks good",
            "that's right",
            "yep",
            "sure",
            "ok",
            "okay",
        ]
        return any(message_lower.startswith(w) or w in message_lower for w in confirm_words)

    def _is_correction(self, message: str) -> bool:
        """Check if message contains corrections."""
        message_lower = message.lower()
        correction_words = [
            "actually",
            "wait",
            "no wait",
            "sorry",
            "correction",
            "oops",
            "wrong",
            "not quite",
        ]
        return any(w in message_lower for w in correction_words)

    def _extract_corrections(self, message: str, state: ConversationState) -> dict:
        """Extract field corrections from message."""
        # Simple correction detection
        corrections = {}

        if "name" in message.lower() and (
            "not" in message.lower() or "actually" in message.lower()
        ):
            # Try to extract corrected name
            words = message.split()
            for i, w in enumerate(words):
                if w.lower() in ["is", "not", "actually"] and i + 1 < len(words):
                    # Get the next significant word
                    name_parts = []
                    for j in range(i + 1, min(i + 4, len(words))):
                        wj = words[j].strip(".,!")
                        if wj and wj.lower() not in ["not", "but", "it's"]:
                            name_parts.append(wj)
                    if name_parts:
                        corrections["full_name"] = " ".join(name_parts).title()
                        break

        return corrections

    def _extract_fields_from_message(self, message: str, state: ConversationState) -> dict:
        """Extract field values from user message - handles any order."""
        phase = state.get("phase", AgentPhase.CONTACT)
        phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)
        domain = state.get("issue_data", {}).get("legal_domain")

        missing = get_missing_fields_for_phase(state)
        extracted = {}

        message_lower = message.lower()

        for field_name in missing:
            field_info = get_field_requirements(field_name, phase_str, domain)
            field_type = field_info.get("type", "string")

            if field_type == "enum":
                enum_values = field_info.get("enum_values", [])
                for val in enum_values:
                    if val.lower() in message_lower:
                        extracted[field_name] = val
                        break

            elif field_type == "boolean":
                positive = ["yes", "yep", "sure", "true", "have", "did", "do", "okay"]
                negative = ["no", "nope", "don't", "dont", "didn't", "haven't"]
                words = message_lower.split()
                if any(w in positive for w in words):
                    extracted[field_name] = True
                elif any(w in negative for w in words) and any(w in words for w in positive):
                    pass  # Mixed response
                elif any(w in negative for w in words):
                    extracted[field_name] = False

            else:
                value = self._extract_value_by_field_name(message, field_name, field_info)
                if value:
                    extracted[field_name] = value

        return extracted

    def _extract_value_by_field_name(self, message: str, field_name: str, field_info: dict) -> Any:
        """Extract a value for a specific field from the message."""
        msg_lower = message.lower()

        if "email" in field_name:
            import re

            match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", message)
            if match:
                return match.group()

        if "phone" in field_name or "number" in field_name:
            import re

            match = re.search(r"\d{3}[-.\s]?\d{3}[-.\s]?\d{4}", message)
            if match:
                return match.group().replace("-", "").replace(".", "")

        if "name" in field_name:
            if "my name is" in msg_lower:
                parts = message.split("My name is")
                if len(parts) > 1:
                    name = parts[1].strip().split(".")[0].split(",")[0].strip()
                    return name.title()
            if "i'm " in msg_lower and len(message.split()) < 5:
                parts = message.split("I'm ")
                if len(parts) > 1:
                    name = parts[1].strip().split(".")[0].split(",")[0].strip()
                    return name.title()

        if "amount" in field_name or "deposit" in field_name or "value" in field_name:
            import re

            match = re.search(r"\$?(\d+(?:,\d{3})*(?:\.\d+)?)", message)
            if match:
                return float(match.group(1).replace(",", ""))

        if "state" in field_name:
            states = {
                "california": "California",
                "new york": "New York",
                "texas": "Texas",
                "washington": "Washington",
                "florida": "Florida",
                "illinois": "Illinois",
                "ohio": "Ohio",
                "georgia": "Georgia",
                "north carolina": "North Carolina",
            }
            for state_lower, state_display in states.items():
                if state_lower in msg_lower:
                    return state_display

        return None

    def _update_state_with_extracted(
        self, state: ConversationState, extracted: dict
    ) -> ConversationState:
        """Update state with extracted fields."""
        import re

        from legal_intake.agents.state_manager import update_state_field

        phase = state.get("phase", AgentPhase.CONTACT)
        phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)
        domain = state.get("issue_data", {}).get("legal_domain")

        email_pattern = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

        for field, value in extracted.items():
            if field == "email" and value:
                value_str = str(value).strip().lower()
                if value_str == "email" or not email_pattern.match(value_str):
                    continue

            domain_for_update = domain if phase_str == "domain" else None
            state = update_state_field(state, field, value, domain_for_update)

        return state

    async def _handle_confirmation(
        self, state: ConversationState, user_message: str
    ) -> tuple[ConversationState, AgentResponse]:
        """Handle user's confirmation of review."""
        phase = state.get("phase", AgentPhase.CONTACT)

        # Mark current phase as reviewed
        phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)
        state["reviewed_phases"] = state.get("reviewed_phases", []) + [phase_str]
        self._reviewed_phases.add(phase)
        state["awaiting_review_confirmation"] = False

        # Try to transition - transition_phase will handle checking if we can proceed
        state = transition_phase(state)
        new_phase = state.get("phase", AgentPhase.CONTACT)

        if new_phase == AgentPhase.COMPLETE:
            prompts = get_interview_prompts()
            completion_msg = (
                getattr(prompts, "completion_message", None)
                or "Thank you for completing the intake. We'll be in touch soon."
            )
            return state, AgentResponse(
                content=completion_msg,
                action_taken=AgentAction.TRANSITION_PHASE,
                is_complete=True,
            )

        # Generate intro for new phase
        intro = await self.generate_intro(state, new_phase)
        messages = state.get("messages", [])
        messages.append({"role": "agent", "content": intro.content})
        state["messages"] = messages
        state["turn_count"] = state.get("turn_count", 0) + 1
        return state, intro

    async def _handle_corrections(
        self, state: ConversationState, corrections: dict
    ) -> tuple[ConversationState, AgentResponse]:
        """Handle user corrections to extracted data."""
        state = self._update_state_with_extracted(state, corrections)
        return await self._generate_review(
            state, state.get("phase", AgentPhase.CONTACT), "I've updated that for you. "
        )

    async def _generate_review(
        self,
        state: ConversationState,
        phase: AgentPhase,
        prefix: str = "",
    ) -> tuple[ConversationState, AgentResponse]:
        """Generate review/confirmation for current phase."""
        phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)
        domain = state.get("issue_data", {}).get("legal_domain") or ""

        # Check for emotional content to add empathy
        messages = state.get("messages", [])
        last_user_message = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                last_user_message = msg.get("content", "")
                break

        emotional_state = await self._empathy.detect_emotional_state_async(
            last_user_message, self.llm
        )
        if emotional_state and any(emotional_state.values()) and not prefix:
            turn_count = state.get("turn_count", 0)
            acknowledgment = self._empathy.generate_acknowledgment(
                last_user_message,
                emotional_state,
                domain,
                turn_count,
            )
            if acknowledgment:
                prefix = acknowledgment + "\n\n"

        data_key_map = {
            "contact": "contact_data",
            "classification": "issue_data",
            "domain": "domain_data",
        }
        data_key = data_key_map.get(phase_str, "contact_data")
        data = state.get(data_key, {})

        if phase_str == "domain":
            summary = format_data_summary(data, "domain", domain)
        else:
            summary = format_data_summary(data, phase_str)

        if phase_str == "domain" and domain:
            config = get_domain_config(domain)
        else:
            config = get_phase_config(phase_str)
        confirm_prompt = (
            config.confirmation_prompt
            if config and config.confirmation_prompt
            else "Is this correct?"
        )

        if confirm_prompt and "{domain}" in confirm_prompt and domain:
            domain_info = get_domain_info(domain)
            domain_display = (
                domain_info.display_name if domain_info else domain.replace("_", " ").title()
            )
            confirm_prompt = confirm_prompt.format(domain=domain_display)

        phase_display = phase_str.replace("_", " ")
        response_text = (
            f"{prefix}Let me review your {phase_display}:\n\n{summary}\n\n{confirm_prompt}"
        )

        messages = state.get("messages", [])
        messages.append({"role": "agent", "content": response_text})
        state["messages"] = messages
        state["turn_count"] = state.get("turn_count", 0) + 1
        state["awaiting_review_confirmation"] = True

        return state, AgentResponse(
            content=response_text,
            action_taken=AgentAction.SHOW_REVIEW,
        )

    async def _ask_next_question(
        self,
        state: ConversationState,
        missing: list,
        acknowledgment: str,
    ) -> tuple[ConversationState, AgentResponse]:
        """Ask the next question for a missing field."""
        phase = state.get("phase", AgentPhase.CONTACT)
        phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)
        domain = state.get("issue_data", {}).get("legal_domain")

        if not missing:
            return await self._generate_review(state, phase, acknowledgment)

        next_field = missing[0]
        field_info = get_field_requirements(next_field, phase_str, domain)
        question = field_info.get("question", f"What is your {next_field}?")

        # Enrich question with domain context if applicable
        if domain and "domain" in question.lower():
            domain_info = get_domain_info(domain)
            domain_display = (
                domain_info.display_name if domain_info else domain.replace("_", " ").title()
            )
            question = question.format(domain=domain_display)

        # Enrich with domain extender
        domain_context = state.get("issue_data", {}).get("legal_domain")
        if domain_context:
            question = self._domain_extender.enrich_question(
                question,
                next_field,
                domain_context,
                dict(state),
            )

        # Blend with empathy
        response_text = f"{acknowledgment} {question}" if acknowledgment else question

        messages = state.get("messages", [])
        messages.append({"role": "agent", "content": response_text})
        state["messages"] = messages
        state["turn_count"] = state.get("turn_count", 0) + 1

        return state, AgentResponse(
            content=response_text,
            action_taken=AgentAction.ASK_QUESTION,
        )

    async def generate_intro(self, state: ConversationState, phase: AgentPhase) -> AgentResponse:
        """Generate introduction for a new phase."""
        prompts = get_interview_prompts()
        phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)

        contact_data = state.get("contact_data", {})
        issue_data = state.get("issue_data", {})

        intro_template = None

        # For domain phase, try domain-specific intro first
        if phase_str == "domain":
            domain = issue_data.get("legal_domain", "")
            if domain:
                domain_key = f"domain_{domain}"
                if hasattr(prompts, "phase_intros") and domain_key in prompts.phase_intros:
                    intro_template = prompts.phase_intros[domain_key]

        # Fall back to generic phase intro
        if (
            not intro_template
            and hasattr(prompts, "phase_intros")
            and phase_str in prompts.phase_intros
        ):
            intro_template = prompts.phase_intros[phase_str]

        if not intro_template:
            fallback_key = f"fallback_{phase_str}"
            intro_template = getattr(prompts, fallback_key, None)
            if not intro_template:
                intro_template = getattr(prompts, "fallback_generic", "Let's continue.")
                logging.warning(f"No intro for phase '{phase_str}', using fallback")

        user_name = contact_data.get("full_name", "")

        format_kwargs = {}
        if user_name:
            first_name = user_name.split()[0] if " " in user_name else user_name
            format_kwargs["first_name"] = first_name
            format_kwargs["name"] = first_name

        if phase_str == "domain":
            domain = issue_data.get("legal_domain", "")
            if domain:
                from legal_intake.config.loader import get_domain_info

                domain_info = get_domain_info(domain)
                format_kwargs["domain_display"] = (
                    domain_info.display_name if domain_info else domain.replace("_", " ").title()
                )

                domain_empathy = self._empathy.generate_acknowledgment(
                    "",
                    {"stress": True},
                    domain,
                    state.get("turn_count", 0),
                )
                if domain_empathy:
                    format_kwargs["domain_empathy"] = domain_empathy

        if format_kwargs and "{" in intro_template:
            with suppress(KeyError):
                intro_template = intro_template.format(**format_kwargs)

        if phase_str == "review":
            contact_data = state.get("contact_data", {})
            issue_data = state.get("issue_data", {})
            domain_data = state.get("domain_data", {})
            domain = issue_data.get("legal_domain", "")

            from legal_intake.agents.data_formatter import format_data_summary

            summary_parts = []
            if contact_data:
                summary_parts.append(
                    "CONTACT INFORMATION:\n" + format_data_summary(contact_data, "contact")
                )
            if issue_data:
                summary_parts.append(
                    "ISSUE DETAILS:\n" + format_data_summary(issue_data, "classification")
                )
            if domain_data:
                summary_parts.append(
                    "CASE DETAILS:\n" + format_data_summary(domain_data, "domain", domain)
                )

            full_summary = "\n\n".join(summary_parts)
            intro_template = (
                f"Here's a summary of all the information I've collected:\n\n"
                f"{full_summary}\n\nIs everything correct, or would you like to make any changes?"
            )
            state["awaiting_review_confirmation"] = True

        messages = state.get("messages", [])
        messages.append({"role": "agent", "content": intro_template})
        state["messages"] = messages

        return AgentResponse(
            content=intro_template,
            action_taken=AgentAction.ASK_QUESTION,
        )

    async def should_transition(self, state: ConversationState) -> bool:
        """Check if should transition to next phase."""
        missing = get_missing_fields_for_phase(state)
        if missing:
            return False

        phase = state.get("phase", AgentPhase.CONTACT)
        reviewed = state.get("reviewed_phases", [])
        phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)
        return phase_str in reviewed
