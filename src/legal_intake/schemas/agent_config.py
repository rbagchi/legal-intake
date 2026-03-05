"""Agent configuration - decoupled from domain specifics.

Each interview phase is configurable with:
- Target schema (Pydantic model)
- System prompt
- Questions to ask
- Validation rules

Domain classification is delegated to LLM, not string matching.
DumbLLM uses simple matching for tests only.

All configs are loaded from YAML files. This module provides Pydantic models
for type safety and delegation functions for backward compatibility.
"""

from pydantic import BaseModel, Field, create_model

FIELD_TYPE_MAP: dict[str, type] = {
    "str": str,
    "string": str,
    "bool": bool,
    "boolean": bool,
    "int": int,
    "integer": int,
    "float": float,
}


class DomainDescription(BaseModel):
    """Description of a legal domain for LLM classification."""

    name: str = Field(description="Domain identifier")
    display_name: str = Field(description="Human-readable name")
    summary: str = Field(description="Brief description for LLM classification")
    keywords: list[str] = Field(default_factory=list, description="Keywords for DumbLLM fallback")


class FieldConfig(BaseModel):
    """Configuration for a single field in an interview phase."""

    name: str = Field(description="Field name in schema")
    description: str = Field(description="Human-readable description")
    question: str = Field(description="Question to ask user")
    required: bool = Field(default=True, description="Whether field is required")
    type: str = Field(default="str", description="Field type (str, int, float, bool, enum)")
    enum_values: list[str] | None = Field(default=None, description="Valid values if type is enum")
    extraction_hint: str | None = Field(
        default=None, description="Hint for extracting from free text"
    )


class PhaseConfig(BaseModel):
    """Configuration for an interview phase."""

    name: str = Field(description="Phase name (contact, classification, domain)")
    system_prompt: str = Field(description="System prompt for the agent")
    fields: list[FieldConfig] = Field(description="Fields to collect in this phase")
    confirmation_prompt: str = Field(
        default="Please review the information above. Would you like to revise anything?",
        description="Prompt for confirmation",
    )
    revision_prompt: str = Field(
        default="What would you like to revise?",
        description="Prompt when user wants to revise",
    )

    def build_schema(self) -> type[BaseModel]:
        """Build a Pydantic model from field definitions."""
        field_defs: dict = {}
        for f in self.fields:
            field_type = FIELD_TYPE_MAP.get(f.type, str)
            field_defs[f.name] = (field_type | None, Field(default=None, description=f.description))
        model_name = f"{self.name.capitalize()}Extraction"
        return create_model(model_name, __config__={"extra": "forbid"}, **field_defs)


class DomainPhaseConfig(BaseModel):
    """Configuration for domain-specific phase."""

    domain: str = Field(description="Legal domain")
    system_prompt: str = Field(description="System prompt for domain agent")
    fields: list[FieldConfig] = Field(description="Domain-specific fields")
    pre_extract: bool = Field(
        default=True, description="Whether to extract from prior conversation"
    )
    next_steps: str | None = Field(default=None, description="Next steps to show after completion")

    def build_schema(self) -> type[BaseModel]:
        """Build a Pydantic model from field definitions."""
        field_defs: dict = {}
        for f in self.fields:
            field_type = FIELD_TYPE_MAP.get(f.type, str)
            field_defs[f.name] = (field_type | None, Field(default=None, description=f.description))
        model_name = f"{self.domain.replace('_', ' ').title().replace(' ', '')}Extraction"
        return create_model(model_name, __config__={"extra": "forbid"}, **field_defs)


def get_default_domain() -> str:
    """Get default domain from YAML config."""
    from legal_intake.config import get_all_domain_names

    domains = get_all_domain_names()
    return domains[0] if domains else "personal_injury"


def get_domain_descriptions_text() -> str:
    """Get formatted domain descriptions for LLM classification prompt."""
    try:
        from legal_intake.config import get_all_domain_summaries

        return get_all_domain_summaries()
    except Exception:
        return ""


def get_phase_config(phase: str) -> PhaseConfig | None:
    """Get configuration for a phase (delegates to YAML)."""
    try:
        from legal_intake.config import get_phase_config as yaml_get_phase_config

        yaml_config = yaml_get_phase_config(phase)
        if yaml_config:
            return PhaseConfig(
                name=yaml_config.name or phase,
                system_prompt=yaml_config.system_prompt,
                fields=[
                    FieldConfig(
                        name=f.name,
                        description=f.description,
                        question=f.question,
                        required=f.required,
                        type=f.type,
                        enum_values=f.enum_values,
                        extraction_hint=f.extraction_hint,
                    )
                    for f in yaml_config.fields
                ],
                confirmation_prompt=yaml_config.confirmation_prompt
                or "Please review the information above.",
                revision_prompt=yaml_config.revision_prompt or "What would you like to revise?",
            )
    except Exception:
        pass
    return None


def get_domain_config(domain: str) -> DomainPhaseConfig | None:
    """Get configuration for a domain-specific phase (delegates to YAML)."""
    try:
        from legal_intake.config import get_domain_config as yaml_get_domain_config

        yaml_config = yaml_get_domain_config(domain)
        if yaml_config:
            return DomainPhaseConfig(
                domain=yaml_config.domain or domain,
                system_prompt=yaml_config.system_prompt,
                fields=[
                    FieldConfig(
                        name=f.name,
                        description=f.description,
                        question=f.question,
                        required=f.required,
                        type=f.type,
                        enum_values=f.enum_values,
                        extraction_hint=f.extraction_hint,
                    )
                    for f in yaml_config.fields
                ],
                pre_extract=yaml_config.pre_extract,
                next_steps=yaml_config.next_steps if hasattr(yaml_config, "next_steps") else None,
            )
    except Exception:
        pass
    return None


def get_domain_description(domain: str) -> DomainDescription | None:
    """Get description for a domain (delegates to YAML)."""
    try:
        from legal_intake.config import get_domain_info

        info = get_domain_info(domain)
        if info:
            return DomainDescription(
                name=info.name,
                display_name=info.display_name,
                summary=info.summary,
                keywords=[],
            )
    except Exception:
        pass
    return None


def get_all_domains() -> list[str]:
    """Get all available domain names (delegates to YAML)."""
    try:
        from legal_intake.config import get_all_domain_names

        return get_all_domain_names()
    except Exception:
        return []


def register_domain_config(domain: str, config: DomainPhaseConfig) -> None:
    """Register a new domain configuration (no-op, using YAML)."""
    pass
