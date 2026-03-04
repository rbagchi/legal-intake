# Generalized Domain Agent Plan

## Overview

Externalize prompts and schemas from hardcoded Python to YAML configurations, enabling domain-specific agents with different field schemas for each legal domain.

## Current State

### Hardcoded Prompts and Schemas

Prompts and schemas are hardcoded in `litellm_facade.py`:

```python
if phase == "contact":
    schema = ContactExtraction
    system_msg = "Extract contact information..."
elif phase == "classification":
    schema = IssueExtraction
    system_msg = f"Analyze the user's legal issue..."
else:
    schema = DomainExtraction
    system_msg = "Extract domain-specific information..."
```

**Problems:**
1. Domain extraction uses a single schema (`DomainExtraction`) for all legal domains, but each domain needs different fields
2. Prompts are hardcoded in Python - changes require code modifications
3. `classify_review_response()` has a 50+ line prompt embedded in the code (lines 326-349)
4. Schema classes (`ContactExtraction`, `IssueExtraction`, `DomainExtraction`) are defined inline

### Legacy Files

**`src/legal_intake/llm/facade.py`** - Deprecated compatibility layer:
- Only used in 2 notebooks (`adversarial_conversation.ipynb`, `debug_extraction.ipynb`)
- Redirects all calls to `LiteLLMFacade`
- Emits deprecation warnings
- Can be removed after updating notebooks

### Files to Refactor

| File | Lines to Remove | Changes Needed |
|------|-----------------|----------------|
| `litellm_facade.py` | 30-100 (VALID_DOMAINS, schemas) | Move to configs |
| `litellm_facade.py` | 269-283 (extract_fields prompts) | Use registry lookup |
| `litellm_facade.py` | 326-349 (review prompt) | Externalize to config |
| `litellm_facade.py` | 381-410 (field mappings) | Move to configs |
| `facade.py` | Entire file (68 lines) | Delete after notebook updates |

## Proposed Architecture

```
config/
├── agents/
│   ├── contact.yaml              # Contact phase config
│   ├── classification.yaml       # Classification phase config
│   └── domains/
│       ├── landlord_tenant.yaml
│       ├── personal_injury.yaml
│       ├── auto_insurance.yaml
│       ├── employment_law.yaml
│       ├── consumer_legal.yaml
│       ├── contract_law.yaml
│       ├── product_liability.yaml
│       └── insurance_claims.yaml
```

## Legal Domain Survey

Based on `samples/Untitled.csv`, identified 8 legal domains:

| Domain | Sample Question | Key Fields |
|--------|-----------------|------------|
| Landlord/Tenant | Deposit withheld, flooring damage | state, deposit_amount, damage_claimed, has_photos, has_checklist, move_out_date, landlord_response |
| Personal Injury | Sidewalk trip, umbrella insurance | state, incident_date, incident_type, injury_description, liable_party, has_medical_records, insurance_claimed, location_type |
| Auto/Insurance | Parked car hit, policy limits | state, accident_date, accident_type, vehicle_value, other_parties, insurance_status, at_fault_insurance, policy_limits_issue |
| Employment Law | Salaried overtime, exemptions | state, employment_type, pay_type, hours_worked, issue_type, has_employment_contract, employer_size |
| Consumer Legal | Contractor took deposit, vanished | state, vendor_name, service_type, amount_paid, has_contract, has_receipt, communication_type, vendor_status |
| Contract Law | Sweat equity, ownership guarantees | state, contract_type, parties_involved, equity_terms, has_written_contract, contract_status, consideration |
| Product Liability | Vehicle defect, dealer negligence | state, product_type, defect_type, injury_severity, dealer_manufacturer_contacted, has_evidence, prior_complaints |
| Insurance Claims | Denied claim, group plan dispute | state, claim_type, policy_type, denial_reason, appeal_attempts, regulatory_contacted, coverage_details |

## Domain Config Examples

### landlord_tenant.yaml

```yaml
domain: landlord_tenant
system_prompt: |
  Extract landlord-tenant case details. Focus on lease terms, deposit issues,
  eviction concerns, and property condition disputes.
fields:
  - name: state
    type: string
    description: US state where property is located
  - name: deposit_amount
    type: string
    description: Security deposit amount
  - name: has_written_lease
    type: boolean
    description: Whether there is a written lease agreement
  - name: damage_claimed
    type: string
    description: Type of damage landlord is claiming
  - name: has_photos
    type: boolean
    description: Whether user has photos of property condition
  - name: has_checklist
    type: boolean
    description: Whether user has move-in checklist
  - name: move_out_date
    type: string
    description: Move-out date or time since moved out
  - name: landlord_response
    type: string
    description: Landlord's response or communication about the issue
```

### personal_injury.yaml

```yaml
domain: personal_injury
system_prompt: |
  Extract personal injury case details. Focus on incident circumstances,
  injuries, liability, and insurance coverage.
fields:
  - name: state
    type: string
    description: US state where incident occurred
  - name: incident_date
    type: string
    description: Date when the incident occurred
  - name: incident_type
    type: string
    description: Type of incident (slip, trip, auto, product, etc.)
  - name: injury_description
    type: string
    description: Description of injuries sustained
  - name: liable_party
    type: string
    description: Who is believed to be responsible
  - name: has_medical_records
    type: boolean
    description: Whether medical records are available
  - name: insurance_claimed
    type: boolean
    description: Whether an insurance claim was filed
  - name: location_type
    type: string
    description: Where incident occurred (sidewalk, store, home, etc.)
```

### auto_insurance.yaml

```yaml
domain: auto_insurance
system_prompt: |
  Extract auto accident and insurance case details. Focus on accident
  circumstances, insurance coverage, and multiple party involvement.
fields:
  - name: state
    type: string
    description: US state where accident occurred
  - name: accident_date
    type: string
    description: Date of the accident
  - name: accident_type
    type: string
    description: Type of accident (parked, moving, multi-vehicle)
  - name: vehicle_value
    type: string
    description: Estimated value of the vehicle
  - name: other_parties
    type: string
    description: Number and description of other parties involved
  - name: insurance_status
    type: string
    description: User's insurance coverage type
  - name: at_fault_insurance
    type: string
    description: At-fault party's insurance status
  - name: policy_limits_issue
    type: boolean
    description: Whether policy limits are a concern
```

### employment_law.yaml

```yaml
domain: employment_law
system_prompt: |
  Extract employment law case details. Focus on wages, hours, classification,
  discrimination, and termination issues.
fields:
  - name: state
    type: string
    description: US state where employed
  - name: employment_type
    type: string
    description: Full-time, part-time, contractor, etc.
  - name: pay_type
    type: string
    description: Salary, hourly, commission, etc.
  - name: hours_worked
    type: string
    description: Typical hours worked per week
  - name: issue_type
    type: string
    description: Main issue (overtime, discrimination, termination, wages)
  - name: has_employment_contract
    type: boolean
    description: Whether there is a written employment contract
  - name: employer_size
    type: string
    description: Approximate size of employer (small business, corporate, etc.)
```

### consumer_legal.yaml

```yaml
domain: consumer_legal
system_prompt: |
  Extract consumer legal case details. Focus on contractor disputes, fraud,
  defective products, and service failures.
fields:
  - name: state
    type: string
    description: US state where transaction occurred
  - name: vendor_name
    type: string
    description: Name or type of contractor/vendor
  - name: service_type
    type: string
    description: Type of service or product purchased
  - name: amount_paid
    type: string
    description: Amount paid or deposit amount
  - name: has_contract
    type: boolean
    description: Whether there is a written contract
  - name: has_receipt
    type: boolean
    description: Whether user has receipt or proof of payment
  - name: communication_type
    type: string
    description: How communication occurred (text, email, phone)
  - name: vendor_status
    type: string
    description: Current status of vendor (vanished, unresponsive, etc.)
```

### contract_law.yaml

```yaml
domain: contract_law
system_prompt: |
  Extract contract law case details. Focus on agreement terms, parties,
  equity arrangements, and breach concerns.
fields:
  - name: state
    type: string
    description: US state governing the contract
  - name: contract_type
    type: string
    description: Type of contract (employment, partnership, service, etc.)
  - name: parties_involved
    type: string
    description: Description of parties to the contract
  - name: equity_terms
    type: string
    description: Equity or ownership terms if applicable
  - name: has_written_contract
    type: boolean
    description: Whether there is a written contract
  - name: contract_status
    type: string
    description: Current status (draft, signed, breached, etc.)
  - name: consideration
    type: string
    description: What was exchanged (money, services, equity)
```

### product_liability.yaml

```yaml
domain: product_liability
system_prompt: |
  Extract product liability case details. Focus on defect type, injuries,
  manufacturer knowledge, and evidence.
fields:
  - name: state
    type: string
    description: US state where incident occurred
  - name: product_type
    type: string
    description: Type of product involved
  - name: defect_type
    type: string
    description: Nature of the defect
  - name: injury_severity
    type: string
    description: Severity and description of injuries
  - name: dealer_manufacturer_contacted
    type: boolean
    description: Whether dealer/manufacturer was notified
  - name: has_evidence
    type: boolean
    description: Whether user has photos, videos, or documentation
  - name: prior_complaints
    type: string
    description: Previous complaints or issues with the product
```

### insurance_claims.yaml

```yaml
domain: insurance_claims
system_prompt: |
  Extract insurance claim dispute details. Focus on claim type, denial
  reasons, appeal status, and policy type.
fields:
  - name: state
    type: string
    description: US state for jurisdiction
  - name: claim_type
    type: string
    description: Type of insurance claim
  - name: policy_type
    type: string
    description: Individual, group, employer-sponsored, etc.
  - name: denial_reason
    type: string
    description: Reason given for claim denial
  - name: appeal_attempts
    type: string
    description: Number and type of appeals filed
  - name: regulatory_contacted
    type: boolean
    description: Whether state insurance commission was contacted
  - name: coverage_details
    type: string
    description: Relevant policy coverage details
```

## Implementation Code

### agent_config.py

```python
from pathlib import Path
from pydantic import BaseModel, Field, create_model
from typing import Any
import yaml

FIELD_TYPE_MAP = {
    "string": str,
    "boolean": bool,
    "integer": int,
    "float": float,
}

class FieldDefinition(BaseModel):
    name: str
    type: str
    description: str

class AgentConfig(BaseModel):
    agent_type: str
    domain: str | None = None
    system_prompt: str
    fields: list[FieldDefinition]

    def build_schema(self) -> type[BaseModel]:
        """Dynamically build Pydantic model from field definitions."""
        field_defs = {}
        for f in self.fields:
            field_type = FIELD_TYPE_MAP.get(f.type, str)
            field_defs[f.name] = (
                field_type | None,
                Field(default=None, description=f.description)
            )
        model_name = f"{self.agent_type.capitalize()}Extraction"
        return create_model(
            model_name,
            __config__={"extra": "forbid"},
            **field_defs
        )

class AgentRegistry:
    def __init__(self, config_dir: str = "config/agents"):
        self.config_dir = Path(config_dir)
        self._agents: dict[str, AgentConfig] = {}
        self._domain_agents: dict[str, AgentConfig] = {}
        self._load_configs()

    def _load_configs(self) -> None:
        # Load base agents
        for agent_file in ["contact.yaml", "classification.yaml"]:
            path = self.config_dir / agent_file
            if path.exists():
                config = self._load_config(path)
                self._agents[config.agent_type] = config

        # Load domain-specific agents
        domains_dir = self.config_dir / "domains"
        if domains_dir.exists():
            for path in domains_dir.glob("*.yaml"):
                config = self._load_config(path)
                if config.domain:
                    self._domain_agents[config.domain] = config

    def _load_config(self, path: Path) -> AgentConfig:
        with open(path) as f:
            data = yaml.safe_load(f)
        return AgentConfig(**data)

    def get_contact_agent(self) -> AgentConfig:
        return self._agents["contact"]

    def get_classification_agent(self) -> AgentConfig:
        return self._agents["classification"]

    def get_domain_agent(self, domain: str) -> AgentConfig | None:
        return self._domain_agents.get(domain)
```

### domain_agent.py

```python
from legal_intake.llm.agent_config import AgentConfig, AgentRegistry
from legal_intake.llm.litellm_facade import LiteLLMFacade

class DomainAgent:
    def __init__(self, config: AgentConfig, llm: LiteLLMFacade):
        self.config = config
        self.llm = llm
        self.schema = config.build_schema()

    async def extract(self, text: str) -> dict[str, Any]:
        """Extract fields using configured schema."""
        client = self.llm._get_client()
        result = await client.chat.completions.create(
            model="default",
            response_model=self.schema,
            messages=[
                {"role": "system", "content": self.config.system_prompt},
                {"role": "user", "content": text},
            ],
            temperature=self.llm.config.temperature,
            max_retries=3,
        )
        return result.model_dump()
```

## Implementation Plan

### Step 1: Create Config Infrastructure

**What:** Build the `AgentConfig` and `AgentRegistry` classes

**Files to create:**
- `src/legal_intake/llm/agent_config.py`

**How to test:**
```python
# tests/test_agent_config.py
def test_agent_config_loads():
    config = AgentConfig(
        agent_type="domain",
        domain="landlord_tenant",
        system_prompt="Extract details...",
        fields=[FieldDefinition(name="state", type="string", description="US state")]
    )
    schema = config.build_schema()
    assert "state" in schema.model_fields

def test_schema_has_fields():
    config = load_yaml("config/agents/domains/landlord_tenant.yaml")
    schema = config.build_schema()
    instance = schema(state="California", deposit_amount="$3000")
    assert instance.state == "California"
```

---

### Step 2: Create YAML Config Files

**What:** Write domain config files for all 8 domains

**Files to create:**
- `config/agents/contact.yaml`
- `config/agents/classification.yaml`
- `config/agents/domains/landlord_tenant.yaml`
- `config/agents/domains/personal_injury.yaml`
- `config/agents/domains/auto_insurance.yaml`
- `config/agents/domains/employment_law.yaml`
- `config/agents/domains/consumer_legal.yaml`
- `config/agents/domains/contract_law.yaml`
- `config/agents/domains/product_liability.yaml`
- `config/agents/domains/insurance_claims.yaml`

**How to test:**
```bash
# Verify all configs load
uv run python -c "
from legal_intake.llm.agent_config import AgentRegistry
registry = AgentRegistry()
assert 'landlord_tenant' in registry._domain_agents
assert 'personal_injury' in registry._domain_agents
print('All domain configs loaded successfully')
"
```

---

### Step 3: Create DomainAgent Class

**What:** Build a specialized agent that uses config + schema

**Files to create:**
- `src/legal_intake/llm/domain_agent.py`

**How to test:**
```python
# tests/test_domain_agent.py
async def test_domain_agent_extraction():
    registry = AgentRegistry()
    config = registry.get_domain_agent("landlord_tenant")
    llm = get_litellm_facade()
    agent = DomainAgent(config, llm)
    result = await agent.extract("I moved out in California, deposit was $2000")
    assert result.get("state") == "California"
    assert result.get("deposit_amount") == "$2000"
```

---

### Step 4: Refactor LiteLLMFacade

**What:** Replace hardcoded prompts/schemas with registry lookup

**Changes to:**
- `src/legal_intake/llm/litellm_facade.py`

**Before:**
```python
if phase == "contact":
    schema = ContactExtraction
    system_msg = "Extract contact information..."
```

**After:**
```python
registry = AgentRegistry()
if phase == "contact":
    config = registry.get_contact_agent()
elif phase == "classification":
    config = registry.get_classification_agent()
else:
    config = registry.get_domain_agent(domain)

schema = config.build_schema()
system_msg = config.system_prompt
```

**How to test:**
```bash
# Run existing tests - should still pass
uv run pytest tests/
```

---

### Step 5: Integration Test

**What:** End-to-end test with domain-specific agents

**How to test:**
```bash
# Run adversarial test with new architecture
uv run python scripts/test_adversarial.py --domain landlord_tenant

# Verify correct schema is used
uv run python -c "
from legal_intake.llm.agent_config import AgentRegistry
r = AgentRegistry()
config = r.get_domain_agent('personal_injury')
schema = config.build_schema()
print(f'Personal injury fields: {list(schema.model_fields.keys())}')
"
```

---

### Step 6: Add Config Validation

**What:** Validate YAML configs on load

**How to test:**
```python
# tests/test_config_validation.py
def test_invalid_config_rejected():
    invalid_yaml = {'domain': 'invalid_domain', 'fields': []}
    with pytest.raises(ValidationError):
        AgentConfig(**invalid_yaml)

def test_required_fields_present():
    config = load_config('landlord_tenant')
    assert 'state' in [f.name for f in config.fields]
```

---

## Summary

| Step | Effort | Risk | Test Method |
|------|--------|------|-------------|
| 1. Config classes | Low | Low | Unit test schema generation |
| 2. YAML files | Medium | Low | Manual verification |
| 3. DomainAgent class | Medium | Medium | Extraction unit test |
| 4. Refactor facade | Medium | High | Existing tests must pass |
| 5. Integration test | Low | Medium | Adversarial script |
| 6. Validation | Low | Low | Config validation tests |
| 7. Remove legacy | Low | Low | Notebook execution |

Each step is reversible and independently testable.

---

## Step 4 Details: Refactor LiteLLMFacade

### What to Remove

1. **VALID_DOMAINS constant** (lines 30-39)
   - Move to `classification.yaml` config

2. **normalize_domain function** (lines 42-60)
   - Move to `agent_config.py` or keep as utility

3. **Schema classes** (lines 63-100)
   - `ContactExtraction`, `IssueExtraction`, `DomainExtraction`
   - Replace with dynamic schema generation from configs

4. **Hardcoded prompts in extract_fields** (lines 269-283)
   ```python
   # REMOVE THIS:
   if phase == "contact":
       schema = ContactExtraction
       system_msg = "Extract contact information..."
   elif phase == "classification":
       schema = IssueExtraction
       domains_str = ", ".join(VALID_DOMAINS)
       system_msg = f"Analyze the user's legal issue..."
   else:
       schema = DomainExtraction
       system_msg = "Extract domain-specific information..."
   ```

5. **classify_review_response prompt** (lines 326-349)
   - Move to `config/agents/review.yaml`

6. **_get_valid_fields_for_phase** (lines 381-410)
   - Replace with config lookup

### Refactored extract_fields

```python
async def extract_fields(
    self,
    text: str,
    fields: list[str],
    phase: str,
    domain: str | None = None,  # NEW: pass domain for domain phase
) -> dict[str, Any]:
    self._call_count += 1
    call_id = self._call_count
    logger.info(f"[LiteLLM #{call_id}] extract_fields for phase={phase}")

    registry = AgentRegistry()
    
    if phase == "contact":
        config = registry.get_contact_agent()
    elif phase == "classification":
        config = registry.get_classification_agent()
    elif phase == "domain":
        if not domain:
            domain = "landlord_tenant"  # fallback
        config = registry.get_domain_agent(domain)
        if not config:
            config = registry.get_domain_agent("landlord_tenant")
    else:
        raise ValueError(f"Unknown phase: {phase}")

    schema = config.build_schema()
    system_msg = config.system_prompt

    try:
        client = self._get_client()
        result = await client.chat.completions.create(
            model="default",
            response_model=schema,
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": text},
            ],
            temperature=self.config.temperature,
            max_retries=3,
        )

        data = result.model_dump()
        if "legal_domain" in data:
            data["legal_domain"] = normalize_domain(data["legal_domain"])

        result_dict = {k: v for k, v in data.items() if v is not None}
        logger.info(f"[LiteLLM #{call_id}] extract_fields success: {list(result_dict.keys())}")
        return result_dict

    except Exception as e:
        logger.error(f"[LiteLLM #{call_id}] extract_fields error: {e}")
        return {}
```

---

## Step 7: Remove Legacy facade.py

### Update Notebooks

**`notebooks/adversarial_conversation.ipynb`:**
```python
# Before:
from legal_intake.llm.facade import LLMFacade

# After:
from legal_intake.llm import get_litellm_facade
llm = get_litellm_facade()
```

**`notebooks/debug_extraction.ipynb`:**
```python
# Before:
from legal_intake.llm.facade import LLMFacade

# After:
from legal_intake.llm import get_litellm_facade
llm = get_litellm_facade()
```

### Delete File

After notebook updates:
```bash
rm src/legal_intake/llm/facade.py
```

### Update __init__.py

Remove `LLMFacade` from exports in `src/legal_intake/llm/__init__.py`:
```python
# Remove this line if present:
from legal_intake.llm.facade import LLMFacade
```

---

## Config Files for Review Phase

### config/agents/review.yaml

```yaml
agent_type: review
system_prompt: |
  Analyze the user's response to a confirmation request.
  The assistant asked "Is this correct?" and showed this data: {data_context}

  Determine:
  1. Is the user confirming the information is correct?
  2. If not, are they providing corrections?
  Extract corrections using EXACTLY these field names: {valid_fields}
  3. Is the response ambiguous and needs clarification?

  IMPORTANT: A response containing correction indicators like "except", "but", "actually",
  "no wait", "oh", or similar qualifiers should be treated as a CORRECTION, not a confirmation.
  Even if the response starts with "yes" or "correct", embedded corrections take precedence.

  Examples:
  - "Yes, that's right, except my name is John not Jon"
  → is_affirmative=False, corrections={{"full_name": "John"}}
  - "Perfect! But the deposit was $1,500 not $3,000"
  → is_affirmative=False, corrections={{"deposit_amount": "$1,500"}}
  - "Yep, that's right—oh, except I go by Casey, not Cassandra"
  → is_affirmative=False, corrections={{"full_name": "Casey"}}
  - "Looks good" (no qualifiers)
  → is_affirmative=True
  - "Yes, that's correct" (no corrections embedded)
  → is_affirmative=True
fields:
  - name: is_affirmative
    type: boolean
    description: True if user confirms
  - name: corrections
    type: object
    description: Fields to correct with new values
  - name: needs_clarification
    type: boolean
    description: True if response is ambiguous
```

Note: Review prompt uses template variables `{data_context}` and `{valid_fields}` that are filled at runtime.
