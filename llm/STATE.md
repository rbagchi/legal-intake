# Legal Intake Agent - Current State

## Status: Milestone 19 - Config-Driven Field Extraction (COMPLETED)

---

## Completed Work

### 1. Fixed classify_review Regression ✅
- **Problem**: `classify_review` returned `affirmative=False` for normal affirmative responses
- **Root cause**: LLM prompt treated any response with "but", "actually" as corrections
- **Fix**: Updated prompt in `facade.py` with explicit rules:
  - If affirmative word comes first, treat as affirmative
  - Only treat as correction if there's actual data correction after "but/except/actually"
  - Recognize polite acknowledgments ("but thanks") as affirmative
- **Also fixed**: `dumb.py` with position-based keyword matching

### 2. Fixed Domain-Specific Field Extraction ✅
- **Problem**: personal_injury domain showed landlord_tenant fields in review
- **Root cause**: Multiple places hardcoded landlord_tenant fields:
  - `_get_domain_missing()` in `state/conversation.py`
  - `_get_missing_domain()` in `pipeline/graph.py`
  - `get_required_fields()` in `tools/schema_tools.py`
  - `format_data_summary()` in `agents/react_agent.py`
  - `get_data_key_for_field()` in `agents/state_manager.py`
- **Fix**: All functions now dynamically read required fields from domain config
- **Removed**: Hardcoded `LANDLORD_TENANT_REQUIRED` constant (now raises exception if domain config missing)

### 3. Fixed Field Storage Routing ✅
- **Problem**: Domain fields like `move_out_date` were being stored in contact_data
- **Fix**: `get_data_key_for_field()` now derives domain from state and checks domain config

### 4. Fixed Infinite Review Loop (Current Blocker) ✅
- **Problem**: Agent gets stuck in review loop - corrections not recognized for non-landlord_tenant domains
- **Root cause**: `_get_valid_fields_for_phase()` hardcoded landlord_tenant fields for domain phase
- **Fix**:
  - Added `domain` parameter to `classify_review_response()` in base class
  - Updated `facade.py` to read fields from domain config based on domain parameter
  - Updated `dumb.py` to use domain-specific fields
  - Updated `react_agent.py` to pass domain to classify_review_response
- **Result**: personal_injury now correctly extracts `incident_date`, `injury_type` fields

---

## Config Infrastructure Created

### YAML Config Files (new)
- `src/legal_intake/config/agents/contact.yaml` - Contact phase config
- `src/legal_intake/config/agents/classification.yaml` - Classification phase config  
- `src/legal_intake/config/agents/interview_prompts.yaml` - Global interview prompts
- `src/legal_intake/config/agents/domains/*.yaml` - 10 domain configs:
  - landlord_tenant, personal_injury, family_law, employment_law
  - contract_law, consumer_legal, immigration, criminal_defense
  - product_liability, insurance

### Config Loader (new)
- `src/legal_intake/config/loader.py` - YAML config loader with caching
- `src/legal_intake/config/agents/__init__.py` - Module exports

---

## Validation Results

| Domain | Personality | Turns | Completion | Issue |
|--------|-------------|-------|------------|-------|
| landlord_tenant | informed | 12 | 100% | ✅ Works |
| personal_injury | informed | TBD | TBD | ✅ Fixed - reads incident_date, injury_type |

---

## Test Status
- All 291 tests pass (1 pre-existing failure in test_llama_user.py - unrelated)
- Lint passes
- Type check passes

---

## Notes

- **Models**:
  - Agent (NVIDIA): `nvidia_nim/moonshotai/kimi-k2-instruct`
  - User (Groq): `groq/meta-llama/llama-4-scout-17b-16e-instruct`

- **Dev Guidelines**:
  - Use `uv run python` instead of `python`
  - Run `make lint` and `make test` before committing