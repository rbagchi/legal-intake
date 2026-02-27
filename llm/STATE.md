# Legal Intake Agent - Current State

## Status: Milestone 1 Complete, Ready for Milestone 2

---

## Completed

### Milestone 1: Project Foundation & Schemas
- [x] 1.1 Project Setup
  - [x] Create `pyproject.toml` with uv
  - [x] Create `.python-version` (Python 3.13)
  - [x] Run `uv sync`
- [x] 1.2 Directory Structure
- [x] 1.3 Core Schemas
  - [x] `ContactInfo` - contact information with email/phone validation
  - [x] `LegalIssue` - legal domain classification with StrEnum
  - [x] `DomainData` - domain-specific schemas (LandlordTenant, FamilyLaw, etc.)
  - [x] `LegalIntake` - complete intake record
  - [x] `PhaseConfig`, `FieldConfig`, `DomainPhaseConfig` - configurable agent config
  - [x] `DomainDescription` - LLM-friendly domain descriptions for classification
- [x] 1.4 Schema Tests
  - [x] 16 tests passing for all schemas
- [x] 1.5 Hygiene Tests
  - [x] pytest, ruff, black, ty, radon checks
  - [x] Complexity analysis (no C or worse methods)
- [x] 1.6 Demo Notebook
  - [x] `notebooks/01_schemas_demo.ipynb` runs via papermill

**Key Design Decisions**:
- Python 3.13 for modern features
- Agents are decoupled from domain specifics via `PhaseConfig` and `DomainPhaseConfig`
- Domain classification uses LLM (not string matching) - DumbLLM uses keywords for tests only
- `DomainDescription` provides summaries for LLM to make informed classification choices
- Testing strategy: test each agent stage in isolation before integration

---

## In Progress

None. Ready for Milestone 2.

---

## Upcoming

### Milestone 2: State Management & DumbLLM
- State management
- DumbLLM implementation
- Notebook: `notebooks/02_state_demo.ipynb`

### Milestone 3: Agent Tools
- Schema and validation tools
- Notebook: `notebooks/03_tools_demo.ipynb`

### Milestone 4: DumbUser & Full Pipeline Test
- DumbUser simulator
- Full deterministic test
- Notebook: `notebooks/04_dumb_flow_demo.ipynb`

### Milestone 5: ReACT Agents
- Base agent + 3 specialized agents
- Notebook: `notebooks/05_agents_demo.ipynb`

### Milestone 6: LangGraph Pipeline
- StateGraph orchestration
- Notebook: `notebooks/06_pipeline_demo.ipynb`

### Milestone 7: Database Layer
- SQLite models and repository
- Notebook: `notebooks/07_database_demo.ipynb`

### Milestone 8: LLM Facade & Rate Limiting
- Real LLM integration
- Rate limiting
- Notebook: `notebooks/08_llm_demo.ipynb`

### Milestone 9: API Layer
- FastAPI endpoints
- Notebook: `notebooks/09_api_demo.ipynb`

### Milestone 10: LlamaUser Simulator
- Groq integration with personalities
- Notebook: `notebooks/10_llama_user_demo.ipynb`

### Milestone 11: Final Integration
- End-to-end demo
- Makefile
- Notebook: `notebooks/11_final_demo.ipynb`

---

## Blockers

None.

---

## Notes

- Prioritizing simplicity and idiomatic Python
- Each milestone has a runnable Jupyter notebook for review
- DumbLLM/DumbUser for deterministic unit tests
- Real LLM only for integration tests and demos
