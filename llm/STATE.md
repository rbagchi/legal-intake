# Legal Intake Agent - Current State

## Status: Milestone 16 Complete - Router-based Rate Limiting

---

## Completed

### Milestone 16: Router-based Rate Limiting with Instructor

**Completed Work**:
1. ✅ **Replaced ChatLiteLLM with Router** - LiteLLM Router properly enforces `rpm` limits
2. ✅ **Added Instructor for structured output** - Cleaner than LangChain for single-shot extraction
3. ✅ **Fixed template escaping** - JSON in prompts no longer parsed as LangChain variables
4. ✅ **Updated LlamaUser** - Uses Router for rate limiting
5. ✅ **Removed langchain-litellm dependency** - Simplified to Router + instructor

**Key Changes**:
- `src/legal_intake/llm/litellm_facade.py` - Uses Router + instructor
- `src/legal_intake/simulator/llama_user.py` - Uses Router for rate limiting
- Added dependency: `instructor`
- Removed dependency: `langchain-litellm`

**Architecture**:
- `LiteLLMFacade` uses Router with `rpm` parameter (token bucket algorithm)
- Instructor wraps `router.acompletion` for async structured extraction
- Pydantic schemas define response models
- Router handles retries automatically (num_retries=3, retry_after=10s)

### Milestone 15: LiteLLM Integration with LangChain Structured Output

**Completed Work**:
1. ✅ **Implemented LiteLLM facade** - Unified LLM interface across Groq, NVIDIA, OpenAI
2. ✅ **Added LangChain structured output** - `with_structured_output()` with `function_calling` method
3. ✅ **Built-in rate limiting** - LiteLLM handles RPM/TPM limits automatically
4. ✅ **Singleton pattern** - Single shared instance for rate limit coordination
5. ✅ **Updated LlamaUser** - Uses LiteLLM for user simulation
6. ✅ **Updated notebook** - Uses `get_litellm_facade()` instead of `LLMFacade`

**Key Changes**:
- New file: `src/legal_intake/llm/litellm_facade.py`
- Updated: `src/legal_intake/simulator/llama_user.py` - uses LiteLLM directly
- Updated: `notebooks/generate_all_conversations.ipynb` - uses LiteLLM facade
- Dependencies added: `litellm`, `langchain-litellm`

**Architecture**:
- `LiteLLMFacade` implements `BaseLLM` interface (drop-in replacement)
- Uses `ChatLiteLLM` from `langchain_litellm` for LangChain compatibility
- Structured output via `with_structured_output(schema, method="function_calling")`
- Pydantic schemas define field names and descriptions (no hardcoding)

**Turn Budget**:
- Contact: 4 fields × 3 = 12 turns
- Classification: 2 fields × 3 = 6 turns
- Domain: 6 fields × 3 = 18 turns
- Review: 1 field × 3 = 3 turns
- Buffer: 6 turns
- **Recommended max_turns: 45**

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

None - Router-based rate limiting working.

**Known Issues**:
- Default `rate_limit_per_minute=5` is conservative; increased to 10 in `.env`
- NVIDIA API may still return 429 under heavy load (Router retries automatically)
- Groq has daily limit (1000 RPD) - switch to NVIDIA if exhausted
- **Embedded corrections missed** - User said "Yep, that's right—except I go by Casey, not Cassandra" but system treated as confirmation

**Embedded Correction Issue** (rambling personality test):
- User: "Yep, that's right—oh, except I go by Casey, not Cassandra... Casey is fine"
- System: Treated as `is_affirmative=True` with no corrections
- Root cause: `classify_review_response()` prompt frames as binary (confirm OR correct)
- User's "except" signal was ignored

**Improvement Options**:
1. **Update system prompt** to recognize mixed responses:
   ```
   A user may confirm most information while correcting specific fields.
   Look for "except", "actually", "but", "no wait" within affirmative responses.
   ```
2. **Add few-shot examples** to prompt:
   ```
   "Yes that's right, except my name is John not Jon"
   → is_affirmative=True, corrections={"full_name": "John"}
   ```
3. **Post-processing keyword scan** for correction indicators before finalizing `is_affirmative=True`

**Recommended Next Steps**:
1. Implement embedded correction detection (option 1 or 2 recommended)
2. Monitor extraction quality across personality types
3. Consider type checker fixes for `ty` errors (non-blocking)

---

## Notes

- **Dev Guidelines**:
  - Run `make lint` to check code quality before committing
  - Run `make test` to run tests before committing
  - Both must pass before checking in any changes

- **LiteLLM Router Configuration**:
  - `get_litellm_facade(LLMConfig(provider="nvidia"))` - creates singleton
  - Router enforces `rpm` via token bucket algorithm
  - Automatic retries on 429 errors (num_retries=3, retry_after=10s)
  - Model alias: `default` maps to configured provider

- **Structured Output with Instructor**:
  - `instructor.from_litellm(router.acompletion)` wraps async completion
  - Pydantic schemas define response models
  - `client.chat.completions.create(response_model=Schema, ...)`
  - Cleaner than LangChain for single-shot extraction

- **Models**:
  - Groq: `moonshotai/kimi-k2-instruct-0905`
  - NVIDIA: `moonshotai/kimi-k2-instruct`
  - OpenAI: `gpt-4o-mini` (fallback)

- **Rate Limiting**:
  - Router's `rpm` parameter uses token bucket (enforces limit)
  - Configured via `settings.rate_limit_per_minute` (default: 5)
  - Singleton Router shared across all LLM calls
  - LlamaUser uses separate Router instance for user simulation

- **Turn Budget**:
  - 3× fields per phase minimum
  - Contact: 12, Classification: 6, Domain: 18, Review: 3
  - Recommended: 45 turns total
