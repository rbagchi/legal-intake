"""Tests for LangGraph pipeline."""

import pytest

from legal_intake.agents.base import AgentConfig
from legal_intake.llm.dumb import DumbLLM
from legal_intake.pipeline import IntakePipeline, create_intake_pipeline, run_intake
from legal_intake.state.conversation import (
    AgentPhase,
    create_initial_state,
)


class TestCreateIntakePipeline:
    """Tests for pipeline creation."""

    def test_create_pipeline_returns_graph(self):
        llm = DumbLLM()
        graph = create_intake_pipeline(llm)

        assert graph is not None

    def test_create_pipeline_with_config(self):
        llm = DumbLLM()
        config = AgentConfig(max_turns=25, enable_reasoning_trace=True)
        graph = create_intake_pipeline(llm, config)

        assert graph is not None

    def test_pipeline_has_expected_nodes(self):
        llm = DumbLLM()
        graph = create_intake_pipeline(llm)

        node_names = list(graph.nodes.keys())
        assert "contact" in node_names
        assert "classification" in node_names
        assert "domain" in node_names
        assert "review" in node_names
        assert "complete" in node_names


class TestIntakePipeline:
    """Tests for IntakePipeline class."""

    def test_init_with_llm(self):
        llm = DumbLLM()
        pipeline = IntakePipeline(llm)

        assert pipeline.llm == llm
        assert pipeline.agent is not None
        assert pipeline.graph is not None

    def test_init_with_config(self):
        llm = DumbLLM()
        config = AgentConfig(max_turns=30)
        pipeline = IntakePipeline(llm, config)

        assert pipeline.config.max_turns == 30

    @pytest.mark.asyncio
    async def test_process_message_returns_state_and_response(self):
        llm = DumbLLM()
        pipeline = IntakePipeline(llm)
        state = create_initial_state("test-001")

        new_state, response = await pipeline.process_message(state, "My name is John")

        assert new_state is not None
        assert response is not None
        assert response.content is not None

    @pytest.mark.asyncio
    async def test_process_message_extracts_fields(self):
        llm = DumbLLM()
        pipeline = IntakePipeline(llm)
        state = create_initial_state("test-002")

        new_state, _ = await pipeline.process_message(state, "My name is Jane Smith")

        assert "full_name" in new_state["contact_data"]
        assert new_state["contact_data"]["full_name"] == "Jane Smith"

    @pytest.mark.asyncio
    async def test_process_message_updates_turn_count(self):
        llm = DumbLLM()
        pipeline = IntakePipeline(llm)
        state = create_initial_state("test-003")

        new_state, _ = await pipeline.process_message(state, "Hello")
        assert new_state["turn_count"] == 1

    @pytest.mark.asyncio
    async def test_run_to_completion_processes_all_messages(self):
        llm = DumbLLM()
        pipeline = IntakePipeline(llm)
        state = create_initial_state("complete-001")

        messages = [
            "My name is Test User",
            "My email is test@example.com",
            "My phone is 555-123-4567",
            "I prefer email contact",
        ]

        final_state = await pipeline.run_to_completion(state, messages)

        assert "full_name" in final_state["contact_data"]
        assert "email" in final_state["contact_data"]
        assert "phone" in final_state["contact_data"]
        assert "preferred_contact" in final_state["contact_data"]

    def test_get_state_summary(self):
        llm = DumbLLM()
        pipeline = IntakePipeline(llm)
        state = create_initial_state("summary-001")

        summary = pipeline.get_state_summary(state)

        assert summary["phase"] == "contact"
        assert summary["completion_percent"] >= 0
        assert len(summary["missing_fields"]) == 4

    def test_get_state_summary_with_data(self):
        llm = DumbLLM()
        pipeline = IntakePipeline(llm)
        state = create_initial_state("summary-002")
        state["contact_data"] = {
            "full_name": "Test",
            "email": "test@test.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }

        summary = pipeline.get_state_summary(state)

        assert len(summary["missing_fields"]) == 0


class TestRunIntake:
    """Tests for run_intake convenience function."""

    @pytest.mark.asyncio
    async def test_run_intake_creates_state(self):
        llm = DumbLLM()
        state = await run_intake("session-001", llm)

        assert state["session_id"] == "session-001"
        assert state["phase"] == AgentPhase.CONTACT

    @pytest.mark.asyncio
    async def test_run_intake_with_initial_message(self):
        llm = DumbLLM()
        state = await run_intake(
            "session-002",
            llm,
            initial_message="My name is Alice",
        )

        assert "full_name" in state["contact_data"]
        assert "Alice" in state["contact_data"]["full_name"]

    @pytest.mark.asyncio
    async def test_run_intake_with_config(self):
        llm = DumbLLM()
        config = AgentConfig(max_turns=20)
        state = await run_intake("session-003", llm, config=config)

        assert state is not None


class TestPipelinePhaseRouting:
    """Tests for phase routing logic."""

    def test_route_from_contact_with_missing_fields(self):
        from legal_intake.pipeline.graph import _get_missing_for_phase

        state = create_initial_state("route-001")
        missing = _get_missing_for_phase(state, AgentPhase.CONTACT)

        assert len(missing) == 4

    def test_route_from_contact_when_complete(self):
        from legal_intake.pipeline.graph import _get_missing_for_phase

        state = create_initial_state("route-002")
        state["contact_data"] = {
            "full_name": "Test",
            "email": "test@test.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }

        missing = _get_missing_for_phase(state, AgentPhase.CONTACT)
        assert len(missing) == 0

    def test_route_from_classification_with_missing(self):
        from legal_intake.pipeline.graph import _get_missing_for_phase

        state = create_initial_state("route-003")
        state["phase"] = AgentPhase.CLASSIFICATION

        missing = _get_missing_for_phase(state, AgentPhase.CLASSIFICATION)
        assert "issue_summary" in missing
        assert "legal_domain" in missing
        assert "domain_confirmed" in missing

    def test_route_from_domain_landlord_tenant(self):
        from legal_intake.pipeline.graph import _get_missing_for_phase

        state = create_initial_state("route-004")
        state["phase"] = AgentPhase.DOMAIN
        state["issue_data"] = {"legal_domain": "landlord_tenant"}

        missing = _get_missing_for_phase(state, AgentPhase.DOMAIN)
        assert "state" in missing
        assert "deposit_amount" in missing


class TestFullPipelineFlow:
    """Integration tests for complete pipeline flow."""

    @pytest.mark.asyncio
    async def test_contact_phase_complete_flow(self):
        llm = DumbLLM()
        pipeline = IntakePipeline(llm)
        state = create_initial_state("full-001")

        messages = [
            "My name is John Doe",
            "My email is john@example.com",
            "My phone is 555-123-4567",
            "I prefer phone contact",
            "yes",
        ]

        for msg in messages:
            state, response = await pipeline.process_message(state, msg)

        contact_missing = [
            f
            for f in ["full_name", "email", "phone", "preferred_contact"]
            if f not in state.get("contact_data", {})
        ]
        assert len(contact_missing) == 0
        # After contact complete + review confirmation, should be in classification or later
        assert state["phase"] in [
            AgentPhase.CLASSIFICATION,
            AgentPhase.DOMAIN,
            AgentPhase.REVIEW,
            AgentPhase.CONTACT,  # Still in contact if awaiting review
        ]

    @pytest.mark.asyncio
    async def test_multi_phase_flow(self):
        llm = DumbLLM()
        pipeline = IntakePipeline(llm)
        state = create_initial_state("multi-001")

        state["contact_data"] = {
            "full_name": "Test User",
            "email": "test@test.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }
        state["phase"] = AgentPhase.CLASSIFICATION
        state["missing_fields"] = ["issue_summary", "legal_domain", "domain_confirmed"]

        messages = [
            "My landlord won't return my deposit",
            "It's a landlord tenant issue",
            "Yes that's correct",
        ]

        for msg in messages:
            state, _ = await pipeline.process_message(state, msg)

        assert state["issue_data"].get("legal_domain") == "landlord_tenant"

    @pytest.mark.asyncio
    async def test_pipeline_completion(self):
        llm = DumbLLM()
        pipeline = IntakePipeline(llm)

        state = create_initial_state("complete-flow")
        state["contact_data"] = {
            "full_name": "T",
            "email": "t@t.com",
            "phone": "1234567890",
            "preferred_contact": "email",
        }
        state["issue_data"] = {
            "issue_summary": "Test issue",
            "legal_domain": "landlord_tenant",
            "domain_confirmed": True,
        }
        state["domain_data"] = {
            "state": "California",
            "deposit_amount": 1500.0,
        }
        state["phase"] = AgentPhase.REVIEW
        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact", "classification", "domain"]
        state["awaiting_review_confirmation"] = True

        state, _ = await pipeline.process_message(state, "yes")
        assert state["phase"] == AgentPhase.COMPLETE

        state, response = await pipeline.process_message(state, "Looks good")

        assert state["phase"] == AgentPhase.COMPLETE
        assert response.is_complete is True
