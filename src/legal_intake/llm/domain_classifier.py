"""DomainClassifier - classifies legal domain from issue description."""

import logging

from legal_intake.config import get_all_domain_descriptions
from legal_intake.llm.base import BaseLLM
from legal_intake.llm.facade import normalize_domain

logger = logging.getLogger(__name__)


class DomainClassifier:
    """Classifies legal domain from issue description."""

    def __init__(self, llm: BaseLLM) -> None:
        """Initialize classifier with LLM.

        Args:
            llm: LLM instance for classification
        """
        self._llm = llm

    async def classify(
        self,
        issue_summary: str,
        domain_descriptions: str = "",
    ) -> str:
        """Classify the legal domain from issue summary.

        Args:
            issue_summary: Description of the legal issue
            domain_descriptions: Optional domain descriptions (if empty, uses config)

        Returns:
            Domain key (e.g., "landlord_tenant", "personal_injury")
        """
        if not domain_descriptions:
            domains = get_all_domain_descriptions()
            domain_descriptions = list(domains.keys())

        prompt = (
            f"Classify this legal issue into one of these domains:\n"
            f"{domain_descriptions}\n\n"
            f"Issue: {issue_summary}\n\n"
            f"Respond with ONLY the domain name."
        )

        response = await self._llm.generate(prompt)

        default_domain = (
            list(get_all_domain_descriptions().keys())[0]
            if get_all_domain_descriptions()
            else "personal_injury"
        )
        return normalize_domain(response.content.strip()) or default_domain
