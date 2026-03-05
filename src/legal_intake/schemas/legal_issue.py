"""Legal issue classification schema."""

from pydantic import BaseModel, Field


class LegalIssue(BaseModel):
    """Legal issue classification."""

    issue_summary: str = Field(description="Brief summary of the legal issue")
    legal_domain: str = Field(description="Classified legal domain")
    domain_confirmed: bool = Field(default=False, description="Whether user confirmed the domain")
