# Legal Intake Agent - Current State

## Status: Milestone 2 Complete, Ready for Milestone 3

---

## Completed

### Milestone 1: Project Foundation & Schemas
- [x] 1.1 Project Setup
- [x] 1.2 Directory Structure
- [x] 1.3 Core Schemas
- [x] 1.4 Schema Tests (16 tests)
- [x] 1.5 Hygiene Tests
- [x] 1.6 Demo Notebook

### Milestone 2: State Management & DumbLLM
- [x] 2.1 ConversationState TypedDict
  - [x] AgentPhase enum (CONTACT, CLASSIFICATION, DOMAIN, REVIEW, COMPLETE)
  - [x] State fields: session_id, phase, turn_count, contact_data, issue_data, domain_data, messages, quality_score
  - [x] Helper functions: create_initial_state, get_missing_fields_for_phase, calculate_completion_percent, state_summary
- [x] 2.2 BaseLLM abstract class
  - [x] LLMConfig model
  - [x] LLMResponse model
  - [x] Abstract methods: generate, classify_domain, extract_fields
- [x] 2.3 DumbLLM implementation
  - [x] Regex-based email extraction
  - [x] Regex-based phone extraction
  - [x] Keyword-based domain classification
  - [x] Boolean field extraction (handles negation)
  - [x] State/amount extraction
  - [x] Helper functions extracted to reduce complexity
- [x] 2.4 Tests
  - [x] 13 state tests (test_state.py)
  - [x] 16 DumbLLM tests (test_dumb_llm.py)
  - [x] Total: 45 tests passing
- [x] 2.5 Complexity refactored (all methods below C complexity)
- [x] 2.6 Demo Notebook: `notebooks/02_state_demo.ipynb` (runs via papermill)

**Key Design Decisions**:
- TypedDict for LangGraph compatibility (add_messages reducer for messages)
- DumbLLM uses helper functions for cleaner code (complexity < C)
- Module-level constants for required fields and weights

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
