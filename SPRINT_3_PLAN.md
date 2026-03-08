# Sprint 3: Code Quality & Consolidation

**Goal:** Address critical issues from CODEBASE_ASSESSMENT.md, improve test coverage, consolidate on single agent implementation.

## Priority 1: Test Coverage (Critical)

### 1.1 Add HybridReActAgent Unit Tests
- **Files:** `tests/test_hybrid_react_agent.py` (new)
- **Tests needed:**
  - Field extraction from messages
  - Phase transitions (contact → classification → domain)
  - Review/confirmation flow
  - Correction handling ("actually my email is...")
  - Empathy acknowledgment triggers
- **Use DumbLLM** for deterministic results
- **Estimate:** 1 day

### 1.2 Add Pipeline Integration Tests
- **Files:** `tests/test_pipeline.py` (extend)
- **Tests needed:**
  - Full conversation flow (contact → complete)
  - State persistence after each turn
  - Error recovery
- **Estimate:** 0.5 day

---

## Priority 2: Error Handling (High Impact)

### 2.1 Fix LLM Error Handling
- **Files:** `src/legal_intake/llm/facade.py`
- **Changes:**
  - Create `LLMError` exception class
  - Raise exceptions on LLM failures (don't return in content)
  - Add error wrapper in `endpoints.py` to convert to HTTP 500
- **Estimate:** 0.5 day

### 2.2 Add Global Exception Handler
- **Files:** `src/legal_intake/api/app.py`
- **Changes:**
  - Add `@app.exception_handler` for consistent error responses
  - Return proper error structure: `{"error": "...", "type": "..."}`
- **Estimate:** 0.25 day

---

## Priority 3: Config Consolidation (Quick Wins)

### 3.1 Externalize PHASE_WEIGHTS
- **Files:** `src/legal_intake/state/conversation.py`, `interview_prompts.yaml`
- **Changes:**
  - Add `phase_weights` to YAML
  - Remove `PHASE_WEIGHTS` constant
  - Add `get_phase_weights()` function in config
- **Estimate:** 0.25 day

### 3.2 Externalize Empathy Config
- **Files:** `src/legal_intake/agents/empathy_handler.py`, `interview_prompts.yaml`
- **Changes:**
  - Move `max_acknowledgments_per_conversation` to YAML
  - Remove magic number `2`
- **Estimate:** 0.25 day

---

## Priority 4: Code Consolidation (Medium Effort)

### 4.1 Remove Duplicate get_data_key
- **Files:** `agents/react_agent.py`, `pipeline/graph.py`, `agents/state_manager.py`
- **Changes:**
  - Keep `state_manager.py` as canonical
  - Import from there in other files
  - Remove duplicate implementations
- **Estimate:** 0.25 day

### 4.2 Add Pagination to List Endpoints
- **Files:** `src/legal_intake/api/endpoints.py`
- **Changes:**
  - Add `limit` and `offset` params to `GET /sessions`
  - Return `total_count` in response for pagination UI
- **Estimate:** 0.25 day

---

## Priority 5: Documentation (If Time)

### 5.1 Add Module Docstrings
- **Files:** Key modules without docs
- **Add:** Explain purpose and dependencies

---

## Dependencies & Order

```
Week 1:
├── 1.1 HybridReActAgent tests ─┐
├── 2.1 LLM error handling      ├─ Can parallel
├── 3.1 Externalize PHASE_WEIGHTS┘
│
├── 1.2 Pipeline tests
├── 2.2 Global exception handler
│
└── 3.2 Externalize empathy config

Week 2:
├── 4.1 Remove duplicate get_data_key
├── 4.2 Add pagination
│
└── 5.1 Documentation (if time)
```

---

## Success Criteria

- [ ] HybridReActAgent tests: 20+ new tests passing
- [ ] LLM errors now raise exceptions, not return in content
- [ ] PHASE_WEIGHTS loaded from YAML
- [ ] get_data_key in single location
- [ ] GET /sessions has pagination
- [ ] All existing tests still pass (307+)

---

## Notes

- **Skipping:** ReactAgent deprecation (too risky without full test coverage)
- **Post-sprint:** Consider refactoring LLMFacade if time permits
