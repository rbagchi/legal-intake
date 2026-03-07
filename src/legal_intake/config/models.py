"""Configuration models for Legal Intake system."""

from pydantic import BaseModel, Field, create_model
from pydantic.functional_validators import model_validator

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


class InterviewConfig(BaseModel):
    """How to conduct the interview."""

    gather_strategy: str = Field(
        default="sequential", description="How to gather fields: sequential, batch, or adaptive"
    )
    review_strategy: str = Field(
        default="confirm", description="How to review: confirm, edit, or skip"
    )
    max_turns_per_field: int = Field(default=3, description="Maximum turns to spend on each field")
    allow_skip: bool = Field(default=False, description="Whether fields can be skipped")


class FieldDefinition(BaseModel):
    """Configuration for a single field in an agent config."""

    name: str = Field(description="Field name")
    type: str = Field(default="string", description="Field type")
    description: str = Field(description="Human-readable description")
    question: str = Field(default="", description="Question to ask user")
    required: bool = Field(default=True, description="Whether field is required")
    enum_values: list[str] | None = Field(default=None, description="Valid values if type is enum")
    extraction_hint: str | None = Field(default=None, description="Hint for extraction")

    @model_validator(mode="before")
    @classmethod
    def normalize_type(cls, data):
        """Normalize type from 'string' to 'str' for compatibility."""
        if isinstance(data, dict) and data.get("type") == "string":
            data["type"] = "str"
        return data


class AgentConfig(BaseModel):
    """Configuration for an agent (phase or domain)."""

    agent_type: str = Field(description="Agent type (contact, classification, domain)")
    name: str | None = Field(default=None, description="Phase or domain name")
    domain: str | None = Field(default=None, description="Domain name if domain agent")
    display_name: str | None = Field(default=None, description="Human-readable display name")
    description: str | None = Field(default=None, description="Description")
    summary: str | None = Field(default=None, description="Short summary for classification")
    system_prompt: str = Field(description="System prompt for the agent")
    fields: list[FieldDefinition] = Field(default_factory=list, description="Fields to collect")
    pre_extract: bool = Field(
        default=True, description="Whether to extract from prior conversation"
    )
    confirmation_prompt: str | None = Field(default=None, description="Confirmation prompt")
    revision_prompt: str | None = Field(default=None, description="Revision prompt")
    next_steps: str | None = Field(default=None, description="Next steps after completion")

    # Phase transition instruction (tells LLM what context to acknowledge and what to ask)
    intro_instruction: str | None = Field(
        default=None, description="Instruction to LLM for phase start (what to acknowledge and ask)"
    )

    # NEW: Interview behavior configuration
    interview_config: InterviewConfig | None = Field(
        default=None, description="Interview behavior configuration"
    )

    # NEW: Interview behavior configuration
    interview_config: InterviewConfig | None = Field(
        default=None, description="Interview behavior configuration"
    )

    # NEW: Interview behavior configuration
    interview_config: InterviewConfig | None = Field(
        default=None, description="Interview behavior configuration"
    )

    @model_validator(mode="before")
    @classmethod
    def set_name_from_agent_type(cls, data):
        """Set name from agent_type if not provided."""
        if isinstance(data, dict) and not data.get("name") and data.get("agent_type"):
            data["name"] = data["agent_type"]
        return data

    @property
    def phase_name(self) -> str:
        """Return phase name (alias for agent_type)."""
        return self.name or self.agent_type

    def build_schema(self) -> type[BaseModel]:
        """Build a Pydantic model from field definitions."""
        field_defs: dict = {}
        for f in self.fields:
            field_type = FIELD_TYPE_MAP.get(f.type, str)
            field_defs[f.name] = (field_type | None, Field(default=None, description=f.description))
        model_name = f"{self.agent_type.capitalize()}Extraction"
        return create_model(model_name, __config__={"extra": "forbid"}, **field_defs)

    def get_field_names(self) -> list[str]:
        """Get list of field names."""
        return [f.name for f in self.fields]
