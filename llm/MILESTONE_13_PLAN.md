# Milestone 13: Review State Persistence & LLM Response Classification

## Problem Statement

The natural conversation flow is broken due to two critical issues:

1. **State Persistence Gap**: Review tracking state (`_awaiting_review_confirmation`, `_reviewed_phases`) is stored in-memory on the agent instance, but the API creates a new agent for each request. This causes the agent to lose track of where it is in the review confirmation flow.

2. **Keyword-Based Classification**: Response classification uses hardcoded keyword lists instead of LLM evaluation, making the agent brittle and unable to handle natural language variations.

---

## Architecture Changes

### 1. Persist Review State in ConversationState

**Current State Fields** (TypedDict):
```python
session_id: str
phase: AgentPhase
turn_count: int
contact_data: dict[str, Any]
issue_data: dict[str, Any]
domain_data: dict[str, Any]
messages: Annotated[list[dict[str, str]], add_messages]
quality_score: int
confidence_score: float
```

**New Fields to Add**:
```python
reviewed_phases: list[str]           # ["contact", "classification", "domain"]
current_review_phase: str | None     # Which phase is being reviewed
review_summary: dict[str, Any] | None # Structured summary for final review
```

**Files to Modify**:
- `src/legal_intake/state/conversation.py` - Add new fields to TypedDict
- `src/legal_intake/db/models.py` - Add columns to `IntakeData` model
- `src/legal_intake/db/repository.py` - Update `save_state()` and `load_state()`
- `src/legal_intake/agents/react_agent.py` - Use state fields instead of instance variables

---

### 2. LLM-Based Response Classification

**Current Approach** (keyword matching):
```python
affirmative = any(word in user_lower for word in ["yes", "correct", "right", ...])
negative = any(word in user_lower for word in ["no", "wrong", "incorrect", ...])
```

**New Approach** (LLM classification with structured output):

**ResponseIntent Enum**:
```python
class ResponseIntent(StrEnum):
    CONFIRM = "confirm"      # User confirms, proceed/transition
    CORRECT = "correct"      # User provides correction data
    CLARIFY = "clarify"      # User asks question (no state change)
    UNRELATED = "unrelated"  # No relevant action (no-op)
```

**ResponseClassification Schema**:
```python
class ResponseClassification(BaseModel):
    intent: ResponseIntent
    corrections: dict[str, Any] | None     # Populated if intent == CORRECT
    clarification_answer: str | None       # Populated if intent == CLARIFY
    confidence: float                      # LLM confidence in classification
```

**Files to Create/Modify**:
- `src/legal_intake/llm/schemas.py` (new) - `ResponseIntent`, `ResponseClassification`
- `src/legal_intake/llm/base.py` - Add `classify_response()` abstract method
- `src/legal_intake/llm/facade.py` - Implement `classify_response()` with LangChain
- `src/legal_intake/llm/dumb.py` - Implement `classify_response()` (keyword-based for tests)
- `src/legal_intake/agents/react_agent.py` - Use `classify_response()` instead of keywords

---

### 3. Dual-Format Review Summary

The final REVIEW phase should provide both:
- **Structured summary**: For UI/programmatic consumption (`state["contact_data"]`, etc.)
- **Natural language summary**: For conversation flow (LLM-generated paragraph)

**ReviewSummary Schema**:
```python
class ReviewSummary(BaseModel):
    # Structured data
    contact: ContactData
    issue: IssueData  
    domain: DomainData
    
    # Natural language summary
    summary_text: str  # LLM-generated conversational summary
```

---

## State Machine Flow

```
CONTACT → (all fields collected) → show contact review → await confirmation
    ↓ (CONFIRM)
CLASSIFICATION → (all fields collected) → show classification review → await confirmation
    ↓ (CONFIRM)
DOMAIN → (all fields collected) → show domain review → await confirmation
    ↓ (CONFIRM)
REVIEW → show final summary (structured + natural) → await confirmation
    ↓ (CONFIRM)
COMPLETE
```

**Each review step**:
1. Show phase-specific summary
2. Call `llm.classify_response()` on user input
3. Handle based on `ResponseIntent`:
   - `CONFIRM`: Add to `reviewed_phases`, transition next
   - `CORRECT`: Extract corrections, update state, re-show summary
   - `CLARIFY`: Answer question, re-await confirmation
   - `UNRELATED`: Re-prompt for confirmation

---

## Implementation Tasks

### Phase 1: State Persistence
- [ ] 13.1 Add review fields to `ConversationState` TypedDict
- [ ] 13.2 Update `create_initial_state()` with new field defaults
- [ ] 13.3 Add columns to `IntakeData` SQLAlchemy model
- [ ] 13.4 Update `save_state()` to persist new fields
- [ ] 13.5 Update `load_state()` to restore new fields
- [ ] 13.6 Remove instance variables from `ReActInterviewAgent`
- [ ] 13.7 Update agent to read/write from state fields

### Phase 2: Response Classification
- [ ] 13.8 Create `ResponseIntent` enum in `llm/schemas.py`
- [ ] 13.9 Create `ResponseClassification` Pydantic model
- [ ] 13.10 Add `classify_response()` to `BaseLLM` abstract class
- [ ] 13.11 Implement `classify_response()` in `LLMFacade` (LangChain structured output)
- [ ] 13.12 Implement `classify_response()` in `DumbLLM` (keyword-based for tests)
- [ ] 13.13 Update `_handle_review_response()` to use `classify_response()`

### Phase 3: Review Summary
- [ ] 13.14 Create `ReviewSummary` Pydantic model
- [ ] 13.15 Update REVIEW phase handling to generate dual-format summary
- [ ] 13.16 Ensure final REVIEW → COMPLETE transition works

### Phase 4: Testing
- [ ] 13.17 Add tests for new `ConversationState` fields
- [ ] 13.18 Add tests for `DumbLLM.classify_response()`
- [ ] 13.19 Add tests for `LLMFacade.classify_response()`
- [ ] 13.20 Add tests for review flow with persisted state
- [ ] 13.21 Add end-to-end test for full review confirmation flow
- [ ] 13.22 Run full test suite, ensure 273+ tests passing

---

## Testing Strategy

1. **Unit Tests**: Test each component in isolation with DumbLLM
2. **Integration Tests**: Test full review flow with persisted state
3. **Adversarial Tests**: Test with LlamaUser personalities (INFORMED, CONFUSED, SUSPICIOUS)
4. **Demo Notebook**: `notebooks/13_review_fix_demo.ipynb` showing fixed conversation

---

## Key Design Decisions

1. **Persist all review state**: No in-memory tracking; everything in `ConversationState`
2. **LLM for all classification**: No keyword matching in production code
3. **DumbLLM keeps keywords**: For deterministic unit testing
4. **Dual-format summary**: Structured for UI, natural for conversation
5. **Four intent types**: CONFIRM, CORRECT, CLARIFY, UNRELATED - simple state machine actions

---

## Success Criteria

- [ ] Review state persists across API requests
- [ ] LLM classifies user responses instead of keyword matching
- [ ] Agent completes full conversation flow without getting stuck
- [ ] All 273+ tests passing
- [ ] Demo notebook shows successful conversation completion
