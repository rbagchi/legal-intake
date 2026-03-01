"""LLM Facade - Real LLM integration with OpenAI-compatible providers.

Supports NVIDIA NIM, Groq, and OpenAI endpoints with rate limiting.
Uses LangChain with structured output for reliable field extraction.

TODO: Future refactor - extract schemas into delegate objects that can be
configured via YAML. Each phase would have a configurable extraction schema
and system prompt, making the system more flexible and maintainable.
"""

import json
import warnings
from typing import Any

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
from tenacity import AsyncRetrying, stop_after_attempt, wait_exponential

from legal_intake.core.config import settings
from legal_intake.llm.base import BaseLLM, LLMConfig, LLMResponse
from legal_intake.llm.rate_limiter import RateLimitConfig, RateLimiter
from legal_intake.state.conversation import ConversationState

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

    full_name: str | None = Field(default=None, description="User's full name (first and last)")
    email: str | None = Field(default=None, description="User's email address")
    phone: str | None = Field(default=None, description="User's phone number")
    preferred_contact: str | None = Field(
        default=None, description="Preferred contact method: email, phone, or sms"
    )


class IssueExtraction(BaseModel):
    """Issue classification extraction model."""

    issue_summary: str | None = Field(
        default=None, description="A concise 1-2 sentence summary of the legal problem"
    )
    legal_domain: str | None = Field(
        default=None,
        description=f"Legal domain - MUST be exactly one of: {', '.join(VALID_DOMAINS)}",
    )
    domain_confirmed: bool | None = Field(
        default=None, description="Whether user explicitly confirmed the domain"
    )


class DomainExtraction(BaseModel):
    """Domain-specific field extraction model."""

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
    # Direct match
    if domain_lower in VALID_DOMAINS:
        return domain_lower
    # Common variations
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
    return mappings.get(domain_lower, None)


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
        self.rate_limiter = rate_limiter or RateLimiter(
            RateLimitConfig(
                requests_per_minute=settings.rate_limit_per_minute,
                requests_per_session=settings.rate_limit_per_session,
            )
        )
        self._call_count = 0

    def _get_llm(self) -> ChatOpenAI:
        """Get or create LangChain LLM instance."""
        if self._llm is None:
            api_key = self._get_api_key()
            base_url = PROVIDER_BASE_URLS.get(self.config.provider)
            self._llm = ChatOpenAI(
                model=self.config.model,
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens,
                api_key=api_key,
                base_url=base_url,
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
        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=1, min=1, max=10),
            ):
                with attempt:
                    llm = self._get_llm()
                    self._call_count += 1

                    context = self._extract_context(state) if state else ""
                    messages = []
                    if context:
                        messages.append(("system", context))
                    messages.append(("human", prompt))

                    response = await llm.ainvoke(messages)
                    content = response.content or ""
                    return LLMResponse(
                        content=content,
                        finish_reason="stop",
                        tokens_used=response.response_metadata.get("token_usage", {}).get(
                            "total_tokens", 0
                        ),
                    )
            raise RuntimeError("AsyncRetrying should not exhaust without exception")
        except Exception as e:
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

        llm = self._get_llm()

        if phase == "contact":
            schema = ContactExtraction
            system_msg = "Extract contact information from the user message. Return structured data with any fields you can find."
        elif phase == "classification":
            schema = IssueExtraction
            system_msg = (
                "Analyze the user's legal issue. "
                "1. Create a concise 1-2 sentence summary of their problem. "
                f"2. Classify the domain as exactly one of: {', '.join(VALID_DOMAINS)}. "
                "For landlord/tenant issues (security deposits, evictions, leases), use 'landlord_tenant'."
            )
        else:
            schema = DomainExtraction
            system_msg = "Extract domain-specific information about the user's legal situation."

        structured_llm = llm.with_structured_output(schema, method="json_schema")
        self._call_count += 1

        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", system_msg),
                ("human", "{input}"),
            ]
        )

        chain = prompt | structured_llm

        try:
            result = await chain.ainvoke({"input": text})
            if result is None:
                return {}
            data = result.model_dump()
            # Normalize domain if present
            if "legal_domain" in data:
                data["legal_domain"] = normalize_domain(data["legal_domain"])
            return {k: v for k, v in data.items() if v is not None}
        except Exception:
            return {}

    @property
    def call_count(self) -> int:
        """Return number of API calls made."""
        return self._call_count

    def close(self) -> None:
        """Close client and rate limiter."""
        if self._llm:
            self._llm = None
        self.rate_limiter.close()
