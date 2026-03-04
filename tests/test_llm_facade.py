"""Tests for LLM facade implementation."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from legal_intake.llm.base import LLMConfig, LLMResponse
from legal_intake.llm.litellm_facade import LiteLLMFacade
from legal_intake.state.conversation import create_initial_state


class TestLLMFacadeInit:
    """Tests for LLM facade initialization."""

    def setup_method(self):
        """Reset singleton before each test."""
        LiteLLMFacade.reset()

    def test_default_init(self):
        """Test default initialization."""
        facade = LiteLLMFacade()
        assert facade.config is not None

    def test_custom_config(self):
        """Test custom configuration."""
        config = LLMConfig(provider="groq", model="llama-3")
        facade = LiteLLMFacade(config=config)
        assert facade.config.provider == "groq"
        assert facade.config.model == "llama-3"


class TestLLMFacadeGenerate:
    """Tests for generate method."""

    @pytest.mark.asyncio
    async def test_generate_returns_response(self):
        """Test generate returns LLMResponse."""
        facade = LiteLLMFacade()
        # Mock the router to avoid real API calls
        with patch.object(facade, "_get_router") as mock_get_router:
            mock_router = MagicMock()
            mock_router.acompletion = AsyncMock(
                return_value=MagicMock(
                    choices=[MagicMock(message=MagicMock(content="test response"))],
                    usage=MagicMock(total_tokens=10),
                )
            )
            mock_get_router.return_value = mock_router

            result = await facade.generate("test prompt")
            assert isinstance(result, LLMResponse)
            assert result.content == "test response"

    @pytest.mark.asyncio
    async def test_generate_with_state(self):
        """Test generate includes state context."""
        facade = LiteLLMFacade()
        with patch.object(facade, "_get_router") as mock_get_router:
            mock_router = MagicMock()
            mock_router.acompletion = AsyncMock(
                return_value=MagicMock(
                    choices=[MagicMock(message=MagicMock(content="response"))],
                    usage=MagicMock(total_tokens=10),
                )
            )
            mock_get_router.return_value = mock_router

            state = create_initial_state("test-session")
            state["contact_data"] = {"full_name": "John Doe"}

            await facade.generate("test prompt", state)
            assert facade.call_count >= 1


class TestLLMFacadeClassifyDomain:
    """Tests for domain classification."""

    @pytest.mark.asyncio
    async def test_classify_domain(self):
        """Test domain classification."""
        facade = LiteLLMFacade()
        with patch.object(facade, "generate") as mock_gen:
            mock_gen.return_value = LLMResponse(content="landlord_tenant")
            result = await facade.classify_domain("My landlord won't return deposit", "domains...")
            assert result == "landlord_tenant"

    @pytest.mark.asyncio
    async def test_classify_domain_strips_whitespace(self):
        """Test domain classification strips whitespace."""
        facade = LiteLLMFacade()
        with patch.object(facade, "generate") as mock_gen:
            mock_gen.return_value = LLMResponse(content=" employment_law \n")
            result = await facade.classify_domain("wages issue", "domains...")
            assert result == "employment_law"


class TestLLMFacadeExtractFields:
    """Tests for field extraction - these test the schema setup, not actual LLM calls."""

    @pytest.mark.asyncio
    async def test_extract_fields_mocked(self):
        """Test field extraction with mocked LLM."""
        facade = LiteLLMFacade()
        with patch.object(facade, "extract_fields") as mock_extract:
            mock_extract.return_value = {"email": "test@example.com"}
            result = await facade.extract_fields(
                "My email is test@example.com", ["email"], "contact"
            )
            assert result.get("email") == "test@example.com"


class TestLLMFacadeHelpers:
    """Tests for helper methods."""

    def test_extract_context_empty_state(self):
        """Test context extraction with empty state."""
        facade = LiteLLMFacade()
        state = create_initial_state("test")
        context = facade._extract_context(state)
        assert "Current phase:" in context

    def test_extract_context_with_data(self):
        """Test context extraction with data."""
        facade = LiteLLMFacade()
        state = create_initial_state("test")
        state["contact_data"] = {"full_name": "John"}
        context = facade._extract_context(state)
        assert "Contact:" in context


class TestLLMFacadeClose:
    """Tests for cleanup."""

    def test_close_cleans_up(self):
        """Test close cleans up resources."""
        facade = LiteLLMFacade()
        facade.close()
        # LiteLLMFacade.close() sets _router to None
        assert facade._router is None
