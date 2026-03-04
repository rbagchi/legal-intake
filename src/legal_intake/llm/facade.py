"""Compatibility layer for LLMFacade - redirects to LiteLLMFacade.

This module provides backward compatibility for notebooks and scripts
that import `LLMFacade`. The actual implementation uses `LiteLLMFacade`.
"""

import warnings
from typing import Any

from legal_intake.llm.base import BaseLLM, LLMConfig, LLMResponse
from legal_intake.llm.litellm_facade import (
    ContactExtraction,
    DomainExtraction,
    IssueExtraction,
    get_litellm_facade,
)
from legal_intake.llm.rate_limiter import RateLimiter
from legal_intake.llm.schemas import ReviewConfirmationClassification
from legal_intake.state.conversation import ConversationState

__all__ = ["LLMFacade", "ContactExtraction", "IssueExtraction", "DomainExtraction"]

warnings.warn(
    "LLMFacade is deprecated, use get_litellm_facade() or LiteLLMFacade() instead",
    DeprecationWarning,
    stacklevel=2,
)


class LLMFacade(BaseLLM):
    """Deprecated facade - redirects to LiteLLMFacade for backward compatibility."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        rate_limiter: RateLimiter | None = None,
    ) -> None:
        warnings.warn(
            "LLMFacade is deprecated, use get_litellm_facade() instead",
            DeprecationWarning,
            stacklevel=2,
        )
        self._delegate = get_litellm_facade(config)
        super().__init__(config or LLMConfig())

    async def generate(self, prompt: str, state: ConversationState | None = None) -> LLMResponse:
        return await self._delegate.generate(prompt, state)

    async def classify_domain(self, issue_summary: str, domain_descriptions: str) -> str:
        return await self._delegate.classify_domain(issue_summary, domain_descriptions)

    async def extract_fields(self, text: str, fields: list[str], phase: str) -> dict[str, Any]:
        return await self._delegate.extract_fields(text, fields, phase)

    async def classify_review_response(
        self,
        user_message: str,
        phase: str,
        current_data: dict[str, Any] | None = None,
    ) -> ReviewConfirmationClassification:
        return await self._delegate.classify_review_response(user_message, phase, current_data)

    @property
    def call_count(self) -> int:
        return self._delegate.call_count

    def close(self) -> None:
        self._delegate.close()
