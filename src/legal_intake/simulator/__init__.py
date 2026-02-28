"""User simulators for deterministic and realistic testing."""

from legal_intake.simulator.dumb_user import (
    DEFAULT_USER,
    DumbUser,
    ScriptedUser,
    UserProfile,
)
from legal_intake.simulator.llama_user import (
    DEFAULT_PROFILE,
    LlamaUser,
    PersonalityType,
    UserProfileData,
    create_llama_user,
)

__all__ = [
    "DumbUser",
    "ScriptedUser",
    "UserProfile",
    "DEFAULT_USER",
    "LlamaUser",
    "PersonalityType",
    "UserProfileData",
    "DEFAULT_PROFILE",
    "create_llama_user",
]
