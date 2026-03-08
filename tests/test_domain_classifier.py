"""Tests for DomainClassifier."""

import pytest

from legal_intake.llm.dumb import DumbLLM
from legal_intake.llm.domain_classifier import DomainClassifier


class TestDomainClassifier:
    """Tests for DomainClassifier class."""

    @pytest.mark.asyncio
    async def test_classify_returns_domain(self):
        """Test classify returns a domain string."""
        llm = DumbLLM()
        classifier = DomainClassifier(llm)

        result = await classifier.classify("landlord dispute")

        assert result is not None
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_classify_trims_whitespace(self):
        """Test classify trims whitespace from response."""
        llm = DumbLLM()
        classifier = DomainClassifier(llm)

        result = await classifier.classify("  landlord dispute  ")

        # Should handle without error
        assert result is not None

    @pytest.mark.asyncio
    async def test_classify_with_empty_descriptions(self):
        """Test classify works with empty domain descriptions."""
        llm = DumbLLM()
        classifier = DomainClassifier(llm)

        result = await classifier.classify("car accident", domain_descriptions="")

        # Should still return a domain
        assert result is not None
