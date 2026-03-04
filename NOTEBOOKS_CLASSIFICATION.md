# Notebook Classification

## Relevant Demos (Should be maintained)
1. **01_schemas_demo.ipynb** - Schema fundamentals ✓
2. **02_state_demo.ipynb** - State management ✓  
3. **03_tools_demo.ipynb** - Agent tools ✓
4. **04_dumb_flow_demo.ipynb** - Pipeline basics ✓
5. **05_agents_demo.ipynb** - ReACT agent ✓
6. **06_pipeline_demo.ipynb** - LangGraph pipeline ✓
7. **07_database_demo.ipynb** - Database layer ✓
8. **08_llm_demo.ipynb** - LLM facade (needs update to LiteLLM) ⚠️
9. **09_api_demo.ipynb** - API layer ✓
10. **10_llama_user_demo.ipynb** - User simulator ✓

## Integration Demos (May need API keys)
11. **11_final_demo.ipynb** - Full integration (uses LLMFacade, needs update) ⚠️
12. **12_natural_conversation_demo.ipynb** - Natural conversation (uses LLMFacade, needs update) ⚠️

## Testing/Debug Notebooks (Ad-hoc, can be archived)
13. **adversarial_conversation.ipynb** - Adversarial testing (can be moved to scripts)
14. **debug_extraction.ipynb** - Debug extraction (can be moved to scripts)
15. **generate_all_conversations.ipynb** - Batch generation (can be script)

## Recommended Actions:
1. Update notebooks 8, 11, 12 to use `get_litellm_facade()` instead of `LLMFacade`
2. Convert testing notebooks (13-15) to Python scripts
3. Add papermill tests for core demos (1-10) in CI
