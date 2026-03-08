# Legal Intake AI Agent

## Product Writeup for AI Engineering Bootcamp

---

## Problem Statement

Legal aid organizations and law firms receive thousands of initial inquiries daily from potential clients seeking help with various legal issues - from landlord-tenant disputes to personal injury claims. However, intake processes are:

1. **Time-intensive**: Staff spend 15-30 minutes per client collecting basic information
2. **Inconsistent**: Different staff members ask questions differently, leading to varied data quality
3. **Bottlenecked**: High-volume periods mean clients wait days for initial contact
4. **Expensive**: Senior staff time wasted on basic information gathering

**Goal**: Build an AI-powered intake agent that collects client information consistently, 24/7, while maintaining empathy and directing cases to appropriate legal specialists.

---

## Solution Overview

A multi-phase conversational AI agent that guides users through legal intake:

1. **Contact Collection** → Name, email, phone, preferred contact method
2. **Issue Classification** → Identifies legal domain (personal injury, landlord-tenant, immigration, etc.)
3. **Domain-Specific Gathering** → Collects relevant details based on legal domain
4. **Review & Confirm** → Shows summary, allows corrections
5. **Complete** → Hands off to human attorney with full context

---

## Architecture

The system uses **one agent with dynamic configs** - not separate agents:

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Streamlit │     │   FastAPI   │     │  SQLite DB  │
│   UI (8501) │────▶│  Server     │────▶│  (Sessions, │
└─────────────┘     │  (8000)     │     │   Messages) │
                    └──────┬──────┘     └─────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│              HybridReActAgent (Single Agent)                   │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ 1. EXTRACT: Parse user input into structured fields     │  │
│  │ 2. ROUTE: Decide next action (question/review/phase)    │  │
│  │ 3. DETECT: Analyze emotional state for empathy         │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                           │
           ┌───────────────┼───────────────┐
           │               │               │
           ▼               ▼               ▼
    ┌────────────┐   ┌──────────────┐  ┌──────────────┐
    │   Contact  │   │Classification │  │    Domain   │
    │   Config   │   │    Config     │  │    Config    │
    │ (name,     │   │ (issue,       │  │ (varies by   │
    │  email)    │   │  domain)      │  │  domain)     │
    └────────────┘   └──────────────┘  └──────────────┘
```

### The Agentic Loop: Reasoning + Dynamic Routing

The key agentic behavior is in **routing after classification**:

```
User provides issue → Classification Agent reasons → outputs domain
                                          │
                                          ▼
                              ┌─────────────────────────┐
                              │  Dynamic Config Loader  │
                              │ (domain_extender.py)    │
                              └───────────┬─────────────┘
                                          │
                    "immigration" ──────▶ loads immigration.yaml
                    "landlord_tenant" ──▶ loads landlord_tenant.yaml
                    "personal_injury" ─▶ loads personal_injury.yaml
                                          │
                                          ▼
                              ┌─────────────────────────┐
                              │  Domain-Specific Agent  │
                              │  - Custom system prompt │
                              │  - Domain fields        │
                              │  - Domain empathy       │
                              └─────────────────────────┘
```

**This is where the intelligence lives:**
1. Classification uses LLM to extract legal domain from user's issue description
2. Router maps domain → loads corresponding YAML config
3. Agent runs with domain-specific context (different prompts, questions, empathy)

The agent doesn't just follow a script - it **reasons** about the user's situation, then **routes** to the appropriate domain context.

---

## Key Design Decisions

### 1. Hybrid ReAct Agent with Dynamic Routing

Instead of pure LLM prompting or hardcoded agent chains, we use a **single agent with dynamic configuration**:

- **ReAct-style reasoning**: Agent decides at each turn whether to extract fields, ask questions, generate review, or add empathy
- **Dynamic domain routing**: After classification, the agent dynamically loads domain-specific config
- **Config-driven**: Prompts and field definitions in YAML (not hardcoded)
- **Phase-based state machine**: Clear boundaries between contact → classification → domain → review → complete

**Why?** 
- Pure LLM flow control is unpredictable
- Hardcoded agent chains are hard to maintain
- Dynamic routing allows adding new legal domains without code changes
- SME input can enhance each domain's config independently

### 2. YAML-Driven Configuration with Domain-Specific Context

All domain and phase configuration in YAML files:

```
config/
├── agents/
│   ├── contact.yaml          # Contact fields
│   ├── classification.yaml   # Classification prompt + domains
│   └── domains/
│       ├── personal_injury.yaml
│       ├── landlord_tenant.yaml
│       ├── immigration.yaml       # Most sophisticated
│       └── ... (11 total)
├── domains.yaml              # Domain metadata
└── interview_prompts.yaml    # Empathy, completions
```

#### Domain Config Structure

Each domain config includes:

- **system_prompt**: Domain-specific persona and behavior
- **intro_instruction**: How to transition to domain phase
- **fields**: Questions to ask with required flag
- **empathy_notes**: Sensitive handling hints
- **review_template**: Summary format

Example (immigration.yaml - most sophisticated):

```yaml
domain: immigration
system_prompt: |
  You are a compassionate legal intake assistant specializing in 
  immigration matters.
  
  IMMIGRATION-SPECIFIC EMPATHY:
  - Fear of deportation or family separation
  - Uncertainty about future and status
  ...
  
  EXAMPLE INTERACTIONS:
  User: "My visa expires next month..."
  Response: "I can understand how overwhelming that feels..."

fields:
  - name: state
    question: What state are you currently living in?
    required: true
  - name: immigration_status
    question: Current immigration status?
    required: false
    empathy_note: "This may be sensitive - approach gently"
```

#### Enhancing Domains with SME Input

Each domain can be independently enhanced by subject matter experts:
- Custom empathy frameworks (immigration already has this)
- Domain-specific questions (what a family law attorney needs)
- Priority weighting (which fields matter for case viability)
- Validation rules (beyond just "required")

### 3. LiteLLM for Multi-Provider Support

Single interface using LiteLLM:

```python
llm = LLMFacade()
response = await llm.generate(prompt)
```

- Automatic fallback when one provider fails
- Consistent interface for OpenAI, Groq, NVIDIA, Anthropic
- Structured output via Instructor + Pydantic

### 4. DumbLLM Testing Pattern

Fake LLM for deterministic unit tests:

```python
class DumbLLM(BaseLLM):
    def generate(self, prompt: str) -> LLMResponse:
        if "name" in prompt.lower():
            return LLMResponse(content="Jordan Mitchell")
        # ...
```

**Why?** Real API calls are slow, non-deterministic, and expensive.

---

## Agent Behavior Design

### Empathy Integration

The agent detects emotional state and responds appropriately:

```
User: "I'm really worried about losing my apartment..."
     ↓ (Empathy Detection: stress + urgency)
Agent: "I understand how stressful this must be. Let me help you through this."
```

### Field Extraction

Uses LLM with Pydantic schema for structured extraction:

```python
class ContactExtraction(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    preferred_contact: str | None = None
```

### Review Confirmation

Before moving to next phase, shows summary and asks:

> "Let me confirm: You're Jordan Mitchell, reachable at jordan@email.com. Is this correct?"

---

## Available Tools (Capabilities)

1. **extract_fields**: Parse user input into structured fields
2. **classify_domain**: Identify legal domain from issue description
3. **generate_review**: Create summary for confirmation
4. **detect_emotion**: Analyze user emotional state
5. **generate_ack**: Create empathetic acknowledgment

---

## Production Readiness

### Health Checks
- `/health` - Basic liveness
- `/health/ready` - Database + LLM connectivity
- `/metrics` - Performance metrics

### Structured Logging
JSON format for production log aggregation:

```json
{
  "timestamp": "2026-03-08T10:00:00Z",
  "level": "INFO",
  "logger": "legal_intake.agents",
  "message": "Phase transition: contact -> classification",
  "request_id": "abc-123"
}
```

### Request Tracing
X-Request-ID and X-Response-Time headers on all responses.

---

## Results

- **393 tests passing** (unit + integration)
- **11 legal domains** supported
- **5 user personality types** for testing
- **E2E completion** in 12 turns average

---

## Limitations & Future Work

1. **Single-user**: No multi-tenant support
2. **SQLite**: Not suitable for production scale (would need PostgreSQL)
3. **No auth**: Currently open (would need OAuth/API keys)
4. **Domain gaps**: Some domains have more fields than others

---

## Code Structure

```
src/legal_intake/
├── api/              # FastAPI endpoints
├── agents/           # HybridReActAgent, empathy handler
├── llm/              # LLMFacade, domain classifier, extraction
├── config/           # YAML configs and loaders
├── db/               # SQLAlchemy models
├── state/            # ConversationState TypedDict
├── simulator/        # User simulators for testing
└── pipeline/         # Orchestration
```

---

## Key Files

| File | Purpose |
|------|---------|
| `agents/hybrid_react_agent.py` | Main agent logic (~688 lines) |
| `llm/facade.py` | LLM interface with LiteLLM |
| `config/loader.py` | YAML config loading + caching |
| `db/repository.py` | SQLite persistence |
| `scripts/generate_corpus.py` | Generate test conversations |

---

## Tech Stack

- **Python 3.11+** - Language
- **FastAPI** - REST API
- **Streamlit** - UI
- **SQLite** - Database
- **LiteLLM** - Multi-provider LLM
- **Pydantic** - Schema validation
- **SQLAlchemy** - ORM
- **Playwright** - E2E testing

---

## References

- Project: https://github.com/swirl-ai/legal_intake
- LiteLLM: https://docs.litellm.ai/
- Pydantic: https://docs.pydantic.dev/
- Streamlit: https://docs.streamlit.io/
