"""LLM abstraction layer."""

from legal_intake.llm.base import BaseLLM, LLMConfig, LLMResponse
from legal_intake.llm.dumb import DumbLLM
from legal_intake.llm.facade import LLMFacade
from legal_intake.llm.rate_limiter import RateLimitConfig, RateLimiter

__all__ = [
    "BaseLLM",
    "DumbLLM",
    "LLMConfig",
    "LLMFacade",
    "LLMResponse",
    "RateLimitConfig",
    "RateLimiter",
]
