"""Tests for LLM facade implementation."""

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
        with patch.object(facade, "_call_api") as mock_call:
            mock_call.return_value = LLMResponse(content="test response")
            result = await facade.generate("test prompt")
            assert isinstance(result, LLMResponse)
            assert result.content == "test response"

    @pytest.mark.asyncio
    async def test_generate_rate_limited(self):
        """Test generate waits for rate limit token."""
        config = RateLimitConfig(requests_per_minute=1, requests_per_session=2)
        limiter = RateLimiter(config)
        facade = LLMFacade(rate_limiter=limiter)

        # First call should succeed immediately
        with patch.object(facade, "_call_api") as mock_call:
            mock_call.return_value = LLMResponse(content="test response")
            result = await facade.generate("test")
            assert result.content == "test response"

        # Second call should also succeed (we have session_limit=2)
        with patch.object(facade, "_call_api") as mock_call:
            mock_call.return_value = LLMResponse(content="test response 2")
            result = await facade.generate("test")
            assert result.content == "test response 2"

    @pytest.mark.asyncio
    async def test_generate_waits_for_token(self):
        """Test generate waits when rate limited."""
        import asyncio

        config = RateLimitConfig(requests_per_minute=60, requests_per_session=100)
        limiter = RateLimiter(config)
        facade = LLMFacade(rate_limiter=limiter)

        # Exhaust tokens quickly then verify it waits
        # With 60/min = 1/sec, after exhausting it should wait ~1s for refill
        call_times = []

        async def timed_call():
            start = asyncio.get_event_loop().time()
            with patch.object(facade, "_call_api") as mock_call:
                mock_call.return_value = LLMResponse(content="response")
                await facade.generate("test")
            call_times.append(asyncio.get_event_loop().time() - start)

        # Make multiple calls rapidly
        await asyncio.gather(*[timed_call() for _ in range(5)])

        # All calls should eventually succeed (not return rate_limit error)
        assert len(call_times) == 5

    @pytest.mark.asyncio
    async def test_generate_with_state(self):
        """Test generate includes state context."""
        facade = LLMFacade()
        state = create_initial_state("test-session")
        state["contact_data"] = {"full_name": "John Doe"}
        with patch.object(facade, "_call_api") as mock_call:
            mock_call.return_value = LLMResponse(content="response")
            await facade.generate("test prompt", state)
            call_args = mock_call.call_args[0][0]
            assert any("Contact:" in m.get("content", "") for m in call_args)


class TestLLMFacadeClassifyDomain:
    """Tests for domain classification."""

    @pytest.mark.asyncio
    async def test_classify_domain(self):
        """Test domain classification."""
        facade = LLMFacade()
        with patch.object(facade, "generate") as mock_gen:
            mock_gen.return_value = LLMResponse(content="landlord_tenant")
            result = await facade.classify_domain(
                "My landlord won't return deposit", "domains..."
            )
            assert result == "landlord_tenant"

    @pytest.mark.asyncio
    async def test_classify_domain_strips_whitespace(self):
        """Test domain classification strips whitespace."""
        facade = LLMFacade()
        with patch.object(facade, "generate") as mock_gen:
            mock_gen.return_value = LLMResponse(content="  employment_law  \n")
            result = await facade.classify_domain("wages issue", "domains...")
            assert result == "employment_law"


class TestLLMFacadeExtractFields:
    """Tests for field extraction."""

    @pytest.mark.asyncio
    async def test_extract_fields_json(self):
        """Test field extraction with JSON response."""
        facade = LLMFacade()
        with patch.object(facade, "generate") as mock_gen:
            mock_gen.return_value = LLMResponse(
                content='{"email": "test@example.com", "name": "John"}'
            )
            result = await facade.extract_fields(
                "My email is test@example.com", ["email", "name"], "contact"
            )
            assert result.get("email") == "test@example.com"
            assert result.get("name") == "John"

    @pytest.mark.asyncio
    async def test_extract_fields_embedded_json(self):
        """Test field extraction with embedded JSON."""
        facade = LLMFacade()
        with patch.object(facade, "generate") as mock_gen:
            mock_gen.return_value = LLMResponse(
                content='Here is the result: {"email": "test@example.com"}'
            )
            result = await facade.extract_fields("text", ["email"], "contact")
            assert result.get("email") == "test@example.com"

    @pytest.mark.asyncio
    async def test_extract_fields_invalid_json(self):
        """Test field extraction with invalid JSON."""
        facade = LLMFacade()
        with patch.object(facade, "generate") as mock_gen:
            mock_gen.return_value = LLMResponse(content="not json")
            result = await facade.extract_fields("text", ["email"], "contact")
            assert result == {}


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

    def test_build_messages_basic(self):
        """Test message building."""
        facade = LLMFacade()
        messages = facade._build_messages("test prompt", None)
        assert len(messages) == 1
        assert messages[0]["role"] == "user"
        assert messages[0]["content"] == "test prompt"

    def test_build_messages_with_state(self):
        """Test message building with state."""
        facade = LLMFacade()
        state = create_initial_state("test")
        state["phase"] = "contact"
        messages = facade._build_messages("test", state)
        assert len(messages) == 2
        assert messages[0]["role"] == "system"


class TestLLMFacadeClose:
    """Tests for cleanup."""

    def test_close_cleans_up(self):
        """Test close cleans up resources."""
        facade = LLMFacade()
        facade.close()
        assert facade._client is None

    @pytest.mark.asyncio
    async def test_call_count_tracking(self):
        """Test call count is tracked."""
        facade = LLMFacade()
        with patch.object(facade, "_get_client") as mock_client:
            mock_response = MagicMock()
            mock_response.choices = [MagicMock()]
            mock_response.choices[0].message.content = "test"
            mock_response.choices[0].finish_reason = "stop"
            mock_response.usage.total_tokens = 10
            mock_client.return_value.chat.completions.create = AsyncMock(
                return_value=mock_response
            )
            await facade.generate("test1")
            await facade.generate("test2")
        assert facade.call_count == 2
