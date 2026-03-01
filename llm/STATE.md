# Legal Intake Agent - Current State

## Status: Milestone 12 In Progress - Review Steps Added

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

### Milestone 3: Agent Tools
- [x] 3.1 Schema Tools (`src/legal_intake/tools/schema_tools.py`)
- [x] `get_required_fields()` - list required field names per phase
- [x] `get_phase_fields()` - get FieldConfig list for a phase
- [x] `get_field_requirements()` - detailed field metadata
- [x] `get_next_question()` - determine what to ask next
- [x] `get_field_extraction_hints()` - hints for LLM extraction
- [x] 3.2 Validation Tools (`src/legal_intake/tools/validation_tools.py`)
- [x] `validate_field_value()` - single field validation
- [x] `validate_contact_data()` - full contact validation
- [x] `validate_issue_data()` - issue classification validation
- [x] `validate_domain_data()` - domain-specific data validation
- [x] `sanitize_field_value()` - clean user input
- [x] 3.3 Tests
- [x] 23 schema_tools tests (test_schema_tools.py)
- [x] 37 validation_tools tests (test_validation_tools.py)
- [x] Total: 105 tests passing
- [x] 3.4 Demo Notebook: `notebooks/03_tools_demo.ipynb`

### Milestone 4: DumbUser & Full Pipeline Test
- [x] 4.1 DumbUser Simulator (`src/legal_intake/simulator/dumb_user.py`)
- [x] `DumbUser` - pre-defined answers for each phase
- [x] `ScriptedUser` - fixed message sequence
- [x] `UserProfile` - bundles all user data
- [x] `DEFAULT_USER` constant for quick testing
- [x] 4.2 Full Pipeline Tests (`tests/test_full_flow.py`)
- [x] Complete landlord/tenant flow simulation
- [x] UserProfile-based flow test
- [x] Phase transition verification
- [x] Completion percentage tracking
- [x] 4.3 Tests
- [x] 22 DumbUser tests (test_dumb_user.py)
- [x] 5 full flow tests (test_full_flow.py)
- [x] Total: 132 tests passing
- [x] 4.4 Demo Notebook: `notebooks/04_dumb_flow_demo.ipynb`

### Milestone 5: ReACT Agents
- [x] 5.1 Agent Base Classes (`src/legal_intake/agents/base.py`)
- [x] `BaseAgent` abstract class with `process_turn()` and `should_transition()` methods
- [x] `AgentConfig` model for configuration
- [x] `AgentResponse` model for results
- [x] `AgentAction` enum for action types
- [x] 5.2 ReACT Tools (`src/legal_intake/agents/tools.py`)
- [x] `get_missing_fields()` - wraps `get_missing_fields_for_phase()`
- [x] `ask_question()` - wraps `get_next_question()`
- [x] `validate_field()` - wraps `validate_field_value()`
- [x] `extract_and_store()` - combines extraction + validation + state update
- [x] 5.3 State Manager (`src/legal_intake/agents/state_manager.py`)
- [x] `update_state_field()` - safe state updates
- [x] `transition_phase()` - phase transition logic
- [x] `StateManager` class for managing conversation state
- [x] `get_data_key_for_phase()` - maps phase to data key
- [x] 5.4 ReActInterviewAgent (`src/legal_intake/agents/react_agent.py`)
- [x] Single class (config-driven, not separate classes per phase)
- [x] Uses `BaseLLM` for reasoning (swappable: DumbLLM for tests, real LLM for demos)
- [x] Phase-aware: knows which phase it's in from state
- [x] Self-transitioning: detects when phase is complete
- [x] Reasoning trace: optional debug output showing agent's thought process
- [x] `get_system_prompt()` - retrieves phase-specific system prompts
- [x] 5.5 Tests
- [x] 10 StateManager tests
- [x] 9 ReACT Tools tests
- [x] 12 ReActInterviewAgent tests
- [x] 3 DumbUser integration tests
- [x] 5 Phase transition tests
- [x] Total: 171 tests passing (39 new tests)
- [x] 5.6 Demo Notebook: `notebooks/05_agents_demo.ipynb`

### Milestone 6: LangGraph Pipeline
- [x] 6.1 Pipeline Module (`src/legal_intake/pipeline/`)
- [x] `create_intake_pipeline()` - creates compiled StateGraph
- [x] `IntakePipeline` class - high-level interface for running intake
- [x] `run_intake()` - convenience function for starting sessions
- [x] Phase nodes: contact, classification, domain, review, complete
- [x] Conditional edges for phase routing based on completion
- [x] `_get_missing_for_phase()` - helper for routing logic
- [x] 6.2 Tests
- [x] 21 pipeline tests (test_pipeline.py)
- [x] Total: 192 tests passing
- [x] 6.3 Demo Notebook: `notebooks/06_pipeline_demo.ipynb`

### Milestone 7: Database Layer
- [x] 7.1 SQLAlchemy Models (`src/legal_intake/db/models.py`)
- [x] `ConversationSession` - stores session metadata (phase, turn count, quality score)
- [x] `IntakeData` - stores contact/issue/domain data as JSON
- [x] `ConversationMessage` - stores conversation messages
- [x] `Base` declarative class for all models
- [x] 7.2 Repository Pattern (`src/legal_intake/db/repository.py`)
- [x] `ConversationRepository` - CRUD operations for conversation state
- [x] `save_state()` - persist ConversationState to database
- [x] `load_state()` - retrieve ConversationState from database
- [x] `save_message()` / `get_messages()` - message history
- [x] `delete_session()` - remove session and all data
- [x] `list_sessions()` - pagination support
- [x] 7.3 Tests
- [x] 20 database tests (test_database.py)
- [x] Total: 212 tests passing
- [x] 7.4 Demo Notebook: `notebooks/07_database_demo.ipynb`

### Milestone 8: LLM Facade & Rate Limiting
- [x] 8.1 Rate Limiter (`src/legal_intake/llm/rate_limiter.py`)
- [x] Token bucket algorithm with SQLite persistence
- [x] Configurable requests per minute (default: 5)
- [x] Configurable requests per session (default: 100)
- [x] Async `acquire()` method with timeout
- [x] `try_acquire()` for non-blocking acquisition
- [x] `get_status()` for monitoring
- [x] 8.2 LLM Facade (`src/legal_intake/llm/facade.py`)
- [x] `LLMFacade(BaseLLM)` - implements same interface as DumbLLM
- [x] OpenAI-compatible client (supports NVIDIA NIM, Groq, OpenAI)
- [x] Built-in rate limiting
- [x] Retry logic with exponential backoff (tenacity)
- [x] Context extraction from ConversationState
- [x] Configurable model: `moonshotai/kimi-k2-instruct` (NVIDIA default)
- [x] 8.3 Tests
- [x] 21 rate limiter tests (test_rate_limiter.py)
- [x] 15 LLM facade tests (test_llm_facade.py)
- [x] Total: 246 tests passing (34 new tests)
- [x] 8.4 Demo Notebook: `notebooks/08_llm_demo.ipynb`

### Milestone 9: API Layer
- [x] 9.1 FastAPI App (`src/legal_intake/api/app.py`)
- [x] `create_app()` - application factory with lifespan
- [x] CORS middleware
- [x] Rate limiting middleware
- [x] OpenAPI documentation
- [x] 9.2 API Endpoints (`src/legal_intake/api/endpoints.py`)
- [x] `POST /session/start` - start new intake session
- [x] `POST /session/{id}/message` - send message to agent
- [x] `GET /session/{id}` - get session status
- [x] `DELETE /session/{id}` - delete session
- [x] `GET /health` - health check
- [x] 9.3 Rate Limit Middleware (`src/legal_intake/api/middleware.py`)
- [x] In-memory rate limiting by client IP
- [x] Configurable requests per minute
- [x] Health endpoint bypasses rate limit
- [x] 9.4 Tests
- [x] 12 API tests (test_api.py)
- [x] Total: 259 tests passing (13 new tests)
- [x] 9.5 Demo Notebook: `notebooks/09_api_demo.ipynb`
- [x] 9.6 Rate limiter fix - waits for token (30s timeout) instead of failing fast

### Milestone 10: LlamaUser Simulator
- [x] 10.1 LlamaUser Implementation (`src/legal_intake/simulator/llama_user.py`)
- [x] Groq API integration with OpenAI-compatible client
- [x] `PersonalityType` StrEnum (INFORMED, CONFUSED, SUSPICIOUS, RAMBLING, HOSTILE)
- [x] Personality system prompts for realistic user simulation
- [x] `UserProfileData` class for user information
- [x] `LlamaUser` class with `start_conversation()` and `respond()` methods
- [x] Conversation history tracking
- [x] `create_llama_user()` factory function
- [x] 10.2 Tests
- [x] 17 LlamaUser tests (test_llama_user.py)
- [x] 14 unit tests passing, 3 integration tests skipped (require API key)
- [x] Total: 273 tests passing (14 new tests)
- [x] 10.3 Demo Notebook: `notebooks/10_llama_user_demo.ipynb`

### Milestone 11: Final Integration
- [x] 11.1 Makefile with targets: `install`, `dev`, `test`, `lint`, `demo`, `clean`
- [x] 11.2 Final Demo Notebook: `notebooks/11_final_demo.ipynb`
- [x] End-to-end demo with real LLM
- [x] Multiple personality tests
- [x] System statistics display
- [x] Total: 273 tests passing

### Milestone 12: Natural Conversation Demo
- [x] 12.1 NaturalConversationRunner class for free-flowing LLM-guided conversations
- [x] 12.2 LLM guides conversation naturally (no keyword-based extraction)
- [x] 12.3 Field extraction from natural language using LangChain structured output
- [x] 12.4 Persistent conversation storage in SQLite (no LangSmith)
- [x] 12.5 Conversation replay and review functionality
- [x] 12.6 Multi-personality testing (INFORMED, CONFUSED, SUSPICIOUS)
- [x] 12.7 Domain normalization for flexible LLM responses
- [x] 12.8 Demo Notebook: `notebooks/adversarial_conversation.ipynb` (papermill target)
- [x] 12.9 Successful end-to-end conversation completion with informed personality
- [x] 12.10 Review/confirmation steps after each phase (contact, classification, domain)
- [x] 12.11 User can make corrections during review
- [ ] 12.12 Final REVIEW phase shows complete summary before completion (in progress)
- [ ] 12.13 Conversation quality scoring with LLM evaluation (in progress)
- [x] Total: 273 tests passing

**Key Design Decisions**:
- TypedDict for LangGraph compatibility (add_messages reducer for messages)
- DumbLLM uses helper functions for cleaner code (complexity < C)
- Module-level constants for required fields and weights
- Tools are pure functions for easy testing
- Validation returns (is_valid, errors_dict) tuple for detailed feedback
- DumbUser tracks answered fields to avoid repeating answers
- UserProfile creates DumbUser instances for consistent testing
- ReACT agent is a single class, not separate classes per phase
- Reasoning trace available for debugging (enable with `AgentConfig(enable_reasoning_trace=True)`)
- Added `debug_state()` and `debug_agent_trace()` helpers in tests for visibility
- Rate limiter uses token bucket with SQLite persistence for durability
- LLMFacade and DumbLLM both implement BaseLLM for swappability
- Rate limiter waits for token (30s) instead of failing fast to avoid API flooding
- API uses FastAPI dependency injection for repository
- Agent responses come from `agent_response.content` (not hardcoded messages)
- TestClient context manager ensures lifespan runs for tests
- LlamaUser uses StrEnum for personality types (Python 3.11+)
- LlamaUser personality prompts define behavior for realistic simulation
- LlamaUser conversation_history uses ChatCompletionMessageParam for type safety
- Makefile provides convenient targets for common development tasks

---

## In Progress

### Milestone 13: Review State Persistence & LLM Response Classification

**Identified Issues** (blocking natural conversation completion):
1. **Review state not persisted**: `_awaiting_review_confirmation` and `_reviewed_phases` are instance variables on ReActInterviewAgent, lost between API requests when agent is recreated
2. **Keyword-based response classification**: `_handle_review_response()` uses hardcoded keyword lists instead of LLM evaluation
3. **REVIEW phase stuck**: Agent repeats "I have all the information I need" because confirmation state is lost

**Root Cause Analysis**:
- API endpoints (`endpoints.py`) create a new `IntakePipeline` (and thus new `ReActInterviewAgent`) for each HTTP request
- Only `ConversationState` is persisted to database via `repo.save_state()`
- Agent's internal review tracking state is never saved, so confirmation flow breaks across requests

---

## Blockers

None.

---

## Notes

- Prioritizing simplicity and idiomatic Python
- Each milestone has a runnable Jupyter notebook for review
- DumbLLM/DumbUser for deterministic unit tests
- Real LLM only for integration tests and demos
- NVIDIA NIM uses OpenAI-compatible API with base_url override
- Default model is `moonshotai/kimi-k2-instruct` for NVIDIA NIM
- Milestone 12 demonstrates LLM-guided natural conversation (no keyword matching)
- Review steps are internal to agent instance (not persisted in state)
- LangChain structured output with `json_schema` method for reliable extraction
