# Legal Intake Agent - Current State

## Status: Sprint 2 - Integration Testing & UI Debugging (IN PROGRESS)

---

## Completed Work

### 1. Sprint 2 Deliverables ✅
- **Streamlit UI**: Complete web interface with real-time chat, session management, and progress tracking
- **API Integration**: HTTP client for backend communication with proper error handling
- **Integration Tests**: Comprehensive test suite with Playwright UI testing and API conversation tests
- **Architecture Phase 1**: Configuration consolidation eliminating duplicate models and circular imports
- **Validation Framework**: Automated testing that compares expected vs actual conversation behavior

### 2. Testing Infrastructure ✅
- **API-Based Testing**: Scripts that drive complete conversations through HTTP endpoints
- **Playwright UI Testing**: Headless browser testing with video recording capabilities
- **Acceptance Tests**: End-to-end tests capturing both video and conversation transcripts
- **Validation Tests**: Automated comparison of expected vs actual conversation flows
- **Diagnostic Tools**: Framework for comparing API behavior with UI presentation

### 3. Code Quality Improvements ✅
- **Configuration Consolidation**: Moved models to `src/legal_intake/config/models.py`
- **Circular Import Resolution**: Cleaned up dependency structure
- **Code Reduction**: ~200 lines of duplicate code eliminated
- **Backward Compatibility**: Maintained existing API contracts

---

## Issues Resolved ✅

### Session Bleeding Problem - FIXED
- **Root Cause**: Database session management issue where SQLAlchemy sessions weren't being properly closed, leading to connection state contamination
- **Fix**: Modified `get_repository_dep()` in `src/legal_intake/api/endpoints.py` to use proper context management with `yield` and `finally` block to ensure sessions are always closed
- **Verification**: No more Sarah Chen or John Doe data contamination in conversations
- **Status**: ✅ RESOLVED - Session ID consistency verified

### UI Test Reliability Issues - FIXED
- **Root Cause**: Fragile element selection in Playwright tests
- **Fix**: Added hidden test hooks (`data-testid` attributes) in UI for reliable element identification
- **Benefit**: Eliminates fragile text scraping in Playwright tests
- **Status**: ✅ COMPLETE - Test hooks added and verified

---

## Current Issues Under Investigation 🔍

### Conversation Flow Stalling
- **Symptom**: Agent repeatedly asks "How would you prefer we reach out to you?"
- **Evidence**: Diagnostic tests detect response pattern mismatches
- **Root Cause**: LLM not properly recognizing single-word responses like "email" as preferred contact methods
- **Scope**: Affects both API and UI when using real LLM
- **Impact**: Creates poor user experience and test failures
- **Status**: ⏳ INVESTIGATING - Identified as LLM prompt/understanding issue

### Test Infrastructure Improvements Needed
- **Issue**: Diagnostic tests still using dumb LLM instead of real LLM
- **Impact**: Tests not reflecting real-world behavior
- **Status**: ⏳ IN PROGRESS - Need to ensure all tests use real LLM

---

## Debugging Progress 🛠️

### Session Management
- **Verified**: Session ID consistency between API and database ✅
- **Confirmed**: No data cross-contamination with proper session management ✅
- **Focus**: LLM field extraction and conversation flow logic

### LLM Extraction Analysis
- **Identified**: LLM correctly extracts structured data from clear messages
- **Problem**: LLM fails to interpret single-word responses like "email" as preferred contact methods
- **Evidence**: LLM returns `{'preferred_contact': None}` for input "email"
- **Next**: Improve prompt engineering or add preprocessing for single-word responses

---

## Architecture

### Current Structure
All domain configuration now lives in YAML files:
- Phase configs: `config/agents/contact.yaml`, `classification.yaml`
- Domain configs: `config/agents/domains/{domain}.yaml`
- Domain descriptions: `config/domains.yaml`

### Recent Improvements
- **Configuration Models**: Consolidated in `src/legal_intake/config/models.py`
- **Service Layer**: Clean separation between UI, API client, and business logic
- **Testing Framework**: Integrated Playwright with ffmpeg video compression
- **Validation System**: Automated failure detection for conversation discrepancies

---

## Test Status
- 294 tests pass (no regressions from architecture changes)
- Lint passes with no errors
- Type check passes with resolved circular imports
- Integration tests cover both API and UI layers
- Acceptance tests generate video recordings and conversation transcripts

---

## Sprint 3: LLM Prompt Engineering & State Persistence

### Sprint Principles
- **Test-First Approach**: Write tests before implementing features
- **Unit Tests**: MUST use DumbLLM exclusively (no external API calls)
- **Prompting Changes**: Use real LLM, test in E2E tests
- **E2E Tests**: Validate in `/Volumes/video/tmp/playwright/` with transcripts + video

---

### Sprint Goals

#### 1. Fix Conversation Flow Stalling (HIGH)
- LLM doesn't recognize single-word responses as valid selections
- Already partially fixed for `preferred_contact` with extraction_hint
- Need to extend to other enum fields

#### 2. Improve State Persistence (HIGH)  
- SQLite state persistence works but lacks automated tests
- Need resilient tests that survive field additions

#### 3. Parameterized Interview Agent (MEDIUM)
- Make ReActInterviewAgent configurable
- Move hardcoded logic to config

---

### Sprint Tasks

#### Task 1: Extend Extraction Hints to Other Enum Fields
**Prerequisite**: None
**Test-First**: Write unit test with DumbLLM to verify current behavior, then add hint
**Real LLM**: Test in E2E after fix
**Files**: `config/agents/contact.yaml`, `src/legal_intake/llm/facade.py`

#### Task 2: Add Preprocessing for Single-Word Responses
**Prerequisite**: Task 1
**Test-First**: Unit test with DumbLLM
**Real LLM**: E2E test
**Files**: `src/legal_intake/llm/facade.py`

#### Task 3: Add SQLite State Persistence Tests
**Prerequisite**: None
**Test-First**: Write test that verifies core data persists (not exact state equality)
**Files**: `tests/test_database.py`, `tests/test_state.py`

#### Task 4: Parameterize ReActInterviewAgent
**Prerequisite**: Task 1 & 2
**Test-First**: Write tests for configurable behavior
**Files**: `src/legal_intake/agents/react_agent.py`

#### Task 5: E2E Test for Single-Word Responses
**Prerequisite**: Task 1 & 2
**Real LLM Only**: Use script from today
**Output**: `/Volumes/video/tmp/playwright/E2E_TEST_*.{json,mp4}`

---

### Testing Strategy

#### Unit Tests (DumbLLM Only)
```bash
# Run unit tests - fast, no API calls
uv run python -m pytest tests/test_api.py tests/test_dumb_llm.py tests/test_pipeline.py -q
```

#### Integration Tests (Optional)
```bash
# Full test suite - may timeout
uv run python -m pytest tests/ -q
```

#### E2E Tests (Real LLM Required)
```bash
# Start servers
uvicorn legal_intake.api.app:get_app --host 127.0.0.1 --port 8000 &
streamlit run ui/app.py --server.port 8501 &

# Run E2E test
python test_e2e_full.py

# Output in /Volumes/video/tmp/playwright/
# - *_api_transcript.json
# - *_ui_transcript.json  
# - *.mp4
```

---

### Definition of Done

- [ ] All enum fields have extraction hints for single-word responses
- [ ] Single-word "email", "phone", "sms" all extract correctly
- [ ] SQLite state persistence has automated tests
- [ ] Tests are resilient to adding new state fields
- [ ] ReActInterviewAgent is configurable
- [ ] E2E test runs successfully with real LLM
- [ ] All unit tests pass (DumbLLM)
- [ ] Lint passes

---

### Notes

- **Domain-specific code**: Only in `simulator/` package
- **Models**:
  - Agent (NVIDIA): `nvidia_nim/moonshotai/kimi-k2-instruct`
  - User (NVIDIA): `nvidia_nim/meta/llama-4-scout-17b-16e-instruct`

- **Dev Guidelines**:
  - Use `uv run python` instead of `python`
  - Run `make lint` and unit tests before committing
  - Prompt changes require E2E test with real LLM

---

## Adding a New Domain
1. Create `config/agents/domains/{new_domain}.yaml` with fields
2. Add summary to domain YAML for classification
3. That's it - no Python code changes needed

---

## Next Steps

### Immediate Priorities (This Week)
1. **Fix Conversation Flow Stalling**: Address LLM prompt/understanding issues with preferred contact extraction
2. **Ensure Real LLM Usage**: Verify all diagnostic tests use real LLM, not dumb LLM
3. **Improve LLM Prompt Engineering**: Enhance prompts for better single-word response interpretation
4. **Validate Fixes**: Run full diagnostic test suite with real LLM to confirm resolution

### Short-term Goals (Next Sprint)
1. **Architecture Phase 2**: Service layer implementation and LLM decoupling
2. **Parameterized Interview Agent**: Generic configurable interview agent
3. **CRUD App**: Admin interface for intake specialists
4. **Empathy Phase 2**: Automated empathy detection

### Debugging Action Items
1. **LLM Prompt Analysis**: Review and improve contact field extraction prompts
2. **Single-word Response Handling**: Add preprocessing for responses like "email", "phone", "sms"
3. **Conversation Flow Logic**: Examine review phase transition conditions
4. **Test Infrastructure**: Ensure all tests use real LLM configuration

---

## Notes

- **Domain-specific code location**: Only allowed in `simulator/` package
- **Models**:
  - Agent (NVIDIA): `nvidia_nim/moonshotai/kimi-k2-instruct`
  - User (NVIDIA): `nvidia_nim/meta/llama-4-scout-17b-16e-instruct`

- **Dev Guidelines**:
  - Use `uv run python` instead of `python`
  - Run `make lint` and `make test` before committing
  - Use `make integration` for comprehensive integration testing
  - Run `make ui-diagnostic` for UI debugging and validation

---

## Blocking Issues

1. **LLM Understanding Limitations**: Real LLM not interpreting single-word responses correctly, causing conversation flow to stall
2. **Test Configuration**: Diagnostic tests may still be using dumb LLM in some environments
3. **Prompt Engineering**: Need to improve prompts for better field extraction accuracy

---

## Technical Findings

1. **Session Management**: ✅ Fixed - Proper SQLAlchemy session lifecycle management prevents data contamination
2. **UI Test Reliability**: ✅ Fixed - Hidden test hooks provide stable element selection
3. **LLM Extraction**: ⏳ In Progress - LLM correctly extracts structured data but struggles with implicit/single-word responses
4. **Database Consistency**: ✅ Verified - Session IDs match perfectly between API and database