# Legal Intake Agent - Current State

## Status: Milestone 22 - Domain-Specific Python Code Removal (COMPLETED)

---

## Completed Work

### 1. Removed Domain-Specific Python Code from `llm` Package ✅
- **Problem**: Domain-specific code scattered throughout Python files
- **Changes**:
  - Removed `domain_data.py` (90 lines) - domain-specific Pydantic schemas
  - Removed `LegalDomain` enum and `DOMAIN_KEYWORDS` dict from `legal_issue.py`
  - Removed legacy config dicts from `agent_config.py` (~700 lines)
  - Removed domain keyword matching from `dumb.py` - now uses default domain
  - Removed hardcoded alias mappings from `facade.py` - now generated from YAML
  - Replaced all `domain or "landlord_tenant"` with `get_default_domain()`

### 2. Removed Hardcoded Defaults ✅
- All 8 locations with hardcoded "landlord_tenant" defaults now use dynamic `get_default_domain()`
- Default domain is now the first domain from YAML config

### 3. Updated Type Safety ✅
- Changed `LegalIssue.legal_domain` from `LegalDomain` enum to `str`
- Updated `validation_tools.py` to use dynamic YAML validation instead of static schemas
- Updated schema_tools.py with proper type handling

### 4. Cleaned Up Tests ✅
- Updated test_schemas.py to use string domain values
- Updated test_dumb_llm.py to test default domain behavior
- Deleted domain-specific test script (`test_domain_landlord_tenant.py`)

---

## Architecture

### Config Location
All domain configuration now lives in YAML files:
- Phase configs: `config/agents/contact.yaml`, `classification.yaml`
- Domain configs: `config/agents/domains/{domain}.yaml`
- Domain descriptions: `config/domains.yaml`

### Key Changes
- `agent_config.py`: Reduced from 900 to ~200 lines (delegation functions only)
- `legal_issue.py`: Reduced from 126 to 10 lines (LegalIssue model only)
- `dumb.py`: Domain classification returns default domain (no keyword matching)
- `facade.py`: Domain aliases generated dynamically from YAML

---

## Test Status
- 290 tests pass (3 skipped)
- Lint passes
- Type check passes

---

## Adding a New Domain
1. Create `config/agents/domains/{new_domain}.yaml` with fields
2. Add summary to domain YAML for classification
3. That's it - no Python code changes needed

---

## Notes

- **Domain-specific code location**: Only allowed in `simulator/` package
- **Models**:
  - Agent (NVIDIA): `nvidia_nim/moonshotai/kimi-k2-instruct`
  - User (NVIDIA): `nvidia_nim/meta/llama-4-scout-17b-16e-instruct`

- **Dev Guidelines**:
  - Use `uv run python` instead of `python`
  - Run `make lint` and `make test` before committing