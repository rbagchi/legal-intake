"""Complete legal intake schema."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field

from legal_intake.schemas.contact import ContactInfo
from legal_intake.schemas.legal_issue import LegalIssue


def _utc_now() -> datetime:
    """Get current UTC time."""
    return datetime.now(UTC)


class LegalIntake(BaseModel):
    """Complete legal intake record."""

    session_id: str = Field(description="Unique session identifier")
    contact: ContactInfo | None = Field(default=None, description="Contact information")
    issue: LegalIssue | None = Field(
        default=None, description="Legal issue classification"
    )
    domain_data: dict[str, object] = Field(
        default_factory=dict, description="Domain-specific data"
    )
    created_at: datetime = Field(
        default_factory=_utc_now, description="Session creation time"
    )
    completed_at: datetime | None = Field(
        default=None, description="When intake was completed"
    )

    def is_complete(self) -> bool:
        """Check if all required sections are complete."""
        return (
            self.contact is not None
            and self.issue is not None
            and self.issue.domain_confirmed
            and len(self.domain_data) > 0
        )
