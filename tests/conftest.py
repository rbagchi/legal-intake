"""Pytest configuration for legal intake tests."""

import os

# Force DumbLLM for all tests to avoid real API calls
os.environ["LLM_PROVIDER"] = "dumb"
