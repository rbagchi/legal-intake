"""LLM abstraction layer."""

from legal_intake.llm.base import BaseLLM, LLMConfig, LLMResponse
from legal_intake.llm.dumb import DumbLLM
from legal_intake.llm.facade import LLMFacade, get_facade, get_litellm_facade
from legal_intake.llm.rate_limiter import RateLimitConfig, RateLimiter

__all__ = [
    "BaseLLM",
    "DumbLLM",
    "LLMConfig",
    "LLMFacade",
    "get_facade",
    "get_litellm_facade",  # Deprecated
    "LLMResponse",
    "RateLimitConfig",
    "RateLimiter",
]
