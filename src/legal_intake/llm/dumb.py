"""DumbLLM - deterministic string matching for testing.

Uses simple patterns for field extraction. No external API calls.
Real LLM should classify domains intelligently, DumbLLM uses keyword matching.
"""

import re
from typing import Any

from legal_intake.llm.base import BaseLLM, LLMConfig, LLMResponse
from legal_intake.llm.schemas import ReviewConfirmationClassification
from legal_intake.schemas.agent_config import get_domain_config
from legal_intake.schemas.legal_issue import DOMAIN_KEYWORDS, LegalDomain
from legal_intake.state.conversation import ConversationState

EMAIL_PATTERN = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
PHONE_PATTERN = r"\+?1?[-.\s]?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}"
NAME_PATTERN = r"^(?:my name is |i'm |i am |)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)"

US_STATES = [
    "california",
    "new york",
    "texas",
    "florida",
    "colorado",
    "washington",
    "oregon",
    "nevada",
    "arizona",
]

BOOL_FIELDS = [
    "has_written_lease",
    "has_checklist",
    "has_photos",
    "landlord_communicating",
    "children_involved",
    "still_employed",
]


def _extract_name(text: str) -> str | None:
    """Extract name from text."""
    name_match = re.search(NAME_PATTERN, text, re.IGNORECASE | re.MULTILINE)
    if name_match:
        return name_match.group(1).strip()
    if text and len(text.split()) >= 2:
        words = [w for w in text.split() if w[0].isupper()]
        if len(words) >= 2:
            return " ".join(words[:2])
    return None


def _extract_preferred_contact(text: str) -> str | None:
    """Extract preferred contact method."""
    text_lower = text.lower()
    if "email" in text_lower:
        return "email"
    if "phone" in text_lower or "call" in text_lower:
        return "phone"
    if "text" in text_lower or "sms" in text_lower:
        return "sms"
    return None


def _extract_state(text: str) -> str | None:
    """Extract US state from text."""
    text_lower = text.lower()
    for state in US_STATES:
        if state in text_lower:
            return state.title()
    return None


def _extract_boolean(text: str) -> bool | None:
    """Extract boolean value from text."""
    text_lower = text.lower()
    if any(word in text_lower for word in ["don't", "dont", "never", "no,"]):
        return False
    if any(word in text_lower for word in ["yes", "have", "do have"]):
        return True
    return None


def _extract_domain_from_text(text: str) -> str | None:
    """Extract legal domain from text using keywords."""
    text_lower = text.lower()
    for domain, keywords in DOMAIN_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return domain.value
    return None


class DumbLLM(BaseLLM):
    """Deterministic LLM for testing."""

    def __init__(self, config: LLMConfig | None = None) -> None:
        super().__init__(config)
        self.call_count = 0

    async def generate(self, prompt: str, state: ConversationState | None = None) -> LLMResponse:
        self.call_count += 1
        if "contact" in prompt.lower() or "name" in prompt.lower():
            response = self._generate_contact_response(state)
        elif "legal" in prompt.lower() or "issue" in prompt.lower():
            response = self._generate_issue_response(state)
        else:
            response = "I understand. Please tell me more."
        return LLMResponse(
            content=response,
            tool_calls=[],
            finish_reason="stop",
            tokens_used=len(response.split()),
        )

    async def classify_domain(self, issue_summary: str, domain_descriptions: str) -> str:
        result = _extract_domain_from_text(issue_summary)
        return result or LegalDomain.LANDLORD_TENANT.value

    async def extract_fields(
        self, text: str, fields: list[str], phase: str, domain: str | None = None
    ) -> dict[str, Any]:
        if phase == "contact":
            return self._extract_contact_fields(text, fields)
        if phase == "classification":
            return self._extract_classification_fields(text, fields)
        if phase == "domain":
            return self._extract_domain_fields(text, fields)
        return {}

    def _generate_contact_response(self, state: ConversationState | None) -> str:
        if state is None:
            return "May I have your full name?"
        missing = state.get("missing_fields", [])
        if "full_name" in missing:
            return "May I have your full name?"
        if "email" in missing:
            return "What is the best email to reach you?"
        if "phone" in missing:
            return "What phone number should we use?"
        if "preferred_contact" in missing:
            return "Do you prefer email, phone, or text message?"
        return "Thank you. Let me confirm your information."

    def _generate_issue_response(self, state: ConversationState | None) -> str:
        if state is None:
            return "Can you briefly describe your legal issue?"
        issue_data = state.get("issue_data", {})
        if "issue_summary" not in issue_data:
            return "Can you briefly describe your legal issue?"
        if "legal_domain" not in issue_data:
            domain = issue_data.get("suggested_domain", "landlord_tenant")
            msg = f"Based on your description, this appears to be a {domain} matter."
            return f"{msg} Would you agree?"
        return "Thank you for confirming."

    def _extract_contact_fields(self, text: str, fields: list[str]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if "full_name" in fields:
            name = _extract_name(text)
            if name:
                result["full_name"] = name
        if "email" in fields:
            email_match = re.search(EMAIL_PATTERN, text)
            if email_match:
                result["email"] = email_match.group(0)
        if "phone" in fields:
            phone_match = re.search(PHONE_PATTERN, text)
            if phone_match:
                result["phone"] = phone_match.group(0)
        if "preferred_contact" in fields:
            contact = _extract_preferred_contact(text)
            if contact:
                result["preferred_contact"] = contact
        return result

    def _extract_classification_fields(self, text: str, fields: list[str]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if "issue_summary" in fields and len(text) > 10:
            result["issue_summary"] = text[:500]
        if "legal_domain" in fields:
            domain = _extract_domain_from_text(text)
            if domain:
                result["legal_domain"] = domain
        if "domain_confirmed" in fields:
            confirmed = _extract_boolean(text)
            if confirmed is not None:
                result["domain_confirmed"] = confirmed
        return result

    def _extract_domain_fields(self, text: str, fields: list[str]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if "state" in fields:
            state = _extract_state(text)
            if state:
                result["state"] = state
        if "deposit_amount" in fields:
            amounts = re.findall(r"\$([\d,]+)", text)
            if not amounts:
                amounts = re.findall(r"([\d,]+)\s*dollars?", text, re.IGNORECASE)
            if amounts:
                result["deposit_amount"] = float(amounts[0].replace(",", ""))
        for field in BOOL_FIELDS:
            if field in fields:
                value = _extract_boolean(text)
                if value is not None:
                    result[field] = value
        return result

    async def classify_review_response(
        self,
        user_message: str,
        phase: str,
        current_data: dict[str, Any] | None = None,
        domain: str | None = None,
    ) -> ReviewConfirmationClassification:
        """Classify user's response to review confirmation using keyword matching."""
        user_lower = user_message.lower().strip()

        affirmative_words = [
            "yes",
            "correct",
            "right",
            "looks good",
            "that's right",
            "ok",
            "okay",
            "sure",
            "accurate",
            "perfect",
            "confirms",
            "confirmed",
            "good",
            "sounds good",
        ]
        negative_words = [
            "no,",
            "wrong",
            "incorrect",
            "change",
            "edit",
            "fix",
            "update",
            "actually",
            "not,",
            "but,",
        ]

        is_affirmative = any(word in user_lower for word in affirmative_words)
        is_negative = any(word in user_lower for word in negative_words)

        if is_affirmative and not is_negative:
            return ReviewConfirmationClassification(is_affirmative=True)

        if is_affirmative and is_negative:
            first_affirmative = min(
                (user_lower.find(word) for word in affirmative_words if word in user_lower),
                default=float("inf"),
            )
            first_negative = min(
                (user_lower.find(word) for word in negative_words if word in user_lower),
                default=float("inf"),
            )
            if first_affirmative < first_negative:
                return ReviewConfirmationClassification(is_affirmative=True)
            if user_lower.startswith("actually") and "yes" in user_lower:
                return ReviewConfirmationClassification(is_affirmative=True)

        if is_negative:
            corrections = self._extract_corrections(user_message, phase, domain)
            # Filter out corrections that are the same as current values
            if corrections and current_data:
                filtered = {}
                for field, value in corrections.items():
                    current_value = current_data.get(field)
                    if (
                        str(value).lower().strip() != str(current_value).lower().strip()
                        if current_value
                        else True
                    ):
                        filtered[field] = value
                corrections = filtered if filtered else None
            return ReviewConfirmationClassification(
                is_affirmative=False,
                corrections=corrections if corrections else None,
            )

        if not is_affirmative and not is_negative:
            corrections = self._extract_corrections(user_message, phase, domain)
            if corrections:
                return ReviewConfirmationClassification(
                    is_affirmative=False,
                    corrections=corrections,
                )

        return ReviewConfirmationClassification(
            is_affirmative=False,
            needs_clarification=True,
        )

    def _extract_corrections(
        self, text: str, phase: str, domain: str | None = None
    ) -> dict[str, Any]:
        """Extract field corrections from user message."""
        if phase == "contact":
            return self._extract_contact_fields(
                text, ["full_name", "email", "phone", "preferred_contact"]
            )
        if phase == "classification":
            return self._extract_classification_fields(
                text, ["issue_summary", "legal_domain", "domain_confirmed"]
            )
        if phase == "domain":
            domain = domain or "landlord_tenant"
            domain_config = get_domain_config(domain)
            if domain_config:
                fields = [f.name for f in domain_config.fields]
            else:
                fields = ["state", "deposit_amount"]
            return self._extract_domain_fields(text, fields)
        return {}
