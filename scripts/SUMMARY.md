# Scripts Directory Summary

This directory contains Python scripts for testing, debugging, and maintaining the legal intake agent.

## E2E Test Script

### test_e2e_full.py

Full end-to-end test that validates the complete conversation flow via both API and UI.

**Features:**
- Runs conversation through API (11 turns)
- Records UI interaction with Playwright
- Extracts conversation transcript from UI
- Converts video to MP4

**Usage:**
```bash
# Start API server
uvicorn legal_intake.api.app:get_app --host 127.0.0.1 --port 8000 &

# Start Streamlit UI
streamlit run ui/app.py --server.port 8501 &

# Run E2E test
python test_e2e_full.py
```

**Output Files (in `/Volumes/video/tmp/playwright/`):**
- `{timestamp}_api_transcript.json` - API conversation transcript
- `{timestamp}_ui_transcript.json` - UI conversation transcript  
- `{timestamp}.mp4` - Video recording of UI

**Test Flow:**
1. Contact phase: name, email, phone, single-word "email" response
2. Classification phase: describe issue
3. Domain phase: state
4. Review phase: confirm
5. Complete

## Testing & Evaluation

| Script | Lines | Purpose |
|--------|-------|---------|
| `test_adversarial_comprehensive.py` | 541 | Comprehensive adversarial testing with metrics |
| `test_adversarial.py` | 169 | Quick adversarial test for rate limiting |

## Debugging & Diagnostics

| Script | Purpose |
|--------|---------|
| `diagnose_domain_extraction.py` | Debug domain extraction issues |
| `diagnose_extraction.py` | Diagnostic for LLM extraction issues |
| `trace_classification.py` | Trace classification phase |

## Common Imports
```python
from legal_intake.llm.base import LLMConfig
from legal_intake.llm.litellm_facade import get_litellm_facade
from legal_intake.pipeline.graph import IntakePipeline
from legal_intake.simulator.llama_user import LlamaUser, PersonalityType, UserProfileData
from legal_intake.state.conversation import AgentPhase, calculate_completion_percent, create_initial_state
```
