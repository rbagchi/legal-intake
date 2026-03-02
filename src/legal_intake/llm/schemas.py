"""Pydantic schemas for LLM structured output."""

from typing import Any

from pydantic import BaseModel, Field


class ReviewConfirmationClassification(BaseModel):
    """Classification result for user's review confirmation response.

    Used when the agent asks "Is this correct?" and needs to interpret
    the user's response as either confirmation, correction, or clarification.
    """

    is_affirmative: bool = Field(
        description="True if the user confirms the data is correct, False otherwise"
    )
    corrections: dict[str, Any] | None = Field(
        default=None,
        description="Fields that need correction with their new values, if any",
    )
    needs_clarification: bool = Field(
        default=False,
        description="True if the user's response is ambiguous and needs clarification",
    )
