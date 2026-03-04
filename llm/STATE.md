# Legal Intake Agent - Current State

## Status: Milestone 19 - Generalized Domain Agents (Planning)

---

## In Progress

### Milestone 19: Externalize Prompts & Domain-Specific Schemas

**Goal**: Move prompts and schemas from hardcoded Python to YAML configs, enabling domain-specific agents with different field schemas.

**Design Document**: `llm/GENERALIZED_DOMAIN_PLAN.md`

**Why Needed**:
- Current `DomainExtraction` schema is hardcoded for landlord/tenant only
- Each legal domain needs different fields (e.g., personal injury needs incident_type, injury_description)
- Prompts should be configurable without code changes

**Implementation Plan** (see GENERALIZED_DOMAIN_PLAN.md for details):
1. Create `AgentConfig` and `AgentRegistry` classes
2. Write YAML config files for 8 legal domains
3. Create `DomainAgent` class using config + dynamic schema
4. Refactor `LiteLLMFacade` - remove hardcoded prompts/schemas (100+ lines)
5. Integration testing with adversarial script
6. Add config validation
7. Remove legacy `facade.py` - update notebooks to use `get_litellm_facade()`

**Files to Refactor**:
- `litellm_facade.py`: Remove VALID_DOMAINS, schemas (lines 30-100), hardcoded prompts (lines 269-283, 326-349), field mappings (lines 381-410)
- `facade.py`: Delete entirely (68 lines) - deprecated compatibility layer only used in 2 notebooks

**Domain Survey** (from samples/Untitled.csv):
- landlord_tenant: deposit, photos, checklist, move_out_date, landlord_response
- personal_injury: incident_date, injury_description, liable_party, location_type
- auto_insurance: accident_type, vehicle_value, other_parties, policy_limits_issue
- employment_law: employment_type, pay_type, hours_worked, issue_type
- consumer_legal: vendor_name, amount_paid, has_contract, vendor_status
- contract_law: contract_type, parties_involved, equity_terms, consideration
- product_liability: product_type, defect_type, injury_severity, has_evidence
- insurance_claims: claim_type, policy_type, denial_reason, appeal_attempts

---

## Completed

### Milestone 17: Phone Number Bug Fix

**Bug Found**: Phone number collection infinite loop
- User provided phone number `555-456-7890` in test profile
- LLM extracted phone successfully but validation failed
- Agent kept asking "What phone number should we use?" for 25 turns

**Root Cause**: Test phone `555-456-7890` uses fictional 555 area code, which `phonenumbers` library correctly rejects as invalid

**Fix Applied**:
- Changed test profile phone from `555-456-7890` to `415-555-1234` (valid area code)
- Updated in `scripts/test_adversarial.py`

**Test Results** (Kimi Agent + Llama User):
- Configuration: NVIDIA Kimi agent + Groq Llama user simulator
- Status: **SUCCESS** - Completed in 12 turns
- Phases: Contact (5 turns) → Classification (2 turns) → Domain (4 turns) → Review (1 turn) → Complete

**Conversation Flow**:
1. Contact: Collected name, email, phone (415-555-1234), preferred_contact
2. Classification: Issue summary + legal domain (landlord_tenant)
3. Domain: State (NY), deposit ($3000), written_lease, has_photos
4. Review: Final confirmation - user corrected lease/photos during review

---

## In Progress

---

## Completed

### Milestone 16: Router-based Rate Limiting with Instructor

**Completed Work**:
1. ✅ **Replaced ChatLiteLLM with Router** - LiteLLM Router properly enforces `rpm` limits
2. ✅ **Added Instructor for structured output** - Cleaner than LangChain for single-shot extraction
3. ✅ **Fixed template escaping** - JSON in prompts no longer parsed as LangChain variables
4. ✅ **Updated LlamaUser** - Uses Router for rate limiting
5. ✅ **Removed langchain-litellm dependency** - Simplified to Router + instructor
6. ✅ **Updated adversarial test script** - Added `--agent-provider`, `--agent-model`, `--user-provider`, `--user-model` args for separate agent/user LLM configs

**Key Changes**:
- `src/legal_intake/llm/litellm_facade.py` - Uses Router + instructor
- `src/legal_intake/simulator/llama_user.py` - Uses Router for rate limiting
- `scripts/test_adversarial.py` - Now supports separate agent/user providers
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

**Active Bug**: Phone number field extraction loop
- Field extraction succeeds but value not stored in state
- Agent keeps asking for phone number that was already provided
- Need to debug contact phase extraction logic

**Known Issues**:
- Default `rate_limit_per_minute=5` is conservative; increased to 10 in `.env`
- NVIDIA API may still return 429 under heavy load (Router retries automatically)
- Groq has daily limit (1000 RPD) - switch to NVIDIA if exhausted

**Resolved Issues**:
- ✅ **Embedded corrections** - "Yes, but my name is [xxx]" now treated as edit, not confirmation

**Recommended Next Steps**:
1. ~~Fix phone number extraction bug~~ - FIXED (d2065d0): Changed to lenient validation, accepts 555-xxx-xxxx
2. ~~Implement embedded correction detection~~ - FIXED (04874f5): "Yes, but my name is [xxx]" treated as edit
3. ~~Fix REVIEW phase not transitioning to COMPLETE~~ - FIXED: Added transition after review confirmed
4. Monitor extraction quality across personality types
5. Consider type checker fixes for `ty` errors (non-blocking)

---

## Notes

- **Dev Guidelines**:
  - Use `uv run python` instead of `python` - this project uses uv for dependency management
  - Run `make lint` to check code quality before committing
  - Run `make test` to run tests before committing
  - **Both lint AND tests must pass before committing** - not just one or the other
  - Fix ALL test warnings before committing - warnings indicate issues that could become errors
  - Third-party library type stubs may be incomplete; use `# type: ignore` comments sparingly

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
  - Agent (NVIDIA): `moonshotai/kimi-k2-instruct-0905`
  - Agent (Groq): `moonshotai/kimi-k2-instruct-0905`
  - User Simulator (Groq): `meta-llama/llama-4-scout-17b-16e-instruct`
  - User Simulator (NVIDIA): `meta/llama-3.1-8b-instruct`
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
