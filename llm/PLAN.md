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
