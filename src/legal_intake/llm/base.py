"""Base LLM interface for the intake agent.

Provides abstraction over different LLM providers (NVIDIA, Grok).
"""

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel

from legal_intake.llm.schemas import ReviewConfirmationClassification
from legal_intake.state.conversation import ConversationState


class LLMError(Exception):
    """Exception raised when LLM call fails."""

    def __init__(self, message: str, provider: str = "unknown"):
        self.message = message
        self.provider = provider
        super().__init__(self.message)


class LLMResponse(BaseModel):
    """Response from LLM generation."""

    content: str
    tool_calls: list[dict[str, Any]] = []
    finish_reason: str = "stop"
    tokens_used: int = 0


class LLMConfig(BaseModel):
    """Configuration for LLM calls."""

    provider: str = "nvidia"
    model: str = "moonshotai/kimi-k2-instruct"
    temperature: float = 0.7
    max_tokens: int = 2048
    top_p: float = 1.0


class BaseLLM(ABC):
    """Abstract base class for LLM implementations."""

    def __init__(self, config: LLMConfig | None = None) -> None:
        """Initialize LLM with configuration."""
        self.config = config or LLMConfig()

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        state: ConversationState | None = None,
    ) -> LLMResponse:
        """Generate response from prompt.

        Args:
            prompt: The prompt to send to the LLM
            state: Current conversation state (for context)

        Returns:
            LLMResponse with content and metadata
        """
        pass

    @abstractmethod
    async def classify_domain(
        self,
        issue_summary: str,
        domain_descriptions: str,
    ) -> str:
        """Classify the legal domain from issue summary.

        Uses LLM to determine domain, not string matching.

        Args:
            issue_summary: User's description of their legal issue
            domain_descriptions: Available domains with descriptions

        Returns:
            Domain name string (e.g., "family_law", "personal_injury")
        """
        pass

    @abstractmethod
    async def extract_fields(
        self,
        text: str,
        fields: list[str],
        phase: str,
        domain: str | None = None,
    ) -> dict[str, Any]:
        """Extract structured fields from free text.

        Args:
            text: User's message
            fields: Fields to extract
            phase: Current phase (contact, classification, domain)

        Returns:
            Dictionary of extracted field values
        """
        pass

    @abstractmethod
    async def classify_review_response(
        self,
        user_message: str,
        phase: str,
        current_data: dict[str, Any] | None = None,
        domain: str | None = None,
    ) -> ReviewConfirmationClassification:
        """Classify user's response to a review confirmation prompt.

        Args:
            user_message: User's response to "Is this correct?"
            phase: Current phase being reviewed (contact, classification, domain)
            current_data: Current data for context
            domain: Domain being reviewed (needed for domain phase)

        Returns:
            ReviewConfirmationClassification with is_affirmative, corrections, etc.
        """
        pass
