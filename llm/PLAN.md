# Legal Intake Agent - Implementation Plan

## Architecture Overview

### Multi-Agent ReACT Pipeline

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  ContactAgent   │────▶│ Classification   │────▶│  DomainAgent    │
│  (ReACT Loop)   │     │  Agent (ReACT)   │     │  (ReACT Loop)   │
│                 │     │                  │     │                 │
│ Output:         │     │ Output:          │     │ Output:         │
│ ContactInfo     │     │ LegalIssue       │     │ LegalIntake     │
└─────────────────┘     └──────────────────┘     └─────────────────┘
```

### Technology Stack
- **Framework**: LangGraph (StateGraph for pipeline, ReACT agents)
- **Validation**: Pydantic v2 with custom validators
- **Email**: email-validator (built into Pydantic EmailStr)
- **Phone**: phonenumbers + pydantic-extra-types
- **LLM**: Modular facade (NVIDIA/Grok configurable)
- **Database**: SQLite (async via aiosqlite/sqlalchemy)
- **API**: FastAPI with rate limiting

### Design Principles
- **Idiomatic Python**: Use dataclasses, type hints, Pydantic models, context managers
- **Simplicity First**: Minimal abstractions, straightforward implementations
- **Testability**: DumbLLM/DumbUser for deterministic unit tests
- **Documentation**: Jupyter notebooks at each milestone for review
- **Test-Driven Development**: Write tests first when possible, then implement

### Testing Strategy
Each agent stage is tested in isolation before integration:
1. **Unit Tests**: Test each agent with DumbLLM (no external API calls)
2. **Integration Tests**: Test each agent with real LLM facade
3. **Pipeline Tests**: Test full workflow only after all stages pass individually

### Commit Workflow
Before each commit:
1. Run all tests: `uv run pytest tests/ -v`
2. Run ruff: `uv run ruff check src/ tests/ --fix && uv run ruff format src/ tests/`
3. Run ty: `uv run ty check src/`
4. Run radon complexity: `uv run radon cc src/ -a` (ensure all methods below C)
5. Re-run tests to verify: `uv run pytest tests/`
6. Update STATE.md
7. Commit with descriptive message

---

## Implementation Sequence

### Milestone 1: Project Foundation & Schemas

**Deliverable**: `notebooks/01_schemas_demo.ipynb` - Demonstrate schema creation and validation

#### 1.1 Project Setup
- [ ] Create `pyproject.toml` with uv (single package, no workspace)
- [ ] Define core dependencies (pydantic, langgraph, fastapi)
- [ ] Create `.python-version` file
- [ ] Run `uv sync`

#### 1.2 Directory Structure
```
legal_intake/
├── pyproject.toml
├── .python-version
├── .env
├── src/
│   └── legal_intake/
│       ├── __init__.py
│       ├── core/
│       │   ├── __init__.py
│       │   └── config.py
│       └── schemas/
│           ├── __init__.py
│           ├── contact.py
│           ├── legal_issue.py
│           ├── domain_data.py
│           └── intake.py
├── notebooks/
│   └── 01_schemas_demo.ipynb
├── tests/
│   ├── __init__.py
│   └── test_schemas.py
└── samples/
    └── Untitled.csv
```

#### 1.3 Core Schemas
- [ ] `src/legal_intake/core/config.py` - Settings from environment
- [ ] `src/legal_intake/schemas/contact.py` - ContactInfo model
- [ ] `src/legal_intake/schemas/legal_issue.py` - LegalIssue model
- [ ] `src/legal_intake/schemas/domain_data.py` - Domain-specific schemas
- [ ] `src/legal_intake/schemas/intake.py` - Complete LegalIntake model

#### 1.4 Schema Tests
- [ ] `tests/test_schemas.py` - Validation tests for all schemas

---

### Milestone 2: State Management & DumbLLM

**Deliverable**: `notebooks/02_state_demo.ipynb` - Demonstrate state transitions with DumbLLM

#### 2.1 Conversation State
- [ ] `src/legal_intake/state/__init__.py`
- [ ] `src/legal_intake/state/conversation.py` - ConversationState TypedDict
- [ ] Define `AgentPhase` enum (CONTACT, CLASSIFICATION, DOMAIN, REVIEW, COMPLETE)

#### 2.2 DumbLLM Implementation
- [ ] `src/legal_intake/llm/__init__.py`
- [ ] `src/legal_intake/llm/base.py` - BaseLLM abstract class
- [ ] `src/legal_intake/llm/dumb.py` - DumbLLM with string matching:
  - Email regex extraction
  - Phone regex extraction
  - Name extraction
  - Domain keyword detection
  - Predefined response templates

#### 2.3 Tests
- [ ] `tests/test_state.py` - State transition tests
- [ ] `tests/test_dumb_llm.py` - DumbLLM extraction tests

---

### Milestone 3: Agent Tools

**Deliverable**: `notebooks/03_tools_demo.ipynb` - Demonstrate tools operating on state

#### 3.1 Schema Tools
- [ ] `src/legal_intake/tools/__init__.py`
- [ ] `src/legal_intake/tools/schema_tools.py`:
  - `update_field(state, field_name, value)`
  - `get_missing_fields(state)`
  - `mark_phase_complete(state, phase)`
  - `get_current_state(state)`

#### 3.2 Validation Tools
- [ ] `src/legal_intake/tools/validation_tools.py`:
  - `validate_email(email)` - Returns normalized email
  - `validate_phone(phone)` - Returns E.164 format
  - `check_domain_keywords(text)` - Returns domain confidence scores
  - `extract_from_text(text, field_type)` - Extract structured data

#### 3.3 Tests
- [ ] `tests/test_tools.py` - Tool execution tests

---

### Milestone 4: DumbUser & Full Pipeline Test

**Deliverable**: `notebooks/04_dumb_flow_demo.ipynb` - Complete flow with DumbLLM + DumbUser

#### 4.1 DumbUser Simulator
- [ ] `src/legal_intake/simulator/__init__.py`
- [ ] `src/legal_intake/simulator/dumb_user.py`:
  - Pre-scripted responses per phase
  - Deterministic state transitions
  - Configurable personality (organized, minimal, correcting)

#### 4.2 Integration Test
- [ ] `tests/test_dumb_flow.py`:
  - Full pipeline: Contact → Classification → Domain
  - Verify state at each transition
  - Verify final schema is complete

---

### Milestone 5: ReACT Agents

**Deliverable**: `notebooks/05_agents_demo.ipynb` - ReACT loop demonstration

#### 5.1 Base Agent
- [ ] `src/legal_intake/agents/__init__.py`
- [ ] `src/legal_intake/agents/base.py`:
  - `BaseIntakeAgent` class
  - ReACT loop structure (Thought → Action → Observation → Response)
  - Tool execution framework
  - Thought parsing with regex

#### 5.2 Contact Agent
- [ ] `src/legal_intake/agents/contact.py`:
  - Extends `BaseIntakeAgent`
  - Contact-specific system prompt
  - Revision loop handling

#### 5.3 Classification Agent
- [ ] `src/legal_intake/agents/classification.py`:
  - Extends `BaseIntakeAgent`
  - Domain classification logic
  - Confirmation handling

#### 5.4 Domain Agent
- [ ] `src/legal_intake/agents/domain.py`:
  - Extends `BaseIntakeAgent`
  - Domain-specific question registry
  - Field extraction from prior context

#### 5.5 Tests
- [ ] `tests/test_agents.py` - Agent behavior tests

---

### Milestone 6: LangGraph Pipeline

**Deliverable**: `notebooks/06_pipeline_demo.ipynb` - Full multi-agent pipeline

#### 6.1 Pipeline Graph
- [ ] `src/legal_intake/pipeline/__init__.py`
- [ ] `src/legal_intake/pipeline/graph.py`:
  - StateGraph with nodes for each agent
  - Conditional edges for revision loops
  - Stage transition logic

#### 6.2 Pipeline Execution
- [ ] `create_intake_pipeline()` function
- [ ] `run_intake(session_id, initial_message)` function
- [ ] `continue_intake(session_id, user_message)` function

#### 6.3 Tests
- [ ] `tests/test_pipeline.py` - Full pipeline tests

---

### Milestone 7: Database Layer

**Deliverable**: `notebooks/07_database_demo.ipynb` - SQLite audit trail

#### 7.1 SQLAlchemy Models
- [ ] `src/legal_intake/db/__init__.py`
- [ ] `src/legal_intake/db/models.py`:
  - `Session` model
  - `Message` model
  - `SchemaSnapshot` model

#### 7.2 Repository Layer
- [ ] `src/legal_intake/db/repository.py`:
  - `SessionRepository` class
  - `MessageRepository` class
  - Async CRUD operations

#### 7.3 Tests
- [ ] `tests/test_db.py` - Database operation tests

---

### Milestone 8: LLM Facade & Rate Limiting

**Deliverable**: `notebooks/08_llm_demo.ipynb` - Real LLM integration

#### 8.1 LLM Facade
- [ ] `src/legal_intake/llm/facade.py`:
  - `LLMFacade(BaseLLM)`
  - NVIDIA provider (kimi-k2)
  - Groq provider (kimi-k2)
  - Configurable via environment

#### 8.2 Rate Limiting
- [ ] `src/legal_intake/llm/rate_limiter.py`:
  - Token bucket algorithm
  - 5 requests/minute limit
  - 100 requests/session limit
  - SQLite-backed state

#### 8.3 Tests
- [ ] `tests/test_rate_limit.py` - Rate limit tests

---

### Milestone 9: API Layer

**Deliverable**: `notebooks/09_api_demo.ipynb` - FastAPI usage demonstration

#### 9.1 FastAPI App
- [ ] `src/legal_intake/api/__init__.py`
- [ ] `src/legal_intake/api/app.py` - FastAPI application factory

#### 9.2 Endpoints
- [ ] `src/legal_intake/api/endpoints.py`:
  - `POST /session/start`
  - `POST /session/{session_id}/message`
  - `GET /session/{session_id}`
  - `GET /health`

#### 9.3 Middleware
- [ ] `src/legal_intake/api/middleware.py`:
  - Rate limiting middleware
  - Request logging

#### 9.4 Tests
- [ ] `tests/test_api.py` - API endpoint tests

---

### Milestone 10: LlamaUser Simulator

**Deliverable**: `notebooks/10_llama_user_demo.ipynb` - Personality-based simulation

#### 10.1 LlamaUser Implementation
- [ ] `src/legal_intake/simulator/llama_user.py`:
  - Groq API integration
  - Personality system prompts (informed, confused, suspicious, rambling, hostile)

#### 10.2 Tests
- [ ] `tests/test_llama_user.py` - Simulator tests (optional, requires API key)

---

### Milestone 11: Final Integration & Demo

**Deliverable**: `notebooks/11_final_demo.ipynb` - Complete system demonstration

#### 11.1 End-to-End Demo
- [ ] Full intake flow with real LLM
- [ ] Multiple personality tests
- [ ] Visualization of conversation flow and quality scores

#### 11.2 Makefile
- [ ] `Makefile` with targets:
- `install`, `dev`, `test`, `lint`, `demo`

---

### Milestone 12: Interview Agent Fixes & Improvements

**Deliverable**: `notebooks/12_debug_demo.ipynb` - Adversarial testing demonstration

**Context**: The final demo (Milestone 11) revealed critical bugs in the interview agent:
- Classification phase uses `{domain}` placeholder that is never filled
- Agent doesn't acknowledge extracted information before asking for more
- No turn budget enforcement or urgency escalation
- No review/confirmation step for collected data
- Domain classification doesn't present options intelligently

#### 12.1 Fix Classification Template Bug

**Problem**: The `legal_domain` field has question `"Based on your description, this appears to be a {domain} matter. Would you agree?"` but `{domain}` is never substituted.

**Solution**:
- [ ] Add domain prediction step before asking confirmation
- [ ] LLM classifies issue and returns predicted domain with confidence
- [ ] Substitute `{domain}` with the predicted domain name (e.g., "Landlord-Tenant")
- [ ] Update `get_next_question()` to handle template substitution
- [ ] Add `predict_domain()` method to BaseLLM interface
- [ ] Implement in DumbLLM (keyword-based) and LLMFacade (LLM-based)

**Files to modify**:
- `src/legal_intake/schemas/agent_config.py` - Add template substitution logic
- `src/legal_intake/tools/schema_tools.py` - Update `get_next_question()`
- `src/legal_intake/llm/base.py` - Add `predict_domain()` abstract method
- `src/legal_intake/llm/dumb.py` - Implement keyword-based prediction
- `src/legal_intake/llm/facade.py` - Implement LLM-based prediction

#### 12.2 Add Turn Budget & Urgency System

**Problem**: Agent can loop infinitely without making progress. No awareness of remaining turns.

**Solution**:
- [ ] Add `max_turns_per_phase` to `AgentConfig` (default: 10)
- [ ] Track `turns_in_phase` in ConversationState
- [ ] Calculate `turns_remaining` and `urgency_level` each turn
- [ ] Urgency levels: `normal` (≥5), `elevated` (3-4), `critical` (1-2)
- [ ] At critical urgency: consolidate and ask yes/no questions only
- [ ] At zero turns remaining: force phase transition with partial data
- [ ] Log urgency level in reasoning trace

**Files to modify**:
- `src/legal_intake/agents/base.py` - Add turn budget config
- `src/legal_intake/state/conversation.py` - Add `turns_in_phase` tracking
- `src/legal_intake/agents/react_agent.py` - Implement urgency logic
- `src/legal_intake/schemas/agent_config.py` - Add urgency-aware prompts

**Urgency prompt modifications**:
```
Normal: "Can you provide your email address?"
Elevated: "I still need your email to proceed. Could you provide it?"
Critical: "To move forward, I just need your email. Can you share it now?"
```

#### 12.3 Improve Contact Phase - Acknowledge & Review

**Problem**: User volunteers information but agent ignores it and asks for fields one by one.

**Solution**:
- [ ] After extraction, summarize what was collected
- [ ] Present formatted summary for user review
- [ ] Ask only for truly missing fields
- [ ] User can confirm or request edits

**Example flow**:
```
User: "I'm Alex Thompson (alex.t@email.com, 555-123-4567)..."
Agent: "Thank you! I've captured:
        - Name: Alex Thompson
        - Email: alex.t@email.com  
        - Phone: 555-123-4567
        
        How would you prefer to be contacted - email, phone, or text?"
```

**Files to modify**:
- `src/legal_intake/agents/react_agent.py` - Add acknowledgment step
- `src/legal_intake/schemas/agent_config.py` - Update contact phase prompt

#### 12.4 Smart Domain Classification with Confidence

**Problem**: Classification presents single domain guess. Should handle ambiguity intelligently.

**Solution**:
- [ ] LLM scores ALL domains with confidence (0-100)
- [ ] Decision logic:
  - If top domain ≥80% confidence: present single option
  - If top 2 domains within 10%: present both as options
  - If no domain ≥50%: ask clarifying question
- [ ] Present domain name (not enum): "Landlord-Tenant" not "landlord_tenant"
- [ ] Include brief description: "Landlord-Tenant (security deposits, eviction, lease disputes)"

**Example presentations**:
```
High confidence:
"Based on your description, this appears to be a Landlord-Tenant matter 
involving a security deposit dispute. Does that sound right?"

Tie/conflict:
"This could be either:
1. Landlord-Tenant (security deposit, eviction, lease issues)
2. Contract Law (breach of rental agreement)

Which best describes your situation?"

Uncertain:
"Could you tell me more about what happened? I want to make sure I 
understand your situation correctly."
```

**Files to modify**:
- `src/legal_intake/llm/base.py` - Add `classify_domain_with_confidence()` method
- `src/legal_intake/llm/dumb.py` - Implement keyword scoring
- `src/legal_intake/llm/facade.py` - Implement LLM confidence scoring
- `src/legal_intake/agents/react_agent.py` - Add multi-domain presentation logic
- `src/legal_intake/schemas/agent_config.py` - Add domain display names/descriptions

#### 12.5 Add Review Phase Implementation

**Problem**: Review phase exists in pipeline but has no implementation.

**Solution**:
- [ ] Create review phase system prompt
- [ ] Present complete intake summary
- [ ] Allow user to edit any field
- [ ] Confirm before marking complete

**Example review prompt**:
```
"Before we finish, let me confirm everything:

CONTACT INFORMATION
- Name: Alex Thompson
- Email: alex.t@email.com
- Phone: 555-123-4567
- Preferred contact: Email

LEGAL ISSUE
- Type: Landlord-Tenant - Security Deposit Dispute
- Summary: Landlord refusing to return $2,500 security deposit, 
           3 months after move-out, California property
- Written lease: Yes
- Move-out photos: Yes

Is all of this correct? If anything needs to be changed, just let me know."
```

**Files to modify**:
- `src/legal_intake/schemas/agent_config.py` - Add review phase config
- `src/legal_intake/agents/react_agent.py` - Handle review phase

#### 12.6 Adversarial Testing Harness

**Problem**: Need systematic way to test agent against realistic users and find bugs.

**Solution**: Use LlamaUser as adversarial tester with iteration loop.

- [ ] Create test harness script: `scripts/adversarial_test.py`
- [ ] Run LlamaUser (all 5 personalities) against interview agent
- [ ] Capture full conversation transcripts with reasoning traces
- [ ] Detect failure patterns:
  - Same question repeated 3+ times
  - Phase stuck for 10+ turns
  - Template placeholders not filled
  - Extracted info not acknowledged
- [ ] Save transcripts to `notebooks/output/adversarial/`
- [ ] Iterate: fix bugs → re-run tests → compare results

**Test harness features**:
- [ ] Configurable max turns (default: 30)
- [ ] Automatic failure detection
- [ ] Side-by-side transcript comparison
- [ ] Summary report: passes/fails by personality

**Files to create**:
- `scripts/adversarial_test.py` - Main test harness
- `tests/test_adversarial.py` - Pytest wrapper for CI integration

#### 12.7 Debugging Infrastructure

**Problem**: Need better visibility into agent behavior during testing.

**Solution**: Add structured logging and tracing.

- [ ] Add JSON structured logging for agent decisions
- [ ] Log: turn number, phase, urgency, extracted fields, question asked
- [ ] Add `--debug` flag to test harness for verbose output
- [ ] Consider `rich` library for pretty console output
- [ ] Optionally integrate `langsmith` for LLM call tracing (if useful)

**Debug output format**:
```json
{
  "turn": 5,
  "phase": "classification",
  "turns_remaining": 5,
  "urgency": "normal",
  "extracted": {"legal_domain": "landlord_tenant"},
  "question": "Based on your description, this appears to be a Landlord-Tenant matter...",
  "reasoning": "..."
}
```

---

## Dependencies

```toml
[project]
name = "legal-intake"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    # Core
    "pydantic>=2.10.0",
    "pydantic-settings>=2.6.0",
    "pydantic-extra-types>=2.10.0",
    "email-validator>=2.2.0",
    "phonenumbers>=8.13.0",

    # LangGraph
    "langgraph>=0.2.0",
    "langchain-core>=0.3.0",

    # Database
    "sqlalchemy>=2.0.0",
    "aiosqlite>=0.20.0",

    # API
    "fastapi>=0.115.0",
    "uvicorn>=0.32.0",

    # LLM
    "openai>=1.55.0",
    "httpx>=0.28.0",
    "tenacity>=9.0.0",

    # Utils
    "python-dotenv>=1.0.0",
]

[dependency-groups]
dev = [
    "pytest>=8.3.0",
    "pytest-asyncio>=0.24.0",
    "jupyter>=1.1.0",
    "nbstripout>=0.8.0",
    "ruff>=0.8.0",
]
```

---

## Success Criteria

1. **DumbLLM/DumbUser tests pass** - Deterministic unit tests work
2. **Schemas validate correctly** - All Pydantic models work
3. **State transitions work** - Pipeline moves through phases
4. **Real LLM works** - Facade connects to NVIDIA/Grok
5. **API is functional** - All endpoints respond correctly
6. **Notebooks are runnable** - Each milestone documented

---

## Notes

- Each milestone has a runnable notebook for review
- Keep implementations simple and idiomatic
- Tests use DumbLLM/DumbUser (no API calls)
- Real LLM only for integration tests and demos

---

## Video Generation for Testing

To generate video recordings of conversations:

### 1. Start servers (required)

```bash
# Terminal 1: Start API server
cd /Users/ranjan/project/swirl-ai/legal_intake
.venv/bin/python -m uvicorn "legal_intake.api.app:get_app" --factory --port 8000 &

# Terminal 2: Start UI server  
.venv/bin/streamlit run ui/app.py --server.port 8501 &
```

### 2. Run E2E user simulator with video

```bash
# Full test - all domains, all personas
.venv/bin/python scripts/e2e_user_simulator.py --all-domains --all-personas

# Single test - suspicious persona, employment domain
.venv/bin/python scripts/e2e_user_simulator.py --personality suspicious --domain employment

# Run baseline for comparison (switch to ReActInterviewAgent in pipeline/graph.py first)
```

### 3. Video output location

All videos saved to: `/Volumes/video/tmp/playwright/`

Files generated:
- `E2E_USER_SIM_*.mp4` - Video recording
- `E2E_USER_SIM_*_transcript.json` - Full transcript (agent + user)
- `E2E_USER_SIM_*_ui_messages.json` - Messages from UI extraction
- `E2E_USER_SIM_*_page.html` - Full page HTML for debugging

### 4. Arguments

```bash
--personality {informed,confused,suspicious,rambling,hostile}
--domain {personal_injury,landlord_tenant,immigration,employment}
--max-turns 25
--output-dir /Volumes/video/tmp/playwright/
```

### 5. Compare with baseline

To compare hybrid vs baseline:

```bash
# Baseline (original ReActInterviewAgent)
# Edit pipeline/graph.py: from ...react_agent import ReActInterviewAgent as HybridReActAgent
.venv/bin/python scripts/e2e_user_simulator.py --personality suspicious --domain employment

# Hybrid (our new implementation) 
# Edit pipeline/graph.py: from ...hybrid_react_agent import HybridReActAgent  
.venv/bin/python scripts/e2e_user_simulator.py --personality suspicious --domain employment
```
