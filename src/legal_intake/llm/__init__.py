"""LLM abstraction layer."""

from legal_intake.llm.base import BaseLLM, LLMConfig, LLMResponse
from legal_intake.llm.dumb import DumbLLM
from legal_intake.llm.litellm_facade import LiteLLMFacade, get_litellm_facade
from legal_intake.llm.rate_limiter import RateLimitConfig, RateLimiter

__all__ = [
    "BaseLLM",
    "DumbLLM",
    "LLMConfig",
    "LiteLLMFacade",
    "get_litellm_facade",
    "LLMResponse",
    "RateLimitConfig",
    "RateLimiter",
]
