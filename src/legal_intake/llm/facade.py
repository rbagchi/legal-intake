"""LLM Facade - Unified LLM interface with built-in rate limiting.

Uses LiteLLM Router for:
- Unified API across providers (Groq, NVIDIA, OpenAI)
- Built-in rate limiting via rpm parameter (token bucket)
- Automatic failover between providers
- Instructor for structured output
"""

# pyright: reportUnknownArgumentType=false
# pyright: reportInvalidTypeArguments=false

import logging
from typing import Any

from pydantic import BaseModel, Field

from legal_intake.config import get_all_domain_descriptions, get_domain_config, get_phase_config
from legal_intake.llm.base import BaseLLM, LLMConfig, LLMError, LLMResponse
from legal_intake.llm.schemas import ReviewConfirmationClassification
from legal_intake.state.conversation import ConversationState

logger = logging.getLogger(__name__)

_instance: "LLMFacade | None" = None


def get_default_domain() -> str:
    """Get default domain from config."""
    domains = get_all_domain_descriptions()
    return list(domains.keys())[0] if domains else "personal_injury"


def normalize_domain(domain: str | None) -> str | None:
    if not domain:
        return None
    from legal_intake.config import get_all_domain_descriptions

    valid_domains = get_all_domain_descriptions()
    domain_lower = domain.lower().strip()
    if domain_lower in valid_domains:
        return domain_lower
    for valid_domain in valid_domains:
        domain_info = valid_domains.get(valid_domain, {})
        display_name = (
            domain_info.get("display_name", "").lower().replace("/", " ").replace(" ", "")
        )
        if display_name and display_name in domain_lower:
            return valid_domain
    return None


class ContactExtraction(BaseModel):
    model_config = {"extra": "forbid"}

    full_name: str | None = Field(default=None, description="User's full name")
    email: str | None = Field(default=None, description="User's email address")
    phone: str | None = Field(default=None, description="User's phone number")
    preferred_contact: str | None = Field(
        default=None, description="Preferred contact method: email, phone, or sms"
    )


class IssueExtraction(BaseModel):
    model_config = {"extra": "forbid"}

    issue_summary: str | None = Field(default=None, description="A concise 1-2 sentence summary")
    legal_domain: str | None = Field(
        default=None,
        description="Legal domain (e.g., family_law, personal_injury)",
    )


class DomainExtraction(BaseModel):
    """Base extraction model - fields dynamically populated from config."""

    model_config = {"extra": "allow"}

    state: str | None = Field(default=None, description="US state where incident/case is located")


class ReviewResponseModel(BaseModel):
    model_config = {"extra": "forbid"}

    is_affirmative: bool = Field(description="True if user confirms")
    corrections: dict[str, str] | None = Field(
        default=None, description="Fields to correct with new values"
    )
    needs_clarification: bool = Field(default=False, description="True if response is ambiguous")


class LLMFacade(BaseLLM):
    """Singleton facade for LiteLLM Router with unified rate limiting."""

    def __new__(cls, config: LLMConfig | None = None) -> "LLMFacade":
        global _instance
        if _instance is None:
            _instance = super().__new__(cls)
            _instance._initialized = False
        return _instance

    def __init__(self, config: LLMConfig | None = None) -> None:
        if self._initialized:
            return
        self._initialized = True

        if config is None:
            config = LLMConfig()
        super().__init__(config)

        self._call_count = 0
        self._client = None

        # Use the new router module
        from legal_intake.llm.router import build_model_list

        model_cfg = build_model_list(self.config)[0]["litellm_params"]
        logger.info(
            f"[AGENT_LLM] Init: provider={self.config.provider}, "
            f"model={self.config.model}, full={model_cfg['model']}"
        )

    def _get_router(self):
        """Get or create LiteLLM router using the router module."""
        from legal_intake.llm.router import LLMClient

        if self._client is None:
            self._client = LLMClient(self.config)
        return self._client.get_router()

    def _get_client(self):
        """Get or create instructor client using the router module."""
        from legal_intake.llm.router import LLMClient

        if self._client is None:
            self._client = LLMClient(self.config)
        return self._client.get_instructor_client()

    async def generate(
        self,
        prompt: str,
        state: ConversationState | None = None,
    ) -> LLMResponse:
        self._call_count += 1
        call_id = self._call_count

        messages: list[dict[str, str]] = []
        if state:
            context = self._extract_context(state)
            if context:
                messages.append({"role": "system", "content": context})
        messages.append({"role": "user", "content": prompt})

        logger.info(f"[LiteLLM #{call_id}] generate")

        try:
            router = self._get_router()
            response = await router.acompletion(  # ty: ignore[no-matching-overload]
                model="default",
                messages=messages,
                temperature=self.config.temperature,
            )
            content = response.choices[0].message.content or ""
            tokens = response.usage.total_tokens if response.usage else 0

            logger.info(f"[LiteLLM #{call_id}] Success: {len(content)} chars, {tokens} tokens")
            return LLMResponse(
                content=content,
                finish_reason="stop",
                tokens_used=tokens,
            )
        except Exception as e:
            logger.error(f"[LiteLLM #{call_id}] generate error: {e}")
            raise LLMError(f"LLM generation failed: {e}", provider="litellm") from e

    def _extract_context(self, state: ConversationState) -> str:
        """Extract context from state using the context module."""
        from legal_intake.llm.context import build_context

        return build_context(state)

    async def classify_domain(
        self,
        issue_summary: str,
        domain_descriptions: str,
    ) -> str:
        from legal_intake.llm.domain_classifier import DomainClassifier

        classifier = DomainClassifier(self)
        return await classifier.classify(issue_summary, domain_descriptions)

    async def extract_fields(
        self,
        text: str,
        fields: list[str],
        phase: str,
        domain: str | None = None,
    ) -> dict[str, Any]:
        self._call_count += 1
        call_id = self._call_count

        router = self._get_router()
        model_info = router.model_list[0] if router.model_list else {}
        full_model = model_info.get("litellm_params", {}).get("model", "unknown")

        logger.info(
            f"[AGENT #{call_id}] extract_fields: provider={self.config.provider}, "
            f"model={self.config.model}, full={full_model}, phase={phase}"
        )
        logger.info(f"[AGENT #{call_id}] Input text: {text[:200]}...")
        logger.info(f"[AGENT #{call_id}] Fields to extract: {fields}")

        if phase == "contact":
            config = get_phase_config("contact")
            if not config:
                raise ValueError("Failed to get contact config")
            from legal_intake.config.loader import get_cached_schema

            schema = get_cached_schema(config)
            system_msg = config.system_prompt
        elif phase == "classification":
            config = get_phase_config("classification")
            if not config:
                raise ValueError("Failed to get classification config")
            from legal_intake.config.loader import get_cached_schema

            schema = get_cached_schema(config)
            system_msg = config.system_prompt
            if "{{DOMAINS}}" in system_msg:
                from legal_intake.config import get_all_domain_summaries

                system_msg = system_msg.replace("{{DOMAINS}}", get_all_domain_summaries())
        elif phase == "domain":
            domain_key = domain or get_default_domain()
            config = get_domain_config(domain_key)
            if config:
                from legal_intake.config.loader import get_cached_schema

                schema = get_cached_schema(config)
                system_msg = config.system_prompt
            else:
                schema = DomainExtraction
                system_msg = "Extract domain-specific information about the user's legal situation."
        else:
            schema = ContactExtraction
            system_msg = "Extract domain-specific information about the user's legal situation."

        hints = self._get_extraction_hints(phase, domain)
        if hints:
            hints_msg = "\n\nEXTRACTION HINTS:\n" + "\n".join(
                f"- {k}: {v}" for k, v in hints.items()
            )
            system_msg = system_msg + hints_msg

        logger.info(f"[AGENT #{call_id}] System message: {system_msg[:200]}...")

        try:
            client = self._get_client()
            result = await client.chat.completions.create(  # type: ignore[invalid-await]
                model="default",
                response_model=schema,
                messages=[
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": text},
                ],
                temperature=self.config.temperature,
                max_retries=3,
            )

            data = result.model_dump()

            if "legal_domain" in data:
                data["legal_domain"] = normalize_domain(data["legal_domain"])

            result_dict = {k: v for k, v in data.items() if v is not None}

            result_dict = self._postprocess_enum_fields(text, result_dict, phase, domain)

            logger.info(f"[LiteLLM #{call_id}] extract_fields success: {list(result_dict.keys())}")

            # Detailed logging for contact phase to trace name extraction
            if phase == "contact":
                logger.info(
                    f"[LiteLLM #{call_id}] EXTRACTED: name={result_dict.get('full_name')}, email={result_dict.get('email')}, phone={result_dict.get('phone')}"
                )

            return result_dict

        except Exception as e:
            logger.error(f"[LiteLLM #{call_id}] extract_fields error: {e}")
            raise LLMError(f"Field extraction failed: {e}", provider="litellm") from e

    def _postprocess_enum_fields(
        self,
        text: str,
        result: dict[str, Any],
        phase: str,
        domain: str | None = None,
    ) -> dict[str, Any]:
        """Post-process enum fields to handle single-word responses."""
        text_lower = text.lower().strip()
        words = text_lower.split()

        if phase == "contact":
            config = get_phase_config("contact")
        elif phase == "classification":
            config = get_phase_config("classification")
        elif phase == "domain":
            domain_key = domain or get_default_domain()
            config = get_domain_config(domain_key)
        else:
            return result

        if not config:
            return result

        for field in config.fields:
            if (
                field.type == "enum"
                and field.enum_values
                and (field.name not in result or result.get(field.name) is None)
                and len(words) == 1
                and words[0] in field.enum_values
            ):
                result[field.name] = words[0]
                logger.info(f"[POSTPROCESS] Single-word match: {field.name}={words[0]}")

        return result

    async def classify_review_response(
        self,
        user_message: str,
        phase: str,
        current_data: dict[str, Any] | None = None,
        domain: str | None = None,
    ) -> ReviewConfirmationClassification:
        from legal_intake.llm.review_classifier import ReviewClassifier

        classifier = ReviewClassifier(self)
        return await classifier.classify(user_message, phase, current_data, domain)

    def _get_valid_fields_for_phase(self, phase: str, domain: str | None = None) -> list[str]:
        from legal_intake.llm.phase_fields import get_fields_for_phase

        return get_fields_for_phase(phase, domain)

    def _get_extraction_hints(self, phase: str, domain: str | None = None) -> dict[str, str]:
        """Get extraction hints for the given phase and domain."""
        from legal_intake.config import get_domain_config, get_phase_config

        hints: dict[str, str] = {}

        if phase == "contact":
            config = get_phase_config("contact")
            if config:
                for f in config.fields:
                    if f.extraction_hint:
                        hints[f.name] = f.extraction_hint
        elif phase == "classification":
            config = get_phase_config("classification")
            if config:
                for f in config.fields:
                    if f.extraction_hint:
                        hints[f.name] = f.extraction_hint
        elif phase == "domain":
            domain_key = domain or get_default_domain()
            config = get_domain_config(domain_key)
            if config:
                for f in config.fields:
                    if f.extraction_hint:
                        hints[f.name] = f.extraction_hint

        return hints

    @property
    def call_count(self) -> int:
        return self._call_count

    def close(self) -> None:
        if self._client:
            self._client.close()
        self._client = None

    @classmethod
    def reset(cls) -> None:
        global _instance
        _instance = None


def get_facade(config: LLMConfig | None = None) -> "LLMFacade":
    """Get the singleton LLM facade instance."""
    return LLMFacade(config)
