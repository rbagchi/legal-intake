# ADR-002: YAML-Driven Configuration

**Date:** 2026-03-01  
**Status:** Accepted  
**Author:** Ranjan

## Context

The system needed to support multiple legal domains (personal_injury, landlord_tenant, immigration, etc.) with different:
- Required fields
- Follow-up questions
- System prompts

## Decision

All domain-specific and phase-specific configuration lives in YAML files:
- `config/agents/contact.yaml` - Contact phase config
- `config/agents/classification.yaml` - Classification phase config  
- `config/agents/domains/{domain}.yaml` - Domain-specific configs
- `config/domains.yaml` - Domain descriptions and metadata
- `config/interview_prompts.yaml` - Interview prompts and empathy config

The `AgentConfig` class parses these into typed Pydantic models.

## Consequences

### Positive
- Add new domain without code changes
- Non-developers can modify prompts/fields
- Consistent structure across all configs
- Easy to version control changes

### Negative
- YAML can be harder to debug than Python
- Some logic still embedded in code (domain_extender.py)
- Config loading has global caching (thread safety concerns)

## Alternatives Considered

1. **Database-driven**: More flexible but adds infrastructure complexity
2. **Environment variables**: Not suitable for complex nested configs
