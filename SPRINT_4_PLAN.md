# Sprint 4: Polish & Integration Tests

**Goal:** Address remaining issues from CODEBASE_ASSESSMENT.md, improve error handling consistency, and add integration tests.

---

## Priority 1: Fix Exports & Error Handling

### 1.1 Export get_data_key in agents/__init__.py
- **File:** `src/legal_intake/agents/__init__.py`
- **Changes:** Add `get_data_key` to exports
- **Estimate:** 0.1 day

### 1.2 Fix Broad Exception Handling
- **Files:** 
  - `src/legal_intake/agents/empathy_handler.py`
  - `src/legal_intake/agents/hybrid_react_agent.py`
- **Changes:**
  - Replace `except Exception:` with specific exception handling
  - Log errors instead of silently returning empty/default
- **Estimate:** 0.25 day

---

## Priority 2: Externalize Hardcoded Values

### 2.1 Externalize quality_score
- **Files:** Check where `quality_score=75` is hardcoded
- **Changes:** Add to config or make configurable
- **Estimate:** 0.25 day

### 2.2 Check for Other Hardcoded Values
- **Search:** Grep for other magic numbers/strings that should be configurable
- **Estimate:** 0.25 day

---

## Priority 3: Integration Tests

### 3.1 Add Full Pipeline Integration Test
- **File:** `tests/test_integration_pipeline.py` (new)
- **Tests:**
  - Full flow: start session → contact → classification → domain → complete
  - State persistence after each turn
  - Database recovery
- **Estimate:** 0.5 day

### 3.2 Add API + Agent Integration Test
- **File:** `tests/test_integration_api.py` (new)
- **Tests:**
  - POST /session/start → get intro
  - POST message → validate response structure
  - Error handling end-to-end
- **Estimate:** 0.5 day

---

## Priority 4: Code Cleanup (If Time)

### 4.1 Remove Dead Code
- Check for unused imports, functions
- Remove if found

### 4.2 Add Module Docstrings
- Add to key modules missing docs

---

## Dependencies & Order

```
Day 1:
├── 1.1 Export get_data_key
├── 1.2 Fix exception handling
│
Day 2:
├── 2.1 Externalize quality_score
├── 2.2 Search for other hardcoded values
│
Day 3:
├── 3.1 Full pipeline integration test
├── 3.2 API + agent integration test
│
Day 4:
└── 4.x Cleanup (if time)
```

---

## Success Criteria

- [ ] get_data_key exported from agents/
- [ ] No bare `except Exception:` - specific handling + logging
- [ ] quality_score configurable (if used)
- [ ] 2 new integration test files with 10+ tests
- [ ] All existing tests still pass (329+)
