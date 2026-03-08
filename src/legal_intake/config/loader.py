"""Agent configuration loader from YAML files."""

import logging
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from legal_intake.config.models import (
    AgentConfig,
    DomainDescription,
)

logger = logging.getLogger(__name__)


class ConfigError(Exception):
    """Raised when required configuration is missing or invalid."""

    pass


class EmpathyFrameworkConfig(BaseModel):
    """Configuration for empathy responses."""

    acknowledgment_patterns: list[str] = Field(default_factory=list)
    reflection_patterns: list[str] = Field(default_factory=list)
    validation_patterns: list[str] = Field(default_factory=list)
    reassurance_patterns: list[str] = Field(default_factory=list)
    transition_to_questions: list[str] = Field(default_factory=list)


_schema_cache: dict[str, type[BaseModel]] = {}


def get_cached_schema(config: AgentConfig) -> type[BaseModel]:
    """Get or build a cached Pydantic schema for the config."""
    fields_hash = hash(tuple(f.name for f in config.fields))
    cache_key = f"{config.agent_type}:{config.name or config.domain}:{fields_hash}"

    if cache_key not in _schema_cache:
        _schema_cache[cache_key] = config.build_schema()

    return _schema_cache[cache_key]


class InterviewPromptsConfig(BaseModel):
    """Configuration for interview loop prompts."""

    prompts: dict[str, str] = Field(default_factory=dict, description="Interview prompts")
    classification_prompts: dict[str, str] = Field(
        default_factory=dict, description="Classification prompts"
    )
    contact_prompts: dict[str, str] = Field(default_factory=dict, description="Contact prompts")
    phase_names: dict[str, str] = Field(
        default_factory=dict, description="Phase display names mapping"
    )
    data_keys: dict[str, str] = Field(
        default_factory=dict, description="Phase to state data key mapping"
    )
    phase_intros: dict[str, str] = Field(
        default_factory=dict, description="Phase introduction templates"
    )
    phase_weights: dict[str, float] = Field(
        default_factory=dict, description="Phase weights for completion calculation"
    )
    quality_scoring: dict[str, int] = Field(
        default_factory=lambda: {"initial_score": 50, "min_score": 0, "max_score": 100},
        description="Quality scoring parameters",
    )
    empathy_framework: EmpathyFrameworkConfig | None = Field(
        default=None, description="Empathy response patterns"
    )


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


def get_initial_quality_score() -> int:
    """Get initial quality score from config."""
    prompts = get_interview_prompts()
    quality = getattr(prompts, "quality_scoring", None)
    if quality:
        return quality.get("initial_score", 50)
    return 50


def get_phase_weights() -> dict[str, float]:
    """Get phase weights for completion calculation."""
    prompts = get_interview_prompts()
    weights = getattr(prompts, "phase_weights", None)
    if weights:
        return weights
    raise ConfigError(
        "phase_weights not configured in interview_prompts.yaml. "
        "Add 'phase_weights' key with contact/classification/domain/review weights."
    )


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


# Remove DomainDescription class since it's now in models.py
pass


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


async def classify_domain_from_text(issue_text: str, llm: Any) -> str | None:
    """Classify domain from issue text using config-based domain descriptions.

    This is fully configurable - domains come from the domains.yaml config file,
    so adding a new domain only requires config changes, not code.

    Args:
        issue_text: The user's issue description
        llm: LLM instance for classification

    Returns:
        Domain key (e.g., 'personal_injury', 'employment_law') or None
    """
    domains = get_all_domain_descriptions()
    if not domains:
        return None

    # Build classification prompt with all configured domains
    domain_list = []
    for domain_key, domain_info in domains.items():
        summary = domain_info.get("summary", "")
        domain_list.append(f"- {domain_key}: {summary}")

    prompt = f"""Classify this legal issue into one of these domains:

{chr(10).join(domain_list)}

Issue: {issue_text}

Respond with ONLY the domain key (e.g., personal_injury, employment_law)."""

    try:
        response = await llm.generate(prompt)
        content = response.content.strip() if hasattr(response, "content") else str(response)

        # Validate the response is a known domain
        content_normalized = content.lower().replace(" ", "_")
        if content_normalized in domains:
            return content_normalized

        # Try to match partial names
        for domain_key in domains:
            if domain_key in content_normalized or content_normalized in domain_key:
                return domain_key

    except (KeyError, TypeError, ValueError) as e:
        import logging

        logging.getLogger(__name__).warning(f"Domain lookup error: {e}")
    except Exception as e:
        import logging

        logging.getLogger(__name__).exception(f"Unexpected error in domain lookup: {e}")

    return None
