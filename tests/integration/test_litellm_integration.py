"""Integration tests for LiteLLM facade with real API calls.

These tests are for verifying actual LLM API integration and should be run
separately from unit tests. They require API keys and make real network calls.
"""

import os
import warnings

import pytest

from legal_intake.llm.litellm_facade import get_litellm_facade

# Suppress LiteLLM async logging warnings
warnings.filterwarnings("ignore", message="coroutine.*was never awaited", category=RuntimeWarning)


class TestLiteLLMIntegration:
    """Integration tests for LiteLLM facade."""

    @pytest.mark.skipif(
        not os.getenv("NVIDIA_API_KEY"),
        reason="Requires NVIDIA_API_KEY environment variable",
    )
    @pytest.mark.asyncio
    async def test_extract_fields_real(self):
        """Test field extraction with real LLM."""
        facade = get_litellm_facade()
        result = await facade.extract_fields(
            "My email is test@example.com and phone is 555-1234",
            ["email", "phone"],
            "contact",
        )
        assert "email" in result
        assert result["email"] == "test@example.com"
        assert "phone" in result
        assert result["phone"] == "555-1234"

    @pytest.mark.skipif(
        not os.getenv("NVIDIA_API_KEY"),
        reason="Requires NVIDIA_API_KEY environment variable",
    )
    @pytest.mark.asyncio
    async def test_classify_domain_real(self):
        """Test domain classification with real LLM."""
        facade = get_litellm_facade()
        domain_descriptions = "landlord_tenant, family_law, employment_law"
        result = await facade.classify_domain(
            "My landlord won't return my security deposit", domain_descriptions
        )
        assert result == "landlord_tenant"

    @pytest.mark.skipif(
        not os.getenv("NVIDIA_API_KEY"),
        reason="Requires NVIDIA_API_KEY environment variable",
    )
    @pytest.mark.asyncio
    async def test_generate_real(self):
        """Test text generation with real LLM."""
        facade = get_litellm_facade()
        response = await facade.generate("Say hello")
        assert isinstance(response.content, str)
        assert len(response.content) > 0
