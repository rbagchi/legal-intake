"""ReAct tools for LangGraph agent.

These tools are decorated with @tool for use with LangGraph's create_react_agent.
Each tool is a function that the LLM can call to perform actions.
"""

import json
from typing import Any

from legal_intake.agents.empathy_handler import EmpathyHandler
from legal_intake.agents.state_manager import update_state_field
from legal_intake.config import get_domain_config, get_domain_info, get_phase_config
from legal_intake.state.conversation import (
    AgentPhase,
    ConversationState,
    get_missing_fields_for_phase,
)
from legal_intake.tools.schema_tools import get_field_requirements
from legal_intake.tools.validation_tools import sanitize_field_value


def get_react_tools(state: ConversationState):
    """Get tools available to the ReAct agent based on current phase.

    Returns a list of tool functions that the LLM can call.
    This allows the agent to decide what to do rather than hardcoded flow.
    """
    phase = state.get("phase", AgentPhase.CONTACT)
    phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)
    domain = state.get("issue_data", {}).get("legal_domain")

    return [
        get_missing_fields_tool,
        extract_fields_tool,
        check_complete_tool,
        transition_phase_tool,
        summarize_tool,
    ]


def get_missing_fields_tool_impl(state: ConversationState) -> dict[str, Any]:
    """Check what fields are still needed for the current phase.

    Returns a list of missing required fields.
    """
    missing = get_missing_fields_for_phase(state)
    phase = state.get("phase", AgentPhase.CONTACT)
    phase_str = phase.value if isinstance(phase, AgentPhase) else phase

    return {
        "missing_fields": missing,
        "phase": phase_str,
        "count": len(missing),
        "can_proceed": len(missing) == 0,
    }


def extract_fields_tool_impl(
    state: ConversationState,
    user_message: str,
) -> dict[str, Any]:
    """Extract field values from the user's message.

    Analyzes the user's input and extracts any matching field values
    for the current phase. Handles corrections and updates.
    """
    phase = state.get("phase", AgentPhase.CONTACT)
    phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)
    domain = state.get("issue_data", {}).get("legal_domain")

    missing = get_missing_fields_for_phase(state)

    extracted = {}
    user_lower = user_message.lower()

    for field_name in missing:
        field_info = get_field_requirements(field_name, phase_str, domain)
        field_type = field_info.get("type", "string")

        if field_type == "enum":
            enum_values = field_info.get("enum_values", [])
            for val in enum_values:
                if val.lower() in user_lower:
                    extracted[field_name] = val
                    break
        elif field_type == "boolean":
            positive = ["yes", "yep", "sure", "true", "have", "did", "do"]
            negative = ["no", "nope", "don't", "dont", "didn't", "haven't"]
            words = user_lower.split()
            if any(w in positive for w in words):
                extracted[field_name] = True
            elif any(w in negative for w in words):
                extracted[field_name] = False
        else:
            extracted[field_name] = _extract_value_for_field(user_message, field_name, field_info)

    updated_state = state
    for field, value in extracted.items():
        if value is not None:
            domain_for_update = domain if phase_str == "domain" else None
            updated_state = update_state_field(updated_state, field, value, domain_for_update)

    new_missing = get_missing_fields_for_phase(updated_state)

    return {
        "extracted": extracted,
        "previous_missing": missing,
        "remaining_missing": new_missing,
        "all_extracted": len(new_missing) == 0,
    }


def _extract_value_for_field(message: str, field_name: str, field_info: dict) -> Any:
    """Extract a value for a specific field from the message."""
    message_lower = message.lower()

    if "email" in field_name:
        if "@" in message:
            for word in message.split():
                if "@" in word:
                    return word
            return None

    if "phone" in field_name or "number" in field_name:
        import re

        phone_match = re.search(r"\d{3}[-.]?\d{3}[-.]?\d{4}", message)
        if phone_match:
            return phone_match.group()

    if "name" in field_name:
        if "my name is" in message_lower:
            parts = message.split("my name is")
            if len(parts) > 1:
                name = parts[1].strip().split(".")[0].split(",")[0].strip()
                return name.title()
        words = message.split()
        for i, w in enumerate(words):
            if w.lower() in ["is", "named", "call"]:
                if i + 1 < len(words):
                    return words[i + 1].strip().rstrip(".,!").title()

    if "amount" in field_name or "deposit" in field_name:
        import re

        money_match = re.search(r"\$?(\d+(?:,\d{3})*(?:\.\d+)?)", message)
        if money_match:
            return float(money_match.group(1).replace(",", ""))

    if "state" in field_name:
        states = [
            "california",
            "new york",
            "texas",
            "washington",
            "florida",
            "illinois",
            "ohio",
            "georgia",
            "north carolina",
            "michigan",
            "arizona",
            "massachusetts",
        ]
        for state in states:
            if state in message_lower:
                return state.title()

    return None


def check_complete_tool_impl(state: ConversationState) -> dict[str, Any]:
    """Check if the current phase is complete and ready for review.

    Returns whether all required fields are collected.
    """
    missing = get_missing_fields_for_phase(state)
    phase = state.get("phase", AgentPhase.CONTACT)
    phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)

    data_key_map = {
        "contact": "contact_data",
        "classification": "issue_data",
        "domain": "domain_data",
    }
    data_key = data_key_map.get(phase_str, "contact_data")
    collected_data = state.get(data_key, {})

    return {
        "complete": len(missing) == 0,
        "missing_fields": missing,
        "collected_data": collected_data,
        "phase": phase_str,
    }


def transition_phase_tool_impl(state: ConversationState) -> dict[str, Any]:
    """Transition to the next phase.

    Moves from contact -> classification -> domain -> complete.
    Returns the new phase and any transition message.
    """
    from legal_intake.agents.state_manager import transition_phase

    current_phase = state.get("phase", AgentPhase.CONTACT)
    new_state = transition_phase(state)
    new_phase = new_state.get("phase", AgentPhase.CONTACT)
    new_phase_str = new_phase.value if isinstance(new_phase, AgentPhase) else str(new_phase)

    phase_intros = {
        "classification": "Now let me ask about your legal issue.",
        "domain": "Let me gather some details about your case.",
    }

    return {
        "from_phase": current_phase.value
        if isinstance(current_phase, AgentPhase)
        else str(current_phase),
        "to_phase": new_phase_str,
        "transition_complete": new_phase_str not in ["contact", "classification", "domain"],
        "intro": phase_intros.get(new_phase_str, ""),
    }


def summarize_tool_impl(state: ConversationState) -> dict[str, Any]:
    """Summarize what has been collected so far.

    Returns a summary of collected data across all phases.
    """
    contact = state.get("contact_data", {})
    issue = state.get("issue_data", {})
    domain = state.get("domain_data", {})
    phase = state.get("phase", AgentPhase.CONTACT)

    summary_parts = []

    if contact:
        summary_parts.append("Contact: " + ", ".join(f"{k}={v}" for k, v in contact.items() if v))
    if issue:
        summary_parts.append("Issue: " + issue.get("issue_summary", "")[:50])
    if domain:
        domain_keys = list(domain.keys())[:3]
        summary_parts.append("Domain: " + ", ".join(domain_keys))

    return {
        "summary": " | ".join(summary_parts) if summary_parts else "No data collected yet",
        "phase": phase.value if isinstance(phase, AgentPhase) else str(phase),
        "turn_count": state.get("turn_count", 0),
    }


def generate_question_tool_impl(state: ConversationState) -> str:
    """Generate the next question to ask based on missing fields.

    Returns the question text to ask the user.
    """
    missing = get_missing_fields_for_phase(state)
    if not missing:
        return "I have all the information I need. Let me review what we've discussed."

    phase = state.get("phase", AgentPhase.CONTACT)
    phase_str = phase.value if isinstance(phase, AgentPhase) else str(phase)
    domain = state.get("issue_data", {}).get("legal_domain")

    next_field = missing[0]
    field_info = get_field_requirements(next_field, phase_str, domain)

    question = field_info.get("question", f"What is your {next_field}?")

    if "{domain}" in question and domain:
        domain_info = get_domain_info(domain)
        domain_display = (
            domain_info.display_name if domain_info else domain.replace("_", " ").title()
        )
        question = question.format(domain=domain_display)

    return question


def add_empathy_tool_impl(state: ConversationState, user_message: str) -> dict[str, Any]:
    """Generate empathetic acknowledgment if user expresses emotion.

    Checks the user's message for emotional content and generates
    an appropriate empathetic response.
    """
    handler = EmpathyHandler()

    emotional_state = handler.detect_emotional_state(user_message)
    domain = state.get("issue_data", {}).get("legal_domain")
    turn_count = state.get("turn_count", 0)

    acknowledgment = handler.generate_acknowledgment(
        user_message,
        emotional_state,
        domain,
        turn_count,
    )

    return {
        "has_emotion": any(emotional_state.values()),
        "emotions_detected": list(emotional_state.keys()),
        "acknowledgment": acknowledgment,
        "should_acknowledge": bool(acknowledgment),
    }
