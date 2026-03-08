"""Field extraction using Instructor."""

import logging
from typing import Any

from pydantic import BaseModel

from legal_intake.config import get_phase_config, get_domain_config, get_default_domain
from legal_intake.config.loader import get_cached_schema
from legal_intake.llm.base import BaseLLM

logger = logging.getLogger(__name__)


class FieldExtractor:
    """Extracts structured fields from user messages using Instructor.

    Supports extraction for contact, classification, and domain-specific phases.
    """

    def __init__(self, llm: BaseLLM) -> None:
        """Initialize field extractor with LLM.

        Args:
            llm: LLM instance for extraction
        """
        self._llm = llm

    async def extract_contact(self, text: str) -> dict[str, Any]:
        """Extract contact information from text.

        Args:
            text: User message text

        Returns:
            Dictionary of extracted contact fields
        """
        config = get_phase_config("contact")
        if not config:
            raise ValueError("Failed to get contact config")

        schema = get_cached_schema(config)
        system_msg = config.system_prompt

        return await self._extract_with_schema(text, schema, system_msg)

    async def extract_classification(self, text: str) -> dict[str, Any]:
        """Extract classification fields from text.

        Args:
            text: User message text

        Returns:
            Dictionary of extracted classification fields
        """
        config = get_phase_config("classification")
        if not config:
            raise ValueError("Failed to get classification config")

        schema = get_cached_schema(config)
        system_msg = config.system_prompt

        # Handle DOMAINS placeholder
        if "{{DOMAINS}}" in system_msg:
            from legal_intake.config import get_all_domain_summaries

            system_msg = system_msg.replace("{{DOMAINS}}", get_all_domain_summaries())

        return await self._extract_with_schema(text, schema, system_msg)

    async def extract_domain(self, text: str, domain: str | None = None) -> dict[str, Any]:
        """Extract domain-specific fields from text.

        Args:
            text: User message text
            domain: Legal domain (defaults to configured default)

        Returns:
            Dictionary of extracted domain fields
        """
        domain_key = domain or get_default_domain()
        config = get_domain_config(domain_key)

        if config:
            schema = get_cached_schema(config)
            system_msg = config.system_prompt
        else:
            from legal_intake.llm.facade import DomainExtraction

            schema = DomainExtraction
            system_msg = "Extract domain-specific information about the user's legal situation."

        return await self._extract_with_schema(text, schema, system_msg)

    async def _extract_with_schema(
        self,
        text: str,
        schema: type[BaseModel],
        system_msg: str,
    ) -> dict[str, Any]:
        """Generic extraction with schema.

        Args:
            text: User message text
            schema: Pydantic model for extraction
            system_msg: System prompt for extraction

        Returns:
            Extracted fields as dictionary
        """
        client = self._llm.get_instructor_client()

        result = await client.chat.completions.create(
            model="default",
            response_model=schema,
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": text},
            ],
            temperature=self._llm.config.temperature,
            max_retries=3,
        )

        data = result.model_dump()

        # Normalize legal_domain if present
        if "legal_domain" in data and data["legal_domain"]:
            from legal_intake.llm.facade import normalize_domain

            data["legal_domain"] = normalize_domain(data["legal_domain"])

        # Filter out None values
        return {k: v for k, v in data.items() if v is not None}
