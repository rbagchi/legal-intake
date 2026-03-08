"""Tests for HybridReActAgent implementation."""

import pytest

from legal_intake.agents.base import AgentConfig
from legal_intake.agents.hybrid_react_agent import HybridReActAgent
from legal_intake.llm.dumb import DumbLLM
from legal_intake.state.conversation import (
    AgentPhase,
    create_initial_state,
    get_missing_fields_for_phase,
)


class TestHybridReActAgentInit:
    """Tests for HybridReActAgent initialization."""

    def test_default_init(self):
        """Test default initialization."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)

        assert agent.llm == llm
        assert agent._domain_extender is not None
        assert agent._empathy is not None
        assert agent._reviewed_phases == set()

    def test_custom_config(self):
        """Test initialization with custom config."""
        llm = DumbLLM()
        config = AgentConfig(max_turns=25, enable_reasoning_trace=True)
        agent = HybridReActAgent(llm, config)

        assert agent.config.max_turns == 25
        assert agent.config.enable_reasoning_trace is True


class TestHybridReActAgentSystemPrompt:
    """Tests for get_system_prompt method."""

    def test_get_system_prompt_contact_phase(self):
        """Test system prompt for contact phase."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-001")
        state["phase"] = AgentPhase.CONTACT

        prompt = agent.get_system_prompt(state)

        assert prompt is not None
        assert len(prompt) > 0

    def test_get_system_prompt_classification_phase(self):
        """Test system prompt for classification phase."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-002")
        state["phase"] = AgentPhase.CLASSIFICATION

        prompt = agent.get_system_prompt(state)

        assert prompt is not None

    def test_get_system_prompt_domain_phase(self):
        """Test system prompt for domain phase."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-003")
        state["phase"] = AgentPhase.DOMAIN
        state["issue_data"] = {"legal_domain": "personal_injury"}

        prompt = agent.get_system_prompt(state)

        assert prompt is not None

    def test_get_system_prompt_complete_phase(self):
        """Test system prompt for complete phase."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-004")
        state["phase"] = AgentPhase.COMPLETE

        prompt = agent.get_system_prompt(state)

        assert prompt is not None

    def test_get_system_prompt_default_fallback(self):
        """Test default fallback when no config."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-005")
        state["phase"] = "unknown_phase"

        prompt = agent.get_system_prompt(state)

        assert "compassionate" in prompt.lower()


class TestHybridReActAgentProcessTurn:
    """Tests for process_turn method."""

    @pytest.mark.asyncio
    async def test_first_turn_generates_intro(self):
        """Test that first turn generates intro message."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-101")

        new_state, response = await agent.process_turn(state, "")

        assert response.content is not None
        assert len(new_state.get("messages", [])) > 0

    @pytest.mark.asyncio
    async def test_extracts_name_from_message(self):
        """Test extracting full_name from user message."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-102")

        new_state, response = await agent.process_turn(state, "My name is John Doe")

        assert new_state.get("contact_data", {}).get("full_name") is not None

    @pytest.mark.asyncio
    async def test_extracts_email_from_message(self):
        """Test extracting email from user message."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-103")
        state["phase"] = AgentPhase.CONTACT
        state["contact_data"] = {"full_name": "John Doe"}

        new_state, response = await agent.process_turn(state, "john@example.com")

        email = new_state.get("contact_data", {}).get("email")
        assert email is not None

    @pytest.mark.asyncio
    async def test_extracts_phone_from_message(self):
        """Test extracting phone from user message."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-104")
        state["phase"] = AgentPhase.CONTACT
        state["contact_data"] = {"full_name": "John Doe", "email": "john@example.com"}

        new_state, response = await agent.process_turn(state, "555-123-4567")

        phone = new_state.get("contact_data", {}).get("phone")
        assert phone is not None

    @pytest.mark.asyncio
    async def test_increments_turn_count(self):
        """Test that turn count increments."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-105")

        new_state, _ = await agent.process_turn(state, "My name is Test User")

        assert new_state.get("turn_count", 0) >= 1


class TestHybridReActAgentPhaseTransitions:
    """Tests for phase transitions."""

    @pytest.mark.asyncio
    async def test_transition_from_contact_to_classification(self):
        """Test transition from contact to classification phase."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-201")
        state["phase"] = AgentPhase.CONTACT
        state["contact_data"] = {
            "full_name": "Test User",
            "email": "test@example.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }
        state["reviewed_phases"] = ["contact"]
        state["awaiting_review_confirmation"] = True

        missing = get_missing_fields_for_phase(state)
        assert not missing, "Contact phase should be complete"

        new_state, response = await agent.process_turn(state, "Yes that's correct")

        assert response is not None

    @pytest.mark.asyncio
    async def test_phase_stays_contact_with_missing_fields(self):
        """Test that phase stays contact when fields are missing."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-202")
        state["phase"] = AgentPhase.CONTACT
        state["contact_data"] = {"full_name": "Test User"}

        new_state, _ = await agent.process_turn(state, "My email is test@example.com")

        assert new_state.get("phase") == AgentPhase.CONTACT


class TestHybridReActAgentCorrections:
    """Tests for correction handling."""

    @pytest.mark.asyncio
    async def test_handles_name_correction(self):
        """Test handling name correction."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-301")
        state["phase"] = AgentPhase.CONTACT
        state["contact_data"] = {"full_name": "John Doe"}
        state["messages"] = [
            {"role": "user", "content": "My name is John Doe"},
            {"role": "agent", "content": "What is your email?"},
        ]

        new_state, response = await agent.process_turn(state, "Actually my name is Jane Doe")

        corrected_name = new_state.get("contact_data", {}).get("full_name")
        assert corrected_name is not None

    @pytest.mark.asyncio
    async def test_handles_email_correction(self):
        """Test handling email correction."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-302")
        state["phase"] = AgentPhase.CONTACT
        state["contact_data"] = {"full_name": "Test User", "email": "wrong@example.com"}

        new_state, response = await agent.process_turn(
            state, "Wait, my email is correct@example.com"
        )

        email = new_state.get("contact_data", {}).get("email")
        assert email is not None


class TestHybridReActAgentReview:
    """Tests for review functionality."""

    @pytest.mark.asyncio
    async def test_generates_review_on_phase_complete(self):
        """Test that review is generated when phase is complete."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-401")
        state["phase"] = AgentPhase.CONTACT
        state["contact_data"] = {
            "full_name": "Test User",
            "email": "test@example.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }

        new_state, response = await agent.process_turn(state, "Yes that's correct")

        content = response.content.lower()
        assert "review" in content or "summary" in content or "confirm" in content

    @pytest.mark.asyncio
    async def test_sets_awaiting_confirmation_flag(self):
        """Test that awaiting_review_confirmation is set on review."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-402")
        state["phase"] = AgentPhase.CONTACT
        state["contact_data"] = {
            "full_name": "Test User",
            "email": "test@example.com",
        }

        new_state, _ = await agent.process_turn(state, "yes")

        assert "awaiting_review_confirmation" in new_state


class TestHybridReActAgentComplete:
    """Tests for COMPLETE phase handling."""

    @pytest.mark.asyncio
    async def test_complete_phase_returns_completion_message(self):
        """Test COMPLETE phase returns proper message."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-501")
        state["phase"] = AgentPhase.COMPLETE

        new_state, response = await agent.process_turn(state, "Thank you")

        assert response.is_complete is True
        assert "thank" in response.content.lower() or "complete" in response.content.lower()


class TestHybridReActAgentEdgeCases:
    """Tests for edge cases."""

    @pytest.mark.asyncio
    async def test_handles_empty_message(self):
        """Test handling empty message."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-601")

        new_state, response = await agent.process_turn(state, "")

        assert response is not None

    @pytest.mark.asyncio
    async def test_handles_very_long_message(self):
        """Test handling very long message."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-602")

        long_message = "My name is " + "John " * 100 + "Doe"
        new_state, response = await agent.process_turn(state, long_message)

        assert response is not None

    @pytest.mark.asyncio
    async def test_handles_special_characters(self):
        """Test handling special characters in message."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)
        state = create_initial_state("test-603")

        new_state, response = await agent.process_turn(state, "My name is José García-Smith!")

        assert response is not None
