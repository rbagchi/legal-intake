# ADR-001: Hybrid ReAct Agent Architecture

**Date:** 2026-03-01  
**Status:** Accepted  
**Author:** Ranjan

## Context

The legal intake system needed an agent that could:
1. Collect structured information across multiple phases (contact, classification, domain)
2. Make decisions about which action to take next
3. Handle empathy detection and appropriate responses
4. Integrate with multiple LLM providers

## Decision

We adopted a hybrid approach combining:
- **ReAct-style tool selection**: Agent decides whether to extract, ask questions, generate reviews, or acknowledge
- **Config-driven behavior**: YAML configs for prompts, fields, and domain-specific logic
- **Phase-based state machine**: Clear transitions between contact → classification → domain → review → complete

## Consequences

### Positive
- Clear separation between agent logic and prompt/field configuration
- Easy to add new domains by modifying YAML, not code
- Testable with DumbLLM for deterministic behavior
- Empathy detection decoupled from main agent loop

### Negative
- Still some god class issues in HybridReActAgent (~688 lines)
- Multiple places where domain logic is defined (config + code)

## Alternatives Considered

1. **Pure LLM-driven**: Would rely entirely on LLM for flow control - less predictable
2. **Traditional state machine**: More rigid, harder to extend for new domains
