"""ReviewClassifier - classifies user response to review confirmation."""

import json
import logging
from typing import Any

from legal_intake.llm.base import BaseLLM
from legal_intake.llm.facade import ReviewResponseModel
from legal_intake.llm.phase_fields import get_fields_for_phase
from legal_intake.llm.review_prompts import REVIEW_CLASSIFICATION_PROMPT
from legal_intake.llm.schemas import ReviewConfirmationClassification

logger = logging.getLogger(__name__)


def is_phone_field(field: str) -> bool:
    """Check if field is a phone-like field."""
    phone_fields = ["phone", "mobile", "tel"]
    return field in phone_fields or "phone" in field.lower()


def extract_phone_digits(value: str) -> str | None:
    """Extract only digits from a phone-like field value.

    Returns None if the field doesn't appear to be a phone number.
    """
    if not value:
        return None

    # Check if it looks like a phone number (has digits and typical phone chars)
    value_lower = value.lower()
    has_digit = any(c.isdigit() for c in value)
    has_phone_chars = any(c in value_lower for c in ["-", "(", ")", " "]) or len(value) >= 10

    if has_digit and has_phone_chars:
        return "".join(c for c in value if c.isdigit())

    return None


def filter_corrections(
    corrections: dict[str, str],
    current_data: dict[str, Any],
) -> dict[str, str] | None:
    """Filter corrections that match current values."""
    filtered = {}
    for field, value in corrections.items():
        current_value = current_data.get(field)
        if current_value is None:
            filtered[field] = value
            continue

        new_str = str(value).lower().strip()
        current_str = str(current_value).lower().strip()

        if is_phone_field(field):
            new_digits = extract_phone_digits(new_str)
            current_digits = extract_phone_digits(current_str)
            if new_digits == current_digits or new_digits == current_digits[-10:]:
                continue

        if new_str != current_str:
            filtered[field] = value

    return filtered if filtered else None


class ReviewClassifier:
    """Classifies user response to review confirmation."""

    def __init__(self, llm: BaseLLM) -> None:
        """Initialize classifier with LLM."""
        self._llm = llm

    async def classify(
        self,
        user_message: str,
        phase: str,
        current_data: dict[str, Any] | None = None,
        domain: str | None = None,
    ) -> ReviewConfirmationClassification:
        """Classify user's response to review confirmation."""
        self._llm.call_count += 1
        call_id = self._llm.call_count
        logger.info(f"[LiteLLM #{call_id}] classify_review for phase={phase}, domain={domain}")

        valid_fields = get_fields_for_phase(phase, domain)
        data_context = json.dumps(current_data or {}, default=str)
        valid_fields_str = ", ".join(valid_fields)

        system_msg = REVIEW_CLASSIFICATION_PROMPT.format(
            data_context=data_context,
            valid_fields_str=valid_fields_str,
        )

        client = self._llm.get_instructor_client()

        result = await client.chat.completions.create(
            model="default",
            response_model=ReviewResponseModel,
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_message},
            ],
            temperature=self._llm.config.temperature,
            max_retries=3,
        )

        logger.info(
            f"[LiteLLM #{call_id}] classify_review success: affirmative={result.is_affirmative}"
        )

        return self.apply_post_processing(result, current_data)

    def apply_post_processing(
        self,
        result: ReviewResponseModel,
        current_data: dict[str, Any] | None,
    ) -> ReviewConfirmationClassification:
        """Apply post-processing to classification result."""
        if not result.corrections or not current_data:
            return ReviewConfirmationClassification(
                is_affirmative=result.is_affirmative,
                corrections=result.corrections,
                needs_clarification=result.needs_clarification,
            )

        filtered = filter_corrections(result.corrections, current_data)

        return ReviewConfirmationClassification(
            is_affirmative=filtered is None,
            corrections=filtered,
            needs_clarification=result.needs_clarification,
        )
