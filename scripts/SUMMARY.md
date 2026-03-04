# Scripts Directory Summary

This directory contains Python scripts for testing, debugging, and maintaining the legal intake agent.

## Active Scripts (All Recently Updated)

### Testing & Evaluation

| Script | Lines | Purpose | Provider | Model | Args |
|--------|-------|---------|----------|-------|------|
| `test_adversarial_comprehensive.py` | 541 | Comprehensive adversarial testing with metrics, scoring, and reports | ✅ `--provider` (groq/nvidia) | ✅ `--model` | `--personalities`, `--max-turns` |
| `test_adversarial.py` | 169 | Quick adversarial test for rate limiting | ❌ Hardcoded `"groq"` | ❌ Hardcoded `"moonshotai/kimi-k2-instruct-0905"` | `--max-turns` |
| `test_domain_only.py` | 142 | Test domain phase with pre-filled contact/classification data | ❌ Hardcoded `"groq"` | ❌ Hardcoded `"moonshotai/kimi-k2-instruct-0905"` | None |

### Debugging & Diagnostics

| Script | Lines | Purpose | Provider | Model | Args |
|--------|-------|---------|----------|-------|------|
| `diagnose_domain_extraction.py` | 237 | Debug domain extraction (specifically has_written_lease, has_photos) | ❌ Hardcoded `"groq"` | ❌ Hardcoded `"moonshotai/kimi-k2-instruct-0905"` | None |
| `diagnose_extraction.py` | 172 | Diagnostic for LLM extraction issues in classification/domain phases | ✅ `--provider` (groq/nvidia/openai) | ✅ `--model` | `--prompt`, `--schema` |
| `trace_classification.py` | 106 | Trace classification phase through full agent flow | ❌ Hardcoded `"groq"` | ❌ Hardcoded `"moonshotai/kimi-k2-instruct-0905"` | None |

### Utility & Maintenance

| Script | Lines | Purpose | Dependencies |
|--------|-------|---------|--------------|
| `run_notebook.py` | 101 | Run Jupyter notebooks with timestamped output | ✅ `--notebook`, `--output-dir` |
| `hygiene.py` | 84 | Run code quality checks (pytest, ruff, black, ty, radon) | None |

## Provider/Model Configuration

### Environment Variables
- `LLM_PROVIDER` (default: `"nvidia"` in `.env`)
- `GROQ_API_KEY` (required for Groq provider)
- `NVIDIA_API_KEY` (required for NVIDIA provider)

### Current Status
- **Only 2 scripts** (`test_adversarial_comprehensive.py`, `diagnose_extraction.py`) accept provider/model arguments
- **5 scripts** hardcode Groq provider and need updates
- **All scripts** currently use `"moonshotai/kimi-k2-instruct-0905"` model

## Usage Examples

### Test with NVIDIA (default from `.env`)
```bash
python scripts/test_adversarial_comprehensive.py --provider nvidia --model moonshotai/kimi-k2-instruct
```

### Test with Groq
```bash
python scripts/test_adversarial_comprehensive.py --provider groq --model moonshotai/kimi-k2-instruct-0905
```

### Debug domain extraction
```bash
python scripts/diagnose_domain_extraction.py
# Needs update: currently hardcoded to Groq
```

### Run code quality checks
```bash
python scripts/hygiene.py
```

## Common Imports
```python
from legal_intake.llm.base import LLMConfig
from legal_intake.llm.litellm_facade import get_litellm_facade
from legal_intake.pipeline.graph import IntakePipeline
from legal_intake.simulator.llama_user import LlamaUser, PersonalityType, UserProfileData
from legal_intake.state.conversation import AgentPhase, calculate_completion_percent, create_initial_state
```

## Update Priority
1. **High**: Add provider/model arguments to scripts that hardcode Groq
2. **Medium**: Standardize argument parsing across all scripts  
3. **Low**: Extract common patterns to utility functions

## Notes
- All scripts are actively maintained (last modified Feb 27 - Mar 3, 2026)
- No scripts appear deprecated or obsolete
- The adversarial testing suite (`test_adversarial_*.py`) is the most comprehensive
- Debug scripts (`diagnose_*.py`, `trace_*.py`) are essential for troubleshooting extraction issues