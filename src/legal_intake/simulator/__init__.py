"""User simulators for deterministic testing."""

from legal_intake.simulator.dumb_user import (
    DEFAULT_USER,
    DumbUser,
    ScriptedUser,
    UserProfile,
)

__all__ = [
    "DumbUser",
    "ScriptedUser",
    "UserProfile",
    "DEFAULT_USER",
]
