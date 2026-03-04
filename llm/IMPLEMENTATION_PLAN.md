# Implementation Plan: Generalized Domain Configuration

## Overview
Externalize prompts and schemas from hardcoded Python to YAML configurations, enabling domain-specific field extraction for all legal domains.

## Configuration Location
`src/legal_intake/config/`

## Strategy
Test-driven, staged approach with all tests/lints passing at each stage.

---

## Stage 1: Create Config Infrastructure

**Goal**: Set up YAML config structure without modifying existing code

**Files to create**:
```
src/legal_intake/config/
├── __init__.py
├── agents/
│   ├── __init__.py
│   ├── contact.yaml
│   ├── classification.yaml
│   ├── interview_prompts.yaml
│   └── domains/
│       ├── __init__.py
│       ├── landlord_tenant.yaml
│       ├── personal_injury.yaml
│       ├── employment_law.yaml
│       ├── family_law.yaml
│       ├── contract_law.yaml
│       ├── consumer_legal.yaml
│       ├── immigration.yaml
│       ├── criminal_defense.yaml
│       ├── product_liability.yaml
│       └── insurance.yaml
```

**Steps**:
1. Create directory structure
2. Write YAML configs by extracting from `agent_config.py` and `facade.py`
3. Create `src/legal_intake/llm/config_loader.py` - loads YAML configs
4. Write unit tests for config loading

---

## Stage 2: Create AgentRegistry

**Goal**: Create registry that loads configs and provides lookup methods

**Files to create**:
- `src/legal_intake/llm/registry.py`

**Files to modify**:
- `src/legal_intake/llm/__init__.py` - export AgentRegistry

**Methods**:
- `get_contact_agent()` - returns contact phase config
- `get_classification_agent()` - returns classification phase config
- `get_domain_agent(domain: str)` - returns domain-specific config
- `get_interview_prompts()` - returns global interview prompts

---

## Stage 3: Fix Current Blocker

**Goal**: Fix `_get_valid_fields_for_phase()` to read from registry

**Files to modify**:
- `src/legal_intake/llm/facade.py`
- `src/legal_intake/llm/dumb.py`
- `src/legal_intake/agents/react_agent.py`

**Changes**:
1. Update `classify_review_response()` signature to accept `domain: str | None`
2. Replace `_get_valid_fields_for_phase()` to read from AgentRegistry
3. Update callers to pass domain parameter
4. Add backward compatibility (domain defaults to "landlord_tenant")

**Critical fix**:
```python
def _get_valid_fields_for_phase(self, phase: str, domain: str | None = None) -> list[str]:
    # Read from config instead of hardcoded lists
    if phase == "contact":
        config = get_phase_config("contact")
        return [f.name for f in config.fields] if config else []
    if phase == "classification":
        config = get_phase_config("classification")
        return [f.name for f in config.fields] if config else []
    if phase == "domain":
        config = get_domain_config(domain or "landlord_tenant")
        return [f.name for f in config.fields] if config else []
    if phase == "review":
        # Combine all fields from all phases
        all_fields = []
        contact_config = get_phase_config("contact")
        if contact_config:
            all_fields.extend([f.name for f in contact_config.fields])
        classification_config = get_phase_config("classification")
        if classification_config:
            all_fields.extend([f.name for f in classification_config.fields])
        domain_config = get_domain_config(domain or "landlord_tenant")
        if domain_config:
            all_fields.extend([f.name for f in domain_config.fields])
        return all_fields
    return []
```

---

## Stage 4: Refactor Extract Fields

**Goal**: Replace hardcoded schemas in `extract_fields()` with dynamic schema generation

**Files to modify**:
- `src/legal_intake/llm/facade.py`

**Changes**:
1. Remove hardcoded schema classes (`ContactExtraction`, `IssueExtraction`, `DomainExtraction`)
2. Use `config.build_schema()` from AgentRegistry
3. Use system prompts from config instead of hardcoded strings

---

## Stage 5: Externalize Interview Prompts

**Goal**: Move review/edit prompts to YAML config

**Files to modify**:
- `src/legal_intake/llm/facade.py`

**Changes**:
1. Replace 50+ line prompt in `classify_review_response()` with template from `interview_prompts.yaml`
2. Use string formatting to inject `{data_context}` and `{valid_fields}`

---

## Stage 6: Update DumbLLM

**Goal**: Apply same refactoring to DumbLLM for test compatibility

**Files to modify**:
- `src/legal_intake/llm/dumb.py`

---

## Stage 7: Integration Validation

**Tests**:
```bash
uv run python scripts/test_adversarial.py --domain landlord_tenant
uv run python scripts/test_adversarial.py --domain personal_injury
```

**Expected**:
- landlord_tenant: 100% completion
- personal_injury: 100% completion (up from 25%)

---

## Stage 8: Documentation & Cleanup

- Update `llm/STATE.md` - mark milestone complete
- Update `llm/GENERALIZED_DOMAIN_PLAN.md` - mark as implemented
- Update notebooks if needed

---

## Success Criteria

- ✅ All existing tests pass after each stage
- ✅ Lint passes after each stage
- ✅ personal_injury domain completes without infinite loop
- ✅ Architecture separates interview prompts from domain fields
- ✅ Configs are externalized to YAML
- ✅ No hardcoded domain-specific field lists in code