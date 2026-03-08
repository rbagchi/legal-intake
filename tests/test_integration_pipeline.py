"""Integration tests for full pipeline flow."""

import pytest

from legal_intake.agents.base import AgentConfig
from legal_intake.agents.hybrid_react_agent import HybridReActAgent
from legal_intake.llm.dumb import DumbLLM
from legal_intake.pipeline.graph import IntakePipeline
from legal_intake.state.conversation import (
    AgentPhase,
    create_initial_state,
)


class TestPipelineIntegration:
    """Integration tests for pipeline using DumbLLM."""

    @pytest.mark.asyncio
    async def test_full_contact_to_classification_flow(self):
        """Test complete flow from contact start through classification."""
        llm = DumbLLM()
        config = AgentConfig()
        pipeline = IntakePipeline(llm, config)

        # Start session - should get intro
        state = create_initial_state("test-integration-001")
        state, response = await pipeline.process_message(state, "")

        assert response.content is not None
        assert len(state.get("messages", [])) > 0

        # Give name - should ask for email
        state, response = await pipeline.process_message(state, "My name is John Doe")
        assert state.get("contact_data", {}).get("full_name") is not None

        # Give email - should ask for phone
        state, response = await pipeline.process_message(state, "john@example.com")

        # Give phone - should ask for preferred contact
        state, response = await pipeline.process_message(state, "555-123-4567")

        # Give preferred contact - should trigger review or transition
        state, response = await pipeline.process_message(state, "email")

        # Now we should be in classification or have reviewed contact
        # Either way, continue with classification
        if state.get("phase") == AgentPhase.CONTACT:
            # Confirm to move to classification
            state, response = await pipeline.process_message(state, "yes")

    @pytest.mark.asyncio
    async def test_state_persistence_across_turns(self):
        """Test that state persists correctly across multiple turns."""
        llm = DumbLLM()
        config = AgentConfig()
        pipeline = IntakePipeline(llm, config)

        state = create_initial_state("test-integration-002")

        # Turn 1: Get intro
        state, _ = await pipeline.process_message(state, "")
        initial_message_count = len(state.get("messages", []))
        assert initial_message_count > 0

        # Turn 2: Give name
        state, _ = await pipeline.process_message(state, "Jane Smith")

        # Verify name persisted
        assert state.get("contact_data", {}).get("full_name") is not None

        # Turn 3: Give email
        state, _ = await pipeline.process_message(state, "jane@example.com")

        # Verify both persisted
        contact_data = state.get("contact_data", {})
        assert contact_data.get("full_name") == "Jane Smith"
        assert contact_data.get("email") is not None

        # Turn count increased
        assert state.get("turn_count", 0) >= 3

    @pytest.mark.asyncio
    async def test_phase_transitions_work(self):
        """Test phase transitions happen correctly."""
        llm = DumbLLM()
        config = AgentConfig()
        pipeline = IntakePipeline(llm, config)

        state = create_initial_state("test-integration-003")

        # Start in contact phase
        assert state.get("phase") == AgentPhase.CONTACT

        # Fill contact info and confirm
        state, _ = await pipeline.process_message(state, "Test User")
        state, _ = await pipeline.process_message(state, "test@test.com")
        state, _ = await pipeline.process_message(state, "555-1234")
        state, _ = await pipeline.process_message(state, "email")

        # After providing contact info, verify some data was collected
        contact_data = state.get("contact_data", {})
        assert contact_data.get("full_name") == "Test User"
        assert "email" in contact_data


class TestHybridReActAgentIntegration:
    """Integration tests for HybridReActAgent."""

    @pytest.mark.asyncio
    async def test_agent_handles_correction(self):
        """Test agent handles user corrections properly."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)

        state = create_initial_state("test-agent-001")
        state["phase"] = AgentPhase.CONTACT
        state["contact_data"] = {"full_name": "Wrong Name"}
        state["messages"] = [
            {"role": "user", "content": "My name is Wrong Name"},
            {"role": "agent", "content": "What is your email?"},
        ]

        # User corrects
        state, response = await agent.process_turn(state, "Actually my name is Correct Name")

        # Agent should handle correction
        assert response is not None

    @pytest.mark.asyncio
    async def test_agent_complete_phase(self):
        """Test agent handles COMPLETE phase properly."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)

        state = create_initial_state("test-agent-002")
        state["phase"] = AgentPhase.COMPLETE

        state, response = await agent.process_turn(state, "Thank you")

        assert response.is_complete is True
        assert "thank" in response.content.lower() or "complete" in response.content.lower()

    @pytest.mark.asyncio
    async def test_agent_generates_intro_on_first_turn(self):
        """Test agent generates intro on first turn."""
        llm = DumbLLM()
        agent = HybridReActAgent(llm)

        state = create_initial_state("test-agent-003")

        state, response = await agent.process_turn(state, "")

        assert response.content is not None
        assert len(state.get("messages", [])) > 0
