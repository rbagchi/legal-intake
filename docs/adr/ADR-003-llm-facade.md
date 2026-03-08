# ADR-003: LLMFacade with LiteLLM Router

**Date:** 2026-03-01  
**Status:** Accepted  
**Author:** Ranjan

## Context

The system needs to support multiple LLM providers (OpenAI, Groq, NVIDIA, Anthropic) with:
- Automatic fallback when one provider fails
- Consistent interface regardless of provider
- Cost tracking and model selection

## Decision

We use **LiteLLM** as the unified interface:
- `LLMFacade` wraps LiteLLM's `completion` and `acompletion`
- LiteLLM handles provider-specific authentication, retries, and response formatting
- Model selection configured via `config/agents/*.yaml`

The facade also handles:
- Structured output using Pydantic models (Instructor)
- Prompt building from config
- Field extraction with schema validation

## Consequences

### Positive
- Single interface for all providers
- Automatic retries and fallbacks
- Easy to add new providers via LiteLLM
- Structured output support via Instructor

### Negative
- Large class (~576 lines before refactor)
- Tight coupling to LiteLLM library
- Some provider-specific quirks still leak through

## Alternatives Considered

1. **Direct provider SDKs**: More control but more boilerplate
2. **LangChain**: Too heavy for our needs
3. **OpenAI-compatible server**: Would lose provider diversity
