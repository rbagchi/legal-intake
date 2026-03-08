# Developer Onboarding Guide

Welcome to the Legal Intake project! This guide will help you get up and running.

## Prerequisites

- Python 3.11+
- Node.js 18+ (for Streamlit UI)
- uv (Python package manager)

## Quick Start

```bash
# Clone and setup
git clone https://github.com/your-org/legal_intake.git
cd legal_intake
uv sync

# Setup environment
cp .env.example .env
# Edit .env with your API keys (OpenAI, Groq, NVIDIA, etc.)

# Run the API
uv run uvicorn legal_intake.api.app:create_app --factory --port 8000

# In another terminal, run the UI
uv run streamlit run ui/app.py
```

Open http://localhost:8501 to see the UI.

## Project Structure

```
legal_intake/
├── src/legal_intake/
│   ├── api/           # FastAPI endpoints
│   ├── agents/        # HybridReActAgent and helpers
│   ├── llm/           # LLMFacade and related modules
│   ├── config/       # YAML configs and loaders
│   ├── db/           # SQLAlchemy models and repository
│   ├── state/        # Conversation state definitions
│   ├── simulator/    # User simulators for testing
│   └── pipeline/     # Intake pipeline orchestration
├── tests/            # Unit and integration tests
├── scripts/          # Utility scripts
└── docs/             # Documentation and ADRs
```

## Key Concepts

### Phases
The intake flow moves through phases:
1. **contact** - Collect name, email, phone
2. **classification** - Identify legal domain
3. **domain** - Gather domain-specific info
4. **review** - Confirm collected data
5. **complete** - Done

### Adding a New Domain

1. Create `config/agents/domains/{domain}.yaml`
2. Add domain to `config/domains.yaml`
3. (Optional) Add sample to `scripts/generate_corpus.py`

Example domain config:
```yaml
agent_type: domain
domain: my_domain
fields:
  - name: my_field
    type: string
    question: "What is...?"
    required: true
```

### Configuration

All config lives in YAML:
- `config/agents/contact.yaml` - Contact phase
- `config/agents/classification.yaml` - Classification
- `config/agents/domains/*.yaml` - Domain specifics
- `config/interview_prompts.yaml` - Prompts and empathy

## Running Tests

```bash
# All tests
uv run pytest tests/ -v

# Specific file
uv run pytest tests/test_llm_facade.py -v

# With coverage
uv run pytest tests/ --cov=src/legal_intake
```

## Development Workflow

1. Create a feature branch: `git checkout -b feature/my-feature`
2. Make changes, write tests
3. Run lint: `uv run ruff check src/`
4. Run tests: `uv run pytest tests/`
5. Commit and push
6. Create PR

## Common Tasks

### Run E2E Tests
```bash
uv run python scripts/e2e_user_simulator.py --max-turns 10
```

### Generate Corpus
```bash
uv run python scripts/generate_corpus.py --max-turns 20
```

### Add a New Test

Tests are in `tests/`. Use the DumbLLM for deterministic testing:

```python
from tests.test_utils import DumbLLM

def test_something():
    llm = DumbLLM()
    llm.add_response("input pattern", "expected output")
    # ... test code
```

## API Keys

Get keys from:
- **OpenAI**: https://platform.openai.com/api-keys
- **Groq**: https://console.groq.com/keys
- **NVIDIA**: https://build.nvidia.com/

Add to `.env`:
```
OPENAI_API_KEY=sk-...
GROQ_API_KEY=gsk_...
NVIDIA_API_KEY=nvapi-...
```

## Architecture

See `docs/adr/` for Architecture Decision Records:
- ADR-001: Hybrid ReAct Agent
- ADR-002: YAML Configuration
- ADR-003: LLMFacade
- ADR-004: DumbLLM Testing
- ADR-005: SQLite

## Troubleshooting

**Import errors**: Run `uv sync` to install dependencies

**LLM errors**: Check your API keys in `.env`

**Database errors**: Delete `legal_intake.db` to reset

**Port in use**: Kill existing process: `lsof -i :8000 | xargs kill`

## Getting Help

- Check `docs/api.md` for API reference
- Read `docs/adr/` for architecture decisions
- Review tests in `tests/` for usage examples
