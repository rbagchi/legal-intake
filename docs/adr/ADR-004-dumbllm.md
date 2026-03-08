# ADR-004: DumbLLM Testing Pattern

**Date:** 2026-03-01  
**Status:** Accepted  
**Author:** Ranjan

## Context

Testing LLM-based systems is difficult because:
- Real API calls are slow and expensive
- Responses are non-deterministic
- Need to test agent logic, not LLM behavior

## Decision

We created `DumbLLM` - a fake LLM that:
- Returns predetermined responses based on input patterns
- Implements the same `BaseLLM` interface as real LLM
- Enables fast, deterministic unit tests

```python
class DumbLLM(BaseLLM):
    def generate(self, prompt: str) -> LLMResponse:
        if "name" in prompt.lower():
            return LLMResponse(content="Jordan Mitchell")
        ...
```

## Consequences

### Positive
- Fast test execution (no API calls)
- Deterministic, reproducible tests
- Can test error handling, edge cases
- Good for agent behavior, not LLM quality

### Negative
- Doesn't test actual LLM quality
- Need to maintain response mappings
- Some tests still need real LLM (integration)

## Alternatives Considered

1. **Mock with unittest.mock**: Doesn't capture interface needs
2. **Record/replay**: Brittle, hard to maintain
3. **Test with real LLM**: Too slow for CI
