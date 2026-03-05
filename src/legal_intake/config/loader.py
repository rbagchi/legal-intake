"""Agent configuration loader from YAML files."""

import logging
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, create_model, model_validator

logger = logging.getLogger(__name__)

FIELD_TYPE_MAP: dict[str, type] = {
    "string": str,
    "str": str,
    "boolean": bool,
    "bool": bool,
    "integer": int,
    "int": int,
    "float": float,
}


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


class InterviewPromptsConfig(BaseModel):
    """Configuration for interview loop prompts."""

    prompts: dict[str, str] = Field(default_factory=dict, description="Interview prompts")
    classification_prompts: dict[str, str] = Field(
        default_factory=dict, description="Classification prompts"
    )
    contact_prompts: dict[str, str] = Field(default_factory=dict, description="Contact prompts")


_config_dir: Path | None = None
_contact_config: AgentConfig | None = None
_classification_config: AgentConfig | None = None
_domain_configs: dict[str, AgentConfig] = {}
_interview_prompts: InterviewPromptsConfig | None = None


def _get_config_dir() -> Path:
    """Get the config directory path."""
    global _config_dir
    if _config_dir is None:
        _config_dir = Path(__file__).parent / "agents"
    return _config_dir


def _load_yaml(filename: str) -> dict[str, Any]:
    """Load a YAML file."""
    path = _get_config_dir() / filename
    if not path.exists():
        logger.warning(f"Config file not found: {path}")
        return {}
    with open(path) as f:
        return yaml.safe_load(f) or {}


def get_contact_agent() -> AgentConfig:
    """Get contact phase agent config."""
    global _contact_config
    if _contact_config is None:
        data = _load_yaml("contact.yaml")
        _contact_config = AgentConfig(**data)
    return _contact_config


def get_classification_agent() -> AgentConfig:
    """Get classification phase agent config."""
    global _classification_config
    if _classification_config is None:
        data = _load_yaml("classification.yaml")
        _classification_config = AgentConfig(**data)
    return _classification_config


def get_domain_agent(domain: str) -> AgentConfig | None:
    """Get domain-specific agent config."""
    global _domain_configs
    if domain not in _domain_configs:
        data = _load_yaml(f"domains/{domain}.yaml")
        if data:
            data["agent_type"] = "domain"
            _domain_configs[domain] = AgentConfig(**data)
        else:
            logger.warning(f"No config found for domain: {domain}")
            return None
    return _domain_configs.get(domain)


def get_interview_prompts() -> InterviewPromptsConfig:
    """Get interview prompts config."""
    global _interview_prompts
    if _interview_prompts is None:
        data = _load_yaml("interview_prompts.yaml")
        _interview_prompts = InterviewPromptsConfig(**data)
    return _interview_prompts


def get_all_domain_names() -> list[str]:
    """Get list of all available domain names."""
    domains_dir = _get_config_dir() / "domains"
    if not domains_dir.exists():
        return []
    return [p.stem for p in domains_dir.glob("*.yaml")]


def reload_configs() -> None:
    """Reload all configs (useful for testing)."""
    global _contact_config, _classification_config, _domain_configs, _interview_prompts
    _contact_config = None
    _classification_config = None
    _domain_configs = {}
    _interview_prompts = None


def _get_config_root() -> Path:
    """Get the config root directory path."""
    return Path(__file__).parent


def get_domain_description(domain: str) -> dict[str, Any] | None:
    """Get domain description from domains.yaml."""
    root = _get_config_root()
    domains_path = root / "domains.yaml"
    if not domains_path.exists():
        return None
    with open(domains_path) as f:
        data = yaml.safe_load(f) or {}
    return data.get("domains", {}).get(domain)


class DomainDescription:
    """Simple domain description object."""

    def __init__(self, name: str, display_name: str, summary: str = ""):
        self.name = name
        self.display_name = display_name
        self.summary = summary


def get_domain_info(domain: str) -> DomainDescription | None:
    """Get domain info as an object."""
    config = get_domain_agent(domain)
    if config:
        return DomainDescription(
            name=domain,
            display_name=config.display_name or domain.replace("_", " ").title(),
            summary=config.summary or "",
        )
    return None


def get_all_domain_descriptions() -> dict[str, dict[str, Any]]:
    """Get all domain descriptions from domains.yaml."""
    root = _get_config_root()
    domains_path = root / "domains.yaml"
    if not domains_path.exists():
        return {}
    with open(domains_path) as f:
        data = yaml.safe_load(f) or {}
    return data.get("domains", {})


def get_domain_descriptions_text() -> str:
    """Get formatted domain descriptions for LLM classification prompt."""
    domains = get_all_domain_descriptions()
    lines = []
    for name, desc in domains.items():
        lines.append(f"- {name}: {desc.get('summary', '').strip()}")
    return "\n".join(lines)


def get_domain_config(domain: str) -> AgentConfig | None:
    """Get domain-specific config (alias for get_domain_agent for compatibility)."""
    return get_domain_agent(domain)


def get_all_domain_summaries() -> str:
    """Get formatted domain summaries for classification."""
    domains = get_all_domain_names()
    lines = []
    for name in sorted(domains):
        config = get_domain_agent(name)
        if config and config.summary:
            lines.append(f"- {name}: {config.summary.strip()}")
    return "\n".join(lines)


def get_phase_config(phase: str) -> AgentConfig | None:
    """Get configuration for a phase (contact or classification)."""
    if phase == "contact":
        return get_contact_agent()
    elif phase == "classification":
        return get_classification_agent()
    return None
