"""DumbUser - deterministic user simulator for testing.

Simulates a user with pre-defined answers for deterministic pipeline testing.
"""

from typing import Any


class DumbUser:
    """Deterministic user simulator for testing.

    Pre-loaded with answers for each phase. Used to test the full pipeline
    without real user interaction.
    """

    def __init__(
        self,
        contact_answers: dict[str, str] | None = None,
        issue_description: str | None = None,
        domain_answers: dict[str, str] | None = None,
        confirm_domain: bool = True,
    ) -> None:
        """Initialize DumbUser with pre-defined answers.

        Args:
            contact_answers: Answers for contact phase fields
            issue_description: User's legal issue description
            domain_answers: Answers for domain-specific fields
            confirm_domain: Whether to confirm the suggested domain
        """
        self.contact_answers = contact_answers or {
            "full_name": "John Smith",
            "email": "john@example.com",
            "phone": "415-555-1234",
            "preferred_contact": "email",
        }
        self.issue_description = issue_description or (
            "My landlord won't return my security deposit. "
            "I moved out two months ago and they're ignoring my calls."
        )
        self.domain_answers = domain_answers or {
            "state": "California",
            "deposit_amount": "$2,000",
            "has_written_lease": "yes",
            "has_photos": "yes",
        }
        self.confirm_domain = confirm_domain
        self.turn_count = 0
        self.answered_fields: set[str] = set()

    def respond_to_question(self, question: str, missing_fields: list[str]) -> str:
        """Generate a response to the agent's question.

        Args:
            question: The agent's question
            missing_fields: Fields still needed

        Returns:
            User's response
        """
        self.turn_count += 1

        if not missing_fields:
            return self._get_confirmation_response()

        next_field = missing_fields[0]
        answer = self._try_get_answer(next_field)

        if answer is not None:
            return answer

        for field in missing_fields:
            if field not in self.answered_fields:
                return self._get_field_answer(field)

        return self._get_field_answer(next_field)

    def _try_get_answer(self, field: str) -> str | None:
        """Try to get an answer for a field if not already answered.

        Returns None if field is already answered or not available.
        """
        if field in self.answered_fields:
            return None

        if field in self.contact_answers:
            self.answered_fields.add(field)
            return self.contact_answers[field]

        if field == "issue_summary":
            self.answered_fields.add(field)
            return self.issue_description

        if field in ("legal_domain", "domain_confirmed"):
            self.answered_fields.add(field)
            return "yes" if self.confirm_domain else "no"

        if field in self.domain_answers:
            self.answered_fields.add(field)
            return self.domain_answers[field]

        return None

    def _get_field_answer(self, field: str) -> str:
        """Get answer for a specific field."""
        if field in self.contact_answers:
            self.answered_fields.add(field)
            return self.contact_answers[field]

        if field == "issue_summary":
            self.answered_fields.add(field)
            return self.issue_description

        if field in ("legal_domain", "domain_confirmed"):
            self.answered_fields.add(field)
            return "yes" if self.confirm_domain else "no"

        if field in self.domain_answers:
            self.answered_fields.add(field)
            return self.domain_answers[field]

        return "I'm not sure about that."

    def _get_confirmation_response(self) -> str:
        """Get response for confirmation prompts."""
        return "Yes, that's correct."

    def reset(self) -> None:
        """Reset the simulator for a new conversation."""
        self.turn_count = 0
        self.answered_fields = set()


class ScriptedUser:
    """User simulator with a pre-defined script of messages.

    Useful for testing specific conversation flows.
    """

    def __init__(self, script: list[str]) -> None:
        """Initialize with a script of messages.

        Args:
            script: List of messages to send in order
        """
        self.script = script
        self.message_index = 0

    def get_next_message(self) -> str:
        """Get the next message from the script.

        Returns:
            Next message or empty string if script exhausted
        """
        if self.message_index >= len(self.script):
            return ""
        message = self.script[self.message_index]
        self.message_index += 1
        return message

    def has_more_messages(self) -> bool:
        """Check if there are more messages in the script."""
        return self.message_index < len(self.script)

    def reset(self) -> None:
        """Reset to beginning of script."""
        self.message_index = 0


class UserProfile:
    """Complete user profile for simulation.

    Bundles all user data into a single profile object.
    """

    def __init__(
        self,
        name: str = "John Smith",
        email: str = "john@example.com",
        phone: str = "415-555-1234",
        preferred_contact: str = "email",
        issue: str = "landlord_tenant",
        issue_details: dict[str, Any] | None = None,
    ) -> None:
        """Initialize user profile.

        Args:
            name: User's full name
            email: User's email
            phone: User's phone
            preferred_contact: Preferred contact method
            issue: Legal domain
            issue_details: Domain-specific details
        """
        self.name = name
        self.email = email
        self.phone = phone
        self.preferred_contact = preferred_contact
        self.issue = issue
        self.issue_details = issue_details or {
            "state": "California",
            "deposit_amount": 2000,
        }

    def to_contact_answers(self) -> dict[str, str]:
        """Get contact phase answers."""
        return {
            "full_name": self.name,
            "email": self.email,
            "phone": self.phone,
            "preferred_contact": self.preferred_contact,
        }

    def to_domain_answers(self) -> dict[str, str]:
        """Get domain phase answers."""
        result = {}
        for key, value in self.issue_details.items():
            if isinstance(value, bool):
                result[key] = "yes" if value else "no"
            elif isinstance(value, (int, float)):
                result[key] = str(value)
            else:
                result[key] = str(value)
        return result

    def create_dumb_user(self) -> DumbUser:
        """Create a DumbUser from this profile."""
        return DumbUser(
            contact_answers=self.to_contact_answers(),
            issue_description=f"I have a {self.issue.replace('_', ' ')} issue.",
            domain_answers=self.to_domain_answers(),
        )


DEFAULT_USER = UserProfile(
    name="Jane Doe",
    email="jane@example.com",
    phone="555-123-4567",
    preferred_contact="phone",
    issue="landlord_tenant",
    issue_details={
        "state": "New York",
        "deposit_amount": 1500,
        "has_written_lease": True,
        "has_photos": False,
    },
)
