"""Phase fields - get valid fields for each phase."""

from legal_intake.config import get_default_domain, get_domain_config, get_phase_config


def get_fields_for_phase(phase: str, domain: str | None = None) -> list[str]:
    """Get valid field names for a phase.

    Args:
        phase: Phase name (contact, classification, domain, review)
        domain: Optional domain for domain-specific fields

    Returns:
        List of field names valid for the phase
    """
    if phase == "contact":
        config = get_phase_config("contact")
        if config:
            return [f.name for f in config.fields]
        return ["full_name", "email", "phone", "preferred_contact"]

    if phase == "classification":
        config = get_phase_config("classification")
        if config:
            return [f.name for f in config.fields]
        return ["issue_summary", "legal_domain"]

    if phase == "domain":
        domain = domain or get_default_domain()
        config = get_domain_config(domain)
        if config:
            return [f.name for f in config.fields]
        return ["state"]

    if phase == "review":
        all_fields = []
        contact_config = get_phase_config("contact")
        if contact_config:
            all_fields.extend([f.name for f in contact_config.fields])
        classification_config = get_phase_config("classification")
        if classification_config:
            all_fields.extend([f.name for f in classification_config.fields])
        domain = domain or get_default_domain()
        domain_config = get_domain_config(domain)
        if domain_config:
            all_fields.extend([f.name for f in domain_config.fields])
        return all_fields

    return []
