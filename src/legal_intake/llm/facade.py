"""LLM Facade - Real LLM integration with OpenAI-compatible providers.

Supports NVIDIA NIM, Groq, and OpenAI endpoints with rate limiting.
Uses LangChain with structured output for reliable field extraction.

TODO: Future refactor - extract schemas into delegate objects that can be
configured via YAML. Each phase would have a configurable extraction schema
and system prompt, making the system more flexible and maintainable.
"""

# pyright: reportUnknownArgumentType=false

import json
import logging
import warnings
from typing import Any, cast

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field, SecretStr
from tenacity import AsyncRetrying, stop_after_attempt, wait_exponential

from legal_intake.core.config import settings
from legal_intake.llm.base import BaseLLM, LLMConfig, LLMResponse
from legal_intake.llm.rate_limiter import (
    RateLimitConfig,
    RateLimiter,
    get_provider_limiter_key,
    get_shared_rate_limiter,
)
from legal_intake.llm.schemas import ReviewConfirmationClassification
from legal_intake.state.conversation import ConversationState

logger = logging.getLogger(__name__)

# Suppress Pydantic serialization warnings from LangChain's internal handling
warnings.filterwarnings("ignore", module="pydantic.main")

PROVIDER_BASE_URLS = {
    "nvidia": "https://integrate.api.nvidia.com/v1",
    "groq": "https://api.groq.com/openai/v1",
    "openai": "https://api.openai.com/v1",
}

DEFAULT_MODELS = {
    "nvidia": "moonshotai/kimi-k2.5",
    "groq": "llama-3.1-8b-instant",
    "openai": "gpt-4o-mini",
}

VALID_DOMAINS = [
    "landlord_tenant",
    "family_law",
    "personal_injury",
    "employment_law",
    "contract_law",
    "consumer_legal",
    "immigration",
    "criminal_defense",
]


class ContactExtraction(BaseModel):
    """Contact field extraction model."""

    model_config = {"extra": "forbid"}

    full_name: str | None = Field(default=None, description="User's full name")
    email: str | None = Field(default=None, description="User's email address")
    phone: str | None = Field(default=None, description="User's phone number")
    preferred_contact: str | None = Field(
        default=None, description="Preferred contact method: email, phone, or sms"
    )


class IssueExtraction(BaseModel):
    """Issue classification extraction model."""

    model_config = {"extra": "forbid"}

    issue_summary: str | None = Field(default=None, description="A concise 1-2 sentence summary")
    legal_domain: str | None = Field(
        default=None,
        description=f"Legal domain - MUST be one of: {', '.join(VALID_DOMAINS)}",
    )
    domain_confirmed: bool | None = Field(
        default=None, description="Whether user confirmed the domain"
    )


class DomainExtraction(BaseModel):
    """Domain-specific field extraction model."""

    model_config = {"extra": "forbid"}

    state: str | None = Field(
        default=None, description="US state where property/incident is located"
    )
    deposit_amount: str | None = Field(default=None, description="Security deposit amount")
    has_written_lease: bool | None = Field(
        default=None, description="Whether there is a written lease"
    )
    has_photos: bool | None = Field(default=None, description="Whether user has photos")
    has_checklist: bool | None = Field(
        default=None, description="Whether user has move-in checklist"
    )
    move_out_date: str | None = Field(
        default=None, description="Move-out date or time since moved out"
    )


def normalize_domain(domain: str | None) -> str | None:
    """Normalize domain string to valid enum value."""
    if not domain:
        return None
    domain_lower = domain.lower().strip()
    if domain_lower in VALID_DOMAINS:
        return domain_lower
    mappings = {
        "landlord-tenant": "landlord_tenant",
        "landlord tenant": "landlord_tenant",
        "housing": "landlord_tenant",
        "housing law": "landlord_tenant",
        "real estate": "landlord_tenant",
        "family": "family_law",
        "injury": "personal_injury",
        "employment": "employment_law",
        "contract": "contract_law",
        "consumer": "consumer_legal",
    }
    return mappings.get(domain_lower)


class LLMFacade(BaseLLM):
    """Real LLM implementation using LangChain with structured output."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        if config is None:
            config = LLMConfig()
        if not config.model or config.model == "moonshotai/kimi-k2-instruct":
            config.model = DEFAULT_MODELS.get(config.provider, "moonshotai/kimi-k2.5")
        super().__init__(config)
        self._llm: ChatOpenAI | None = None

        # Use shared rate limiter if not provided
        if rate_limiter is None:
            limiter_key = get_provider_limiter_key(config.provider, config.model)
            self.rate_limiter = get_shared_rate_limiter(
                limiter_key,
                RateLimitConfig(
                    requests_per_minute=settings.rate_limit_per_minute,
                    requests_per_session=settings.rate_limit_per_session,
                ),
            )
        else:
            self.rate_limiter = rate_limiter
        self._call_count = 0

    def _get_llm(self) -> ChatOpenAI:
        """Get or create LangChain LLM instance."""
        if self._llm is None:
            api_key = self._get_api_key()
            base_url = PROVIDER_BASE_URLS.get(self.config.provider)
            self._llm = ChatOpenAI(
                model=self.config.model,  # ty: ignore[unknown-argument]
                temperature=self.config.temperature,
                model_kwargs={"max_tokens": self.config.max_tokens},
                api_key=SecretStr(api_key) if api_key else None,  # ty: ignore[unknown-argument]
                base_url=base_url,  # ty: ignore[unknown-argument]
            )
        return self._llm

    def _get_api_key(self) -> str:
        """Get API key for configured provider."""
        if self.config.provider == "nvidia":
            return settings.nvidia_api_key
        if self.config.provider == "groq":
            return settings.groq_api_key
        return settings.openai_api_key

    async def generate(self, prompt: str, state: ConversationState | None = None) -> LLMResponse:
        """Generate response from LLM with rate limiting."""
        await self.rate_limiter.acquire("llm", timeout=30.0)
        self._call_count += 1
        call_id = self._call_count
        logger.info(
            f"[API Call #{call_id}] Starting generate() for provider={self.config.provider}"
        )

        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(5),
                wait=wait_exponential(multiplier=2, min=4, max=60),
                reraise=True,
            ):
                with attempt:
                    try:
                        llm = self._get_llm()

                        context = self._extract_context(state) if state else ""
                        messages = []
                        if context:
                            messages.append(("system", context))
                        messages.append(("human", prompt))

                        response = await llm.ainvoke(messages)
                        content = str(response.content) if response.content else ""
                        tokens = response.response_metadata.get("token_usage", {}).get(
                            "total_tokens", 0
                        )
                        logger.info(
                            f"[API Call #{call_id}] Success: {len(content)} chars, {tokens} tokens"
                        )
                        return LLMResponse(
                            content=content,
                            finish_reason="stop",
                            tokens_used=tokens,
                        )
                    except Exception as e:
                        error_str = str(e)
                        if "429" in error_str or "rate_limit" in error_str.lower():
                            attempt_num = attempt.retry_state.attempt_number
                            logger.warning(
                                f"[API Call #{call_id}] Rate limit hit, retry #{attempt_num}"
                            )
                        else:
                            logger.error(f"[API Call #{call_id}] Error: {e}")
                        raise
            raise RuntimeError("AsyncRetrying should not exhaust without exception")
        except Exception as e:
            logger.error(f"[API Call #{call_id}] Failed after retries: {e}")
            return LLMResponse(content=f"Error: {e}", finish_reason="error")

    def _extract_context(self, state: ConversationState) -> str:
        """Extract context from conversation state."""
        parts: list[str] = []
        phase = state.get("phase")
        if phase:
            parts.append(f"Current phase: {phase}")
        contact = state.get("contact_data")
        if contact:
            parts.append(f"Contact: {json.dumps(contact, default=str)}")
        issue = state.get("issue_data")
        if issue:
            parts.append(f"Issue: {json.dumps(issue, default=str)}")
        return "\n".join(parts) if parts else ""

    async def classify_domain(self, issue_summary: str, domain_descriptions: str) -> str:
        """Classify legal domain using LLM."""
        prompt = (
            f"Classify this legal issue into one of these domains: "
            f"{domain_descriptions}\n\n"
            f"Issue: {issue_summary}\n\n"
            f"Respond with ONLY the domain name."
        )
        response = await self.generate(prompt)
        return normalize_domain(response.content.strip()) or "landlord_tenant"

    async def extract_fields(self, text: str, fields: list[str], phase: str) -> dict[str, Any]:
        """Extract structured fields from text using LangChain structured output."""
        await self.rate_limiter.acquire("llm", timeout=30.0)
        self._call_count += 1
        call_id = self._call_count
        logger.info(f"[API Call #{call_id}] Starting extract_fields() for phase={phase}")

        llm = self._get_llm()

        if phase == "contact":
            schema = ContactExtraction
            system_msg = (
                "Extract contact information from the user message. "
                "Return structured data with any fields you can find."
            )
        elif phase == "classification":
            schema = IssueExtraction
            domains_str = ", ".join(VALID_DOMAINS)
            system_msg = (
                "Analyze the user's legal issue. "
                "1. Create a concise 1-2 sentence summary of their problem. "
                f"2. Classify the domain as exactly one of: {domains_str}. "
                "For landlord/tenant issues (security deposits, evictions, "
                "leases), use 'landlord_tenant'."
            )
        else:
            schema = DomainExtraction
            system_msg = "Extract domain-specific information about the user's legal situation."

        structured_llm = llm.with_structured_output(schema, method="function_calling")

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", system_msg),
                ("human", "{input}"),
            ]
        )

        chain = prompt | structured_llm

        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(5),
                wait=wait_exponential(multiplier=2, min=4, max=60),
                reraise=True,
            ):
                with attempt:
                    try:
                        result = cast(
                            ContactExtraction | IssueExtraction | DomainExtraction,
                            await chain.ainvoke({"input": text}),
                        )
                        if result is None:
                            logger.warning(f"[API Call #{call_id}] extract_fields returned None")
                            return {}
                        data = result.model_dump()
                        if "legal_domain" in data:
                            data["legal_domain"] = normalize_domain(data["legal_domain"])
                        logger.info(
                            f"[API Call #{call_id}] extract_fields success: {list(data.keys())}"
                        )
                        return {k: v for k, v in data.items() if v is not None}
                    except Exception as e:
                        error_str = str(e)
                        if "429" in error_str or "rate_limit" in error_str.lower():
                            attempt_num = attempt.retry_state.attempt_number
                            logger.warning(
                                f"[API Call #{call_id}] Rate limit hit, retry #{attempt_num}"
                            )
                        else:
                            logger.error(f"[API Call #{call_id}] Error: {e}")
                        raise
        except Exception as e:
            logger.error(f"[API Call #{call_id}] extract_fields failed: {e}")
            return {}
        return {}

    async def classify_review_response(
        self,
        user_message: str,
        phase: str,
        current_data: dict[str, Any] | None = None,
    ) -> ReviewConfirmationClassification:
        """Classify user's response to review confirmation using LLM.

        Args:
            user_message: The user's response text
            phase: Current phase (contact, classification, domain, review)
            current_data: The data being reviewed (provides context for field names)
        """
        await self.rate_limiter.acquire("llm", timeout=30.0)

        llm = self._get_llm()
        self._call_count += 1
        logger.info(f"LLM classify_review call #{self._call_count} for phase={phase}")

        valid_fields = self._get_valid_fields_for_phase(phase)
        data_context = json.dumps(current_data, default=str) if current_data else "{}"
        valid_fields_str = ", ".join(valid_fields)
        data_context_escaped = data_context.replace("{", "{{").replace("}", "}}")

        system_msg = f"""You are analyzing a user's response to a confirmation request.
The assistant asked "Is this correct?" and showed this data: {data_context_escaped}

Determine:
1. Is the user confirming the information is correct? (is_affirmative)
2. If not, are they providing corrections?
   Extract corrections using EXACTLY these field names: {valid_fields_str}
3. Is the response ambiguous and needs clarification?

IMPORTANT: Use EXACT field names from the data shown.
For boolean fields (has_written_lease, has_photos), use "yes" or "no" as values."""

        class ReviewResponseModel(BaseModel):
            is_affirmative: bool = Field(description="True if user confirms")
            corrections: dict[str, str] | None = Field(
                default=None, description="Fields to correct with new values"
            )
            needs_clarification: bool = Field(
                default=False, description="True if response is ambiguous"
            )

            model_config = {"extra": "forbid"}

        structured_llm = llm.with_structured_output(ReviewResponseModel, method="function_calling")

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", system_msg),
                ("human", "User response: {input}"),
            ]
        )

        chain = prompt | structured_llm

        try:
            result = cast(ReviewResponseModel, await chain.ainvoke({"input": user_message}))
            if result is None:
                logger.warning(f"classify_review returned None for phase={phase}")
                return ReviewConfirmationClassification(
                    is_affirmative=False, needs_clarification=True
                )
            logger.info(
                f"classify_review completed: affirmative={result.is_affirmative}, "
                f"corrections={result.corrections}"
            )
            return ReviewConfirmationClassification(
                is_affirmative=result.is_affirmative,
                corrections=result.corrections,
                needs_clarification=result.needs_clarification,
            )
        except Exception as e:
            logger.error(f"classify_review failed: {e}")
            return ReviewConfirmationClassification(is_affirmative=False, needs_clarification=True)

    def _get_valid_fields_for_phase(self, phase: str) -> list[str]:
        """Get valid field names for a phase."""
        if phase == "contact":
            return ["full_name", "email", "phone", "preferred_contact"]
        if phase == "classification":
            return ["issue_summary", "legal_domain"]
        if phase == "domain":
            return [
                "state",
                "deposit_amount",
                "move_out_date",
                "has_written_lease",
                "has_checklist",
                "has_photos",
                "landlord_communicating",
            ]
        if phase == "review":
            return [
                "full_name",
                "email",
                "phone",
                "preferred_contact",
                "issue_summary",
                "legal_domain",
                "state",
                "deposit_amount",
                "move_out_date",
                "has_written_lease",
                "has_checklist",
                "has_photos",
                "landlord_communicating",
            ]
        return []

    @property
    def call_count(self) -> int:
        """Return number of API calls made."""
        return self._call_count

    def close(self) -> None:
        """Close client and rate limiter."""
        if self._llm:
            self._llm = None
        self.rate_limiter.close()
