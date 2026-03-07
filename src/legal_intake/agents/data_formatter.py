"""Data formatter for review displays.

Provides configurable formatting for phase data review.
Makes the agent domain-agnostic by reading formatting from config.
"""

import json

from legal_intake.config import get_phase_config, get_domain_config
from legal_intake.state.conversation import AgentPhase


def format_data_summary(data: dict, phase: str, domain: str | None = None) -> str:
    """Format data for review display using config templates.

    Args:
        data: The data dictionary to format
        phase: The phase name (contact, classification, domain)
        domain: The domain name if phase is 'domain'

    Returns:
        Formatted string for review display
    """
    if phase == "domain" and domain:
        return _format_domain_data(data, domain)
    elif phase in ("contact", "classification"):
        return _format_phase_data(data, phase)

    return json.dumps(data, indent=2)


def _format_phase_data(data: dict, phase: str) -> str:
    """Format data for a standard phase using config template."""
    config = get_phase_config(phase)

    if config and config.review_template:
        return _apply_template(config.review_template, data)

    return _default_phase_format(data, phase)


def _format_domain_data(data: dict, domain: str) -> str:
    """Format data for a domain phase using domain config template."""
    config = get_domain_config(domain)

    if config and config.review_template:
        return _apply_template(config.review_template, data)

    return _default_domain_format(data, domain)


def _apply_template(template: str, data: dict, domain: str | None = None) -> str:
    """Apply a template string with data from dictionary.

    Replaces {field_name} placeholders with values from data.
    Only displays fields that have values (not None).
    Removes lines with unresolved placeholders.
    """
    import re

    result = template

    # Find all placeholders in template
    placeholders = set(re.findall(r"\{(\w+)\}", template))

    # For each placeholder, check if we have a value
    for key in placeholders:
        placeholder = f"{{{key}}}"
        value = data.get(key)

        if value is not None:
            # Replace with actual value
            if isinstance(value, bool):
                display_value = "Yes" if value else "No"
            else:
                display_value = str(value)
            result = result.replace(placeholder, display_value)
        else:
            # Remove the entire line containing this placeholder
            # (it's a line like "Field Name: {field}")
            result = re.sub(rf"^.*{re.escape(key)}.*$", "", result, flags=re.MULTILINE)

    # Clean up empty lines
    lines = [line for line in result.split("\n") if line.strip()]
    return "\n".join(lines)


def _default_phase_format(data: dict, phase: str) -> str:
    """Default formatting when no template is configured."""
    if phase == "contact":
        return (
            f"Name: {data.get('full_name', 'N/A')}\n"
            f"Email: {data.get('email', 'N/A')}\n"
            f"Phone: {data.get('phone', 'N/A')}\n"
            f"Preferred Contact: {data.get('preferred_contact', 'N/A')}"
        )
    elif phase == "classification":
        return f"Issue Summary: {data.get('issue_summary', 'N/A')}\nLegal Domain: {data.get('legal_domain', 'N/A')}"
    return json.dumps(data, indent=2)


def _default_domain_format(data: dict, domain: str) -> str:
    """Default formatting for domain phase when no template is configured.

    Only shows fields that have values (not None).
    """
    config = get_domain_config(domain)
    if config:
        lines = []
        for field in config.fields:
            value = data.get(field.name)
            if value is not None:
                if isinstance(value, bool):
                    display_value = "Yes" if value else "No"
                else:
                    display_value = str(value)
                lines.append(f"{field.description}: {display_value}")
        return "\n".join(lines) if lines else "No details collected yet."
    return json.dumps(data, indent=2)
