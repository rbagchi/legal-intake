# Legal Intake Agent - Current State

## Status: Milestone 13 Complete - Review Phase & Field Updates Fixed

---

## Completed

### Milestone 13: Review State Persistence & LLM Response Classification

**Completed Fixes**:
1. ✅ **Added REVIEW phase handling** - REVIEW phase now properly shows final summary before transitioning to COMPLETE
2. ✅ **Enhanced logging** - Added detailed logging for corrections being applied, including success/failure tracking
3. ✅ **Added `model_config = {"extra": "forbid"}`** to all Pydantic models for Groq compatibility
4. ✅ **Changed `classify_review_response`** to use `function_calling` method instead of `json_schema`
5. ✅ **Removed API rate limiting middleware** - use load balancer for production
6. ✅ **Added comprehensive LLM call logging** - tracks rate limit waits, API calls, extraction results
7. ✅ **Fixed field name mapping in review corrections** - LLM now uses canonical field names when extracting corrections
8. ✅ **Fixed REVIEW phase transition logic** - eliminated double-handling of review responses

**Root Cause & Resolution**:
1. **Field name mapping issue**: LLM was inferring field names from natural language without knowing canonical names. Fixed by:
   - Passing current data and valid field names to `classify_review_response()`
   - Escaping JSON curly braces in LangChain prompt templates
   - Using structured output with explicit field name instructions

2. **REVIEW phase infinite loop**: Logic was handling review responses twice (lines 137 and 150). Fixed by:
   - Removing duplicate handling in REVIEW phase branch
   - Only showing review summary when not already awaiting confirmation

---

## Blockers

None - milestone complete.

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
- **API rate limiting removed** - use load balancer if needed for production
- **LLM rate limiting active** - protects external API quota (default: 5/min, 100/session)
- **LLM call logging added** - logs when rate limits hit, waits complete, API calls start/end
- **Adversarial test scripts**: `scripts/test_adversarial.py` (full flow), `scripts/test_domain_only.py` (domain phase focus)
- **JSON schema compatibility** - Groq requires `additionalProperties: false` on all objects in structured output schemas
- **All Pydantic models** now have `model_config = {"extra": "forbid"}` for Groq compatibility
- **classify_review_response** uses `function_calling` method (more compatible than `json_schema`)
- **Rate limiting working** - logs show ~11s waits between API calls, respecting 5/min limit
- **Models**: Agent uses `moonshotai/kimi-k2-instruct-0905` (Groq), User simulator uses same for consistency
- **Natural conversation flow working** through contact → classification → domain → review → complete phases
- **Full flow tested and working** - adversarial test completes in ~16 turns with all phases transitioning correctly
