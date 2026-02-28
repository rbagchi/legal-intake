"""LLM Facade - Real LLM integration with OpenAI-compatible providers.

Supports NVIDIA NIM, Groq, and OpenAI endpoints with rate limiting.
"""

import json
from typing import Any

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam
from tenacity import AsyncRetrying, stop_after_attempt, wait_exponential

from legal_intake.core.config import settings
from legal_intake.llm.base import BaseLLM, LLMConfig, LLMResponse
from legal_intake.llm.rate_limiter import RateLimitConfig, RateLimiter
from legal_intake.state.conversation import ConversationState

PROVIDER_BASE_URLS = {
    "nvidia": "https://integrate.api.nvidia.com/v1",
    "groq": "https://api.groq.com/openai/v1",
    "openai": "https://api.openai.com/v1",
}


class LLMFacade(BaseLLM):
    """Real LLM implementation using OpenAI-compatible API."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        super().__init__(config)
        self._client: AsyncOpenAI | None = None
        self.rate_limiter = rate_limiter or RateLimiter(
            RateLimitConfig(
                requests_per_minute=settings.rate_limit_per_minute,
                requests_per_session=settings.rate_limit_per_session,
            )
        )
        self._call_count = 0

    def _get_client(self) -> AsyncOpenAI:
        """Get or create OpenAI client."""
        if self._client is None:
            api_key = self._get_api_key()
            base_url = PROVIDER_BASE_URLS.get(self.config.provider)
            self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        return self._client

    def _get_api_key(self) -> str:
        """Get API key for configured provider."""
        if self.config.provider == "nvidia":
            return settings.nvidia_api_key
        if self.config.provider == "groq":
            return settings.groq_api_key
        return settings.openai_api_key

    async def generate(self, prompt: str, state: ConversationState | None = None) -> LLMResponse:
        """Generate response from LLM with rate limiting."""
        if not await self.rate_limiter.acquire("llm", timeout=0.5):
            return LLMResponse(
                content="Rate limit exceeded. Please try again later.",
                finish_reason="rate_limit",
            )
        messages = self._build_messages(prompt, state)
        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=1, min=1, max=10),
            ):
                with attempt:
                    return await self._call_api(messages)
            raise RuntimeError("AsyncRetrying should not exhaust without exception")
        except Exception as e:
            return LLMResponse(content=f"Error: {e}", finish_reason="error")

    async def _call_api(self, messages: list[ChatCompletionMessageParam]) -> LLMResponse:
        """Make API call to LLM provider."""
        client = self._get_client()
        self._call_count += 1
        response = await client.chat.completions.create(
            model=self.config.model,
            messages=messages,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
            top_p=self.config.top_p,
        )
        choice = response.choices[0]
        content = choice.message.content or ""
        return LLMResponse(
            content=content,
            finish_reason=choice.finish_reason or "stop",
            tokens_used=response.usage.total_tokens if response.usage else 0,
        )

    def _build_messages(
        self, prompt: str, state: ConversationState | None
    ) -> list[ChatCompletionMessageParam]:
        """Build message list for API call."""
        messages: list[ChatCompletionMessageParam] = []
        if state:
            context = self._extract_context(state)
            if context:
                messages.append({"role": "system", "content": context})
        messages.append({"role": "user", "content": prompt})
        return messages

    def _extract_context(self, state: ConversationState) -> str:
        """Extract context from conversation state."""
        parts: list[str] = []
        if state.get("phase"):
            parts.append(f"Current phase: {state['phase']}")
        if state.get("contact_data"):
            parts.append(f"Contact: {json.dumps(state['contact_data'], default=str)}")
        if state.get("issue_data"):
            parts.append(f"Issue: {json.dumps(state['issue_data'], default=str)}")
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
        return response.content.strip().lower()

    async def extract_fields(self, text: str, fields: list[str], phase: str) -> dict[str, Any]:
        """Extract structured fields from text."""
        field_list = ", ".join(fields)
        prompt = f"""Extract the following fields from this text: {field_list}

Text: {text}

Respond as a JSON object with the extracted fields. Use null for fields not found."""
        response = await self.generate(prompt)
        try:
            start = response.content.find("{")
            end = response.content.rfind("}") + 1
            if start >= 0 and end > start:
                return json.loads(response.content[start:end])
        except json.JSONDecodeError:
            pass
        return {}

    @property
    def call_count(self) -> int:
        """Return number of API calls made."""
        return self._call_count

    def close(self) -> None:
        """Close client and rate limiter."""
        if self._client:
            self._client = None
        self.rate_limiter.close()
