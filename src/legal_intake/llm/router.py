"""LLM Router management - handles LiteLLM initialization and client wrapper."""

import logging
from typing import TYPE_CHECKING, Any

import instructor
from litellm.router import Router

from legal_intake.core.config import settings
from legal_intake.llm.base import LLMConfig

if TYPE_CHECKING:
    from litellm.router import Router

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "moonshotai/kimi-k2-instruct"


def build_model_list(config: LLMConfig, rpm: int | None = None) -> list[dict[str, Any]]:
    """Build model list for LiteLLM router.

    Args:
        config: LLM configuration
        rpm: Requests per minute limit (defaults to settings.rate_limit_per_minute)

    Returns:
        Model list for LiteLLM Router initialization
    """
    rpm = rpm or settings.rate_limit_per_minute
    model_name = config.model or DEFAULT_MODEL

    if config.provider == "groq":
        return [
            {
                "model_name": "default",
                "litellm_params": {
                    "model": f"groq/{model_name}",
                    "api_key": settings.groq_api_key,
                    "rpm": rpm,
                },
            }
        ]
    elif config.provider == "nvidia":
        return [
            {
                "model_name": "default",
                "litellm_params": {
                    "model": f"nvidia_nim/{model_name}",
                    "api_key": settings.nvidia_api_key,
                    "rpm": rpm,
                },
            }
        ]
    else:
        # Default to openai-compatible
        return [
            {
                "model_name": "default",
                "litellm_params": {
                    "model": model_name,
                    "api_key": settings.openai_api_key,
                    "rpm": rpm,
                },
            }
        ]


class LLMClient:
    """Wrapper for LiteLLM router and instructor client.

    Provides lazy initialization of router and instructor client.
    """

    def __init__(self, config: LLMConfig) -> None:
        """Initialize LLM client with config.

        Args:
            config: LLM configuration
        """
        self._config = config
        self._router: Router | None = None
        self._client: instructor.Instructor | None = None

        model_cfg = build_model_list(config)[0]["litellm_params"]
        logger.info(
            f"[LLMClient] Init: provider={config.provider}, "
            f"model={config.model}, full={model_cfg['model']}"
        )

    def get_router(self) -> Router:
        """Get or create LiteLLM router.

        Returns:
            Configured LiteLLM Router instance
        """
        if self._router is None:
            self._router = Router(
                model_list=build_model_list(self._config),
                routing_strategy="simple-shuffle",
                num_retries=3,
                retry_after=10,
                set_verbose=False,
            )
            # Prevent callback accumulation that causes warnings
            self._router.callbacks = []
        return self._router

    def get_instructor_client(self) -> instructor.Instructor:
        """Get or create instructor-enabled client.

        Returns:
            Instructor client for structured output
        """
        if self._client is None:
            router = self.get_router()
            self._client = instructor.from_litellm(router.acompletion)
        return self._client

    def close(self) -> None:
        """Close and reset the client."""
        self._router = None
        self._client = None
