"""Config module for agent configurations."""

from .interview_prompts import get_interview_prompts
from .loader import (
    get_all_domain_descriptions,
    get_all_domain_names,
    get_all_domain_summaries,
    get_classification_agent,
    get_contact_agent,
    get_domain_agent,
    get_domain_config,
    get_domain_description,
    get_domain_descriptions_text,
    get_domain_info,
    get_phase_config,
)

__all__ = [
    "get_all_domain_descriptions",
    "get_all_domain_names",
    "get_all_domain_summaries",
    "get_contact_agent",
    "get_classification_agent",
    "get_domain_agent",
    "get_domain_config",
    "get_domain_description",
    "get_domain_descriptions_text",
    "get_domain_info",
    "get_phase_config",
    "get_interview_prompts",
]
