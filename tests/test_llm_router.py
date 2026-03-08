"""Tests for LLM router module."""

import pytest

from legal_intake.llm.base import LLMConfig
from legal_intake.llm.router import build_model_list


class TestBuildModelList:
    """Tests for build_model_list function."""

    def test_build_model_list_groq(self):
        """Test model list building for Groq provider."""
        config = LLMConfig(provider="groq", model="llama-3.1-70b")
        models = build_model_list(config, rpm=60)

        assert len(models) == 1
        assert models[0]["model_name"] == "default"
        assert "groq/llama-3.1-70b" in models[0]["litellm_params"]["model"]
        assert models[0]["litellm_params"]["rpm"] == 60

    def test_build_model_list_nvidia(self):
        """Test model list building for NVIDIA provider."""
        config = LLMConfig(provider="nvidia", model="kimi-k2-instruct")
        models = build_model_list(config, rpm=30)

        assert len(models) == 1
        assert models[0]["model_name"] == "default"
        assert "nvidia_nim/kimi-k2-instruct" in models[0]["litellm_params"]["model"]
        assert models[0]["litellm_params"]["rpm"] == 30

    def test_build_model_list_openai_default(self):
        """Test default provider (openai)."""
        config = LLMConfig(provider="openai", model="gpt-4")
        models = build_model_list(config, rpm=120)

        assert len(models) == 1
        assert models[0]["model_name"] == "default"
        assert models[0]["litellm_params"]["model"] == "gpt-4"
        assert models[0]["litellm_params"]["rpm"] == 120

    def test_build_model_list_default_model(self):
        """Test default model when none provided."""
        config = LLMConfig(provider="groq")
        models = build_model_list(config, rpm=60)

        assert "moonshotai/kimi-k2-instruct" in models[0]["litellm_params"]["model"]

    def test_build_model_list_uses_default_rpm(self):
        """Test that default RPM is used when not specified."""
        config = LLMConfig(provider="groq", model="llama-3.1-70b")
        models = build_model_list(config)

        # Should use default from settings (but we pass rpm explicitly in test)
        assert models[0]["litellm_params"]["rpm"] is not None


class TestLLMClient:
    """Tests for LLMClient class."""

    def test_llm_client_init(self):
        """Test LLMClient initialization."""
        from legal_intake.llm.router import LLMClient

        config = LLMConfig(provider="groq", model="llama-3.1-70b")
        client = LLMClient(config)

        assert client._config.provider == "groq"
        assert client._config.model == "llama-3.1-70b"

    def test_llm_client_close(self):
        """Test LLMClient close resets router."""
        from legal_intake.llm.router import LLMClient

        config = LLMConfig(provider="groq", model="llama-3.1-70b")
        client = LLMClient(config)

        # Close should not raise
        client.close()
        assert client._router is None
