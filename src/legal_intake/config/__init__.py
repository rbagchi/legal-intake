"""Config module for agent configurations."""

from .interview_prompts import get_interview_prompts
from .loader import get_classification_agent, get_contact_agent, get_domain_agent

__all__ = [
    "get_contact_agent",
    "get_classification_agent",
    "get_domain_agent",
    "get_interview_prompts",
]
