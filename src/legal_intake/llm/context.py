"""Context building from conversation state."""

import json
from typing import Any

from legal_intake.state.conversation import ConversationState


def build_context(state: ConversationState) -> str:
    """Build context string from conversation state.

    This extracts relevant information from the conversation state
    to include in LLM prompts.

    Args:
        state: Conversation state dictionary

    Returns:
        Formatted context string for LLM prompts
    """
    parts: list[str] = []

    # Current phase
    phase = state.get("phase")
    if phase:
        parts.append(f"Current phase: {phase}")

    # Turn count
    turn_count = state.get("turn_count", 0)
    parts.append(f"Turn: {turn_count}")

    # Contact data
    contact = state.get("contact_data")
    if contact:
        parts.append(f"Contact: {json.dumps(contact, default=str)}")

    # Issue data
    issue = state.get("issue_data")
    if issue:
        parts.append(f"Issue: {json.dumps(issue, default=str)}")

    # Domain data
    domain = state.get("domain_data")
    if domain:
        parts.append(f"Domain data: {json.dumps(domain, default=str)}")

    # Recent messages (last 4)
    messages = state.get("messages", [])
    if messages:
        recent = messages[-4:] if len(messages) > 4 else messages
        msg_lines: list[str] = []
        for msg in recent:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")[:100]
            msg_lines.append(f"{role}: {content}...")
        if msg_lines:
            parts.append("Recent conversation:\n" + "\n".join(msg_lines))

    return "\n".join(parts) if parts else ""
