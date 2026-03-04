"""Pytest configuration for integration tests."""

import warnings


def pytest_configure(config):
    """Configure pytest to suppress specific warnings."""
    # Suppress LiteLLM async logging warnings
    warnings.filterwarnings(
        "ignore", message="coroutine.*was never awaited", category=RuntimeWarning
    )
