"""Tests for LlamaUser simulator.

Note: Most tests require a Groq API key and are marked with @pytest.mark.skipif.
"""

import pytest

from legal_intake.simulator.llama_user import (
    DEFAULT_PROFILE,
    LlamaUser,
    PersonalityType,
    UserProfileData,
    create_llama_user,
)


class TestPersonalityType:
    """Tests for PersonalityType enum."""

    def test_all_personalities_exist(self) -> None:
        """All expected personalities are defined."""
        expected = {"informed", "confused", "suspicious", "rambling", "hostile"}
        actual = {p.value for p in PersonalityType}
        assert actual == expected

    def test_personality_values_match_names(self) -> None:
        """Personality values match their names (lowercase)."""
        assert PersonalityType.INFORMED.value == "informed"
        assert PersonalityType.CONFUSED.value == "confused"
        assert PersonalityType.SUSPICIOUS.value == "suspicious"
        assert PersonalityType.RAMBLING.value == "rambling"
        assert PersonalityType.HOSTILE.value == "hostile"


class TestUserProfileData:
    """Tests for UserProfileData."""

    def test_default_values(self) -> None:
        """Default profile has expected values."""
        profile = UserProfileData()
        assert profile.name == "Alex Johnson"
        assert profile.email == "alex.johnson@email.com"
        assert profile.phone == "555-234-5678"
        assert profile.preferred_contact == "email"
        assert "plumbing" in profile.issue_summary.lower()

    def test_custom_values(self) -> None:
        """Custom values are stored correctly."""
        profile = UserProfileData(
            name="Test User",
            email="test@test.com",
            phone="555-0000",
            preferred_contact="phone",
            issue_summary="Test issue",
            domain_answers={"state": "NY"},
        )
        assert profile.name == "Test User"
        assert profile.email == "test@test.com"
        assert profile.phone == "555-0000"
        assert profile.preferred_contact == "phone"
        assert profile.issue_summary == "Test issue"
        assert profile.domain_answers == {"state": "NY"}

    def test_to_context_string(self) -> None:
        """Context string includes all profile data."""
        profile = UserProfileData(
            name="Jane Doe",
            email="jane@example.com",
            phone="555-1234",
            preferred_contact="email",
            issue_summary="Eviction case",
            domain_answers={"state": "California", "deposit": "2000"},
        )
        context = profile.to_context_string()
        assert "Jane Doe" in context
        assert "jane@example.com" in context
        assert "555-1234" in context
        assert "Eviction case" in context
        assert "California" in context

    def test_default_profile_constant(self) -> None:
        """DEFAULT_PROFILE is properly initialized."""
        assert DEFAULT_PROFILE.name == "Alex Johnson"
        assert DEFAULT_PROFILE.email == "alex.johnson@email.com"


class TestLlamaUserInit:
    """Tests for LlamaUser initialization."""

    def test_default_initialization(self) -> None:
        """Default LlamaUser has expected values."""
        user = LlamaUser()
        assert user.personality == PersonalityType.INFORMED
        assert user.profile == DEFAULT_PROFILE
        assert user.provider == "groq"
        assert user.model == "meta-llama/llama-4-scout-17b-16e-instruct"
        assert user.turn_count == 0
        assert user.conversation_history == []

    def test_custom_personality(self) -> None:
        """Custom personality is set correctly."""
        user = LlamaUser(personality=PersonalityType.HOSTILE)
        assert user.personality == PersonalityType.HOSTILE

    def test_custom_profile(self) -> None:
        """Custom profile is used."""
        profile = UserProfileData(name="Custom Name")
        user = LlamaUser(profile=profile)
        assert user.profile.name == "Custom Name"

    def test_custom_model(self) -> None:
        """Custom model can be set."""
        user = LlamaUser(model="llama-3.1-70b-versatile")
        assert user.model == "llama-3.1-70b-versatile"

    def test_reset_clears_state(self) -> None:
        """Reset clears conversation state."""
        user = LlamaUser()
        user.turn_count = 5
        user.conversation_history = [{"role": "user", "content": "test"}]
        user.reset()
        assert user.turn_count == 0
        assert user.conversation_history == []

    def test_get_conversation_log_returns_copy(self) -> None:
        """get_conversation_log returns a copy."""
        user = LlamaUser()
        user.conversation_history = [{"role": "user", "content": "test"}]
        log = user.get_conversation_log()
        log.append({"role": "assistant", "content": "added"})
        assert len(user.conversation_history) == 1


class TestLlamaUserAPIMethods:
    """Tests for LlamaUser methods that require API."""

    @pytest.mark.skipif(
        True,
        reason="Requires Groq API key - set GROQ_API_KEY to run",
    )
    async def test_start_conversation(self) -> None:
        """start_conversation returns a message."""
        user = LlamaUser(personality=PersonalityType.INFORMED)
        message = await user.start_conversation()
        assert isinstance(message, str)
        assert len(message) > 0
        assert user.turn_count == 1
        assert len(user.conversation_history) == 1
        user.close()

    @pytest.mark.skipif(
        True,
        reason="Requires Groq API key - set GROQ_API_KEY to run",
    )
    async def test_respond_updates_history(self) -> None:
        """respond updates conversation history."""
        user = LlamaUser(personality=PersonalityType.INFORMED)
        await user.start_conversation()
        response = await user.respond("What is your name?")
        assert isinstance(response, str)
        assert len(response) > 0
        assert user.turn_count == 2
        assert len(user.conversation_history) == 3
        user.close()

    @pytest.mark.skipif(
        True,
        reason="Requires Groq API key - set GROQ_API_KEY to run",
    )
    async def test_different_personalities_respond_differently(self) -> None:
        """Different personalities produce different response styles."""
        responses = {}
        for personality in PersonalityType:
            user = LlamaUser(personality=personality)
            response = await user.respond("Can you tell me your name?")
            responses[personality.value] = response
            user.close()
        assert len(set(responses.values())) >= 2


class TestCreateLlamaUser:
    """Tests for create_llama_user factory."""

    async def test_factory_creates_user(self) -> None:
        """Factory creates a LlamaUser."""
        user = await create_llama_user()
        assert isinstance(user, LlamaUser)
        assert user.personality == PersonalityType.INFORMED

    async def test_factory_with_custom_params(self) -> None:
        """Factory accepts custom parameters."""
        profile = UserProfileData(name="Factory Test")
        user = await create_llama_user(
            personality=PersonalityType.HOSTILE,
            profile=profile,
        )
        assert user.personality == PersonalityType.HOSTILE
        assert user.profile.name == "Factory Test"
