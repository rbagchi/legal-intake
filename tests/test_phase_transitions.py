"""Tests for contextual phase transitions in ReActInterviewAgent."""

import pytest

from legal_intake.agents.react_agent import ReActInterviewAgent
from legal_intake.llm.dumb import DumbLLM
from legal_intake.state.conversation import (
    AgentPhase,
    create_initial_state,
)


class TestContextualPhaseTransitions:
    """Tests for contextual phase introduction messages."""

    @pytest.mark.asyncio
    async def test_contact_phase_has_warm_intro(self):
        """Contact phase should have a warm greeting and explain the process."""
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-001")

        # First turn - should generate contextual intro
        new_state, response = await agent.process_turn(state, "")

        # Check that intro contains greeting and explanation
        content = response.content.lower()
        assert "hi" in content or "hello" in content or "thank you" in content
        assert "contact" in content or "information" in content
        assert "name" in content

    @pytest.mark.asyncio
    async def test_classification_phase_acknowledges_contact(self):
        """Classification phase should acknowledge contact info was collected."""
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-002")

        # Pre-populate contact data
        state["contact_data"] = {
            "full_name": "Jordan Smith",
            "email": "jordan@test.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }
        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact"]
        state["phase"] = AgentPhase.CLASSIFICATION

        # First turn in classification phase
        new_state, response = await agent.process_turn(state, "")

        # Should acknowledge contact collection
        content = response.content.lower()
        assert "thank" in content or "have" in content
        assert "contact" in content or "information" in content
        # Should pivot to issue
        assert "issue" in content or "describe" in content or "happened" in content

    @pytest.mark.asyncio
    async def test_domain_phase_acknowledges_classification(self):
        """Domain phase should acknowledge classification and state what it needs."""
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-003")

        # Pre-populate contact and classification data
        state["contact_data"] = {
            "full_name": "Jordan Smith",
            "email": "jordan@test.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }
        state["issue_data"] = {
            "issue_summary": "Landlord won't return security deposit",
            "legal_domain": "landlord_tenant",
            "domain_confirmed": True,
        }
        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact", "classification"]
        state["phase"] = AgentPhase.DOMAIN

        # First turn in domain phase
        new_state, response = await agent.process_turn(state, "")

        # Should acknowledge classification
        content = response.content.lower()
        assert "landlord" in content or "tenant" in content or "understand" in content
        # Should state what it needs
        assert "details" in content or "information" in content or "state" in content

    @pytest.mark.asyncio
    async def test_intro_only_on_first_turn_of_phase(self):
        """Contextual intro should only happen on first turn of a phase."""
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-004")

        # First turn - should get intro
        state, response1 = await agent.process_turn(state, "")
        intro_content = response1.content

        # Second turn with user message - should NOT get intro again
        state, response2 = await agent.process_turn(state, "My name is Jordan Smith")

        # Response should be different from intro (should process the name)
        assert response2.content != intro_content
        assert "full_name" in state["contact_data"]
        assert state["contact_data"]["full_name"] == "Jordan Smith"

    @pytest.mark.asyncio
    async def test_phase_transition_detection(self):
        """Agent should detect when transitioning to a new phase."""
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-005")

        # Complete contact phase
        state["contact_data"] = {
            "full_name": "Jordan",
            "email": "j@j.com",
            "phone": "1234567890",
            "preferred_contact": "email",
        }
        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact"]

        # Process turn to trigger transition
        state, response = await agent.process_turn(state, "")

        # Should have transitioned to classification
        assert state["phase"] == AgentPhase.CLASSIFICATION

    @pytest.mark.asyncio
    async def test_intro_uses_user_name(self):
        """Classification phase intro should use the user's name."""
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-006")

        # Pre-populate with name
        state["contact_data"] = {
            "full_name": "Alex Johnson",
            "email": "alex@test.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }
        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact"]
        state["phase"] = AgentPhase.CLASSIFICATION

        state, response = await agent.process_turn(state, "")

        # Should use first name
        content = response.content
        assert "Alex" in content or "alex" in content.lower()

    @pytest.mark.asyncio
    async def test_domain_intro_adapts_to_domain_type(self):
        """Domain phase intro should adapt based on legal domain."""
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)

        # Test with personal injury
        state_pi = create_initial_state("test-007-pi")
        state_pi["contact_data"] = {
            "full_name": "Jordan",
            "email": "j@j.com",
            "phone": "1234567890",
            "preferred_contact": "email",
        }
        state_pi["issue_data"] = {
            "issue_summary": "Car accident injuries",
            "legal_domain": "personal_injury",
            "domain_confirmed": True,
        }
        state_pi["missing_fields"] = []
        state_pi["reviewed_phases"] = ["contact", "classification"]
        state_pi["phase"] = AgentPhase.DOMAIN

        state_pi, response_pi = await agent.process_turn(state_pi, "")

        # Test with landlord tenant
        state_lt = create_initial_state("test-007-lt")
        state_lt["contact_data"] = {
            "full_name": "Jordan",
            "email": "j@j.com",
            "phone": "1234567890",
            "preferred_contact": "email",
        }
        state_lt["issue_data"] = {
            "issue_summary": "Deposit not returned",
            "legal_domain": "landlord_tenant",
            "domain_confirmed": True,
        }
        state_lt["missing_fields"] = []
        state_lt["reviewed_phases"] = ["contact", "classification"]
        state_lt["phase"] = AgentPhase.DOMAIN

        state_lt, response_lt = await agent.process_turn(state_lt, "")

        # Both should have domain-specific language
        pi_content = response_pi.content.lower()
        lt_content = response_lt.content.lower()

        assert "injury" in pi_content or "injuries" in pi_content
        assert "landlord" in lt_content or "tenant" in lt_content or "home" in lt_content


class TestPhaseTransitionStatePersistence:
    """Tests to ensure phase transition state is properly tracked."""

    @pytest.mark.asyncio
    async def test_last_processed_phase_tracked_in_state(self):
        """The _last_processed_phase should be trackable across turns."""
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-008")

        # First turn
        state, _ = await agent.process_turn(state, "")

        # Agent should have tracked the phase
        assert agent._last_processed_phase == AgentPhase.CONTACT

        # Second turn with user input
        state, _ = await agent.process_turn(state, "My name is Jordan")

        # Should still be in contact phase
        assert agent._last_processed_phase == AgentPhase.CONTACT

    @pytest.mark.asyncio
    async def test_no_intro_after_processing_user_input(self):
        """After processing user input, should not generate intro on next turn."""
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-009")

        # Turn 1: Get intro
        state, intro_response = await agent.process_turn(state, "")

        # Turn 2: User provides name
        state, response2 = await agent.process_turn(state, "I'm Jordan Smith")
        assert "full_name" in state["contact_data"]

        # Turn 3: Agent asks next question (should NOT be intro)
        state, response3 = await agent.process_turn(state, "")
        assert "email" in response3.content.lower() or "reach" in response3.content.lower()
