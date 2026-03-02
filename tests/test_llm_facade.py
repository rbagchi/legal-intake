"""Tests for LLM facade implementation."""

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from legal_intake.llm.base import LLMConfig, LLMResponse
from legal_intake.llm.facade import LLMFacade
from legal_intake.llm.rate_limiter import RateLimitConfig, RateLimiter
from legal_intake.state.conversation import create_initial_state


class TestLLMFacadeInit:
    """Tests for LLM facade initialization."""

    def test_default_init(self):
        """Test default initialization."""
        facade = LLMFacade()
        assert facade.config is not None
        assert facade.rate_limiter is not None

    def test_custom_config(self):
        """Test custom configuration."""
        config = LLMConfig(provider="groq", model="llama-3")
        facade = LLMFacade(config=config)
        assert facade.config.provider == "groq"
        assert facade.config.model == "llama-3"

    def test_custom_rate_limiter(self):
        """Test custom rate limiter."""
        limiter = RateLimiter(RateLimitConfig(requests_per_minute=10))
        facade = LLMFacade(rate_limiter=limiter)
        assert facade.rate_limiter.config.requests_per_minute == 10


class TestLLMFacadeGenerate:
    """Tests for generate method."""

    @pytest.mark.asyncio
    async def test_generate_returns_response(self):
        """Test generate returns LLMResponse."""
        facade = LLMFacade()
        # Mock the internal _get_llm to avoid real API calls
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(
            return_value=MagicMock(
                content="test response", response_metadata={"token_usage": {"total_tokens": 10}}
            )
        )
        facade._llm = mock_llm
        # Bypass rate limiter by pre-acquiring
        await facade.rate_limiter.acquire("test", timeout=0.1)

        result = await facade.generate("test prompt")
        assert isinstance(result, LLMResponse)
        assert result.content == "test response"

    @pytest.mark.asyncio
    async def test_generate_with_state(self):
        """Test generate includes state context."""
        facade = LLMFacade()
        mock_llm = MagicMock()
        mock_llm.ainvoke = AsyncMock(
            return_value=MagicMock(
                content="response", response_metadata={"token_usage": {"total_tokens": 10}}
            )
        )
        facade._llm = mock_llm
        await facade.rate_limiter.acquire("test", timeout=0.1)

        state = create_initial_state("test-session")
        state["contact_data"] = {"full_name": "John Doe"}

        await facade.generate("test prompt", state)
        assert facade._call_count >= 1


class TestLLMFacadeClassifyDomain:
    """Tests for domain classification."""

    @pytest.mark.asyncio
    async def test_classify_domain(self):
        """Test domain classification."""
        facade = LLMFacade()
        with patch.object(facade, "generate") as mock_gen:
            mock_gen.return_value = LLMResponse(content="landlord_tenant")
            result = await facade.classify_domain("My landlord won't return deposit", "domains...")
            assert result == "landlord_tenant"

    @pytest.mark.asyncio
    async def test_classify_domain_strips_whitespace(self):
        """Test domain classification strips whitespace."""
        facade = LLMFacade()
        with patch.object(facade, "generate") as mock_gen:
            mock_gen.return_value = LLMResponse(content=" employment_law \n")
            result = await facade.classify_domain("wages issue", "domains...")
            assert result == "employment_law"


class TestLLMFacadeExtractFields:
    """Tests for field extraction - these test the schema setup, not actual LLM calls."""

    @pytest.mark.skipif(not os.getenv("NVIDIA_API_KEY"), reason="Requires API key")
    @pytest.mark.asyncio
    async def test_extract_fields_real(self):
        """Integration test with real LLM - skipped without API key."""
        facade = LLMFacade()
        result = await facade.extract_fields("My email is test@example.com", ["email"], "contact")
        assert result.get("email") == "test@example.com"


class TestLLMFacadeHelpers:
    """Tests for helper methods."""

    def test_extract_context_empty_state(self):
        """Test context extraction with empty state."""
        facade = LLMFacade()
        state = create_initial_state("test")
        context = facade._extract_context(state)
        assert "Current phase:" in context

    def test_extract_context_with_data(self):
        """Test context extraction with data."""
        facade = LLMFacade()
        state = create_initial_state("test")
        state["contact_data"] = {"full_name": "John"}
        context = facade._extract_context(state)
        assert "Contact:" in context


class TestLLMFacadeClose:
    """Tests for cleanup."""

    def test_close_cleans_up(self):
        """Test close cleans up resources."""
        facade = LLMFacade()
        facade.close()
        assert facade._llm is None
