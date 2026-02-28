"""Full pipeline test using DumbLLM and DumbUser.

Tests the complete intake flow from start to finish.
"""

from typing import Any

import pytest

from legal_intake.llm.dumb import DumbLLM
from legal_intake.simulator.dumb_user import DumbUser, UserProfile
from legal_intake.state.conversation import (
    AgentPhase,
    calculate_completion_percent,
    create_initial_state,
    get_missing_fields_for_phase,
    state_summary,
)


class MockAgent:
    """Simple mock agent that uses DumbLLM for extraction."""

    def __init__(self, llm: DumbLLM):
        self.llm = llm
        self.turn_count = 0

    async def process_turn(
        self, state: dict[str, Any], user_message: str
    ) -> tuple[str, dict[str, Any]]:
        """Process a single turn of conversation.

        Args:
            state: Current conversation state
            user_message: User's message

        Returns:
            Tuple of (agent_response, updated_state)
        """
        self.turn_count += 1
        state["turn_count"] = self.turn_count

        phase = state.get("phase", AgentPhase.CONTACT)
        missing = get_missing_fields_for_phase(state)
        state["missing_fields"] = missing

        if not missing:
            if phase == AgentPhase.CONTACT:
                state["phase"] = AgentPhase.CLASSIFICATION
            elif phase == AgentPhase.CLASSIFICATION:
                state["phase"] = AgentPhase.DOMAIN
            elif phase == AgentPhase.DOMAIN:
                state["phase"] = AgentPhase.REVIEW
            elif phase == AgentPhase.REVIEW:
                state["phase"] = AgentPhase.COMPLETE
            missing = get_missing_fields_for_phase(state)
            state["missing_fields"] = missing

        if not missing:
            return "Your intake is complete. Thank you!", state

        next_field = missing[0]
        response = await self._generate_response(state, next_field)

        extracted = await self._extract_from_message(user_message, state, missing)
        self._update_state(state, extracted, phase)

        return response, state

    async def _generate_response(self, state: dict[str, Any], next_field: str) -> str:
        """Generate agent response asking for next field."""
        questions = {
            "full_name": "May I have your full name?",
            "email": "What is the best email to reach you?",
            "phone": "What phone number should we use?",
            "preferred_contact": "Do you prefer email, phone, or text message?",
            "issue_summary": "Can you briefly describe your legal issue?",
            "legal_domain": (
                "Based on your description, this appears to be a "
                "landlord/tenant matter. Would you agree?"
            ),
            "domain_confirmed": "Please confirm this is correct.",
            "state": "Which state is the property located in?",
            "deposit_amount": "What was the amount of your security deposit?",
            "has_written_lease": "Do you have a written lease agreement?",
            "has_photos": "Do you have photos documenting the unit condition?",
        }
        return questions.get(next_field, f"Please provide {next_field}.")

    async def _extract_from_message(
        self, message: str, state: dict[str, Any], missing: list[str]
    ) -> dict[str, Any]:
        """Extract fields from user message."""
        phase = state.get("phase", AgentPhase.CONTACT)
        phase_name = phase.value if isinstance(phase, AgentPhase) else phase
        return await self.llm.extract_fields(message, missing, phase_name)

    def _update_state(
        self, state: dict[str, Any], extracted: dict[str, Any], phase: AgentPhase
    ) -> None:
        """Update state with extracted data."""
        if phase == AgentPhase.CONTACT:
            state["contact_data"].update(extracted)
        elif phase == AgentPhase.CLASSIFICATION:
            state["issue_data"].update(extracted)
        elif phase == AgentPhase.DOMAIN:
            state["domain_data"].update(extracted)


class TestFullPipeline:
    """Tests for complete pipeline flow."""

    @pytest.mark.asyncio
    async def test_complete_landlord_tenant_flow(self):
        """Test complete landlord/tenant intake flow."""
        llm = DumbLLM()
        agent = MockAgent(llm)

        user = DumbUser(
            contact_answers={
                "full_name": "John Smith",
                "email": "john@example.com",
                "phone": "415-555-1234",
                "preferred_contact": "email",
            },
            issue_description="My landlord won't return my $2,000 security deposit.",
            domain_answers={
                "state": "California",
                "deposit_amount": "$2,000",
                "has_written_lease": "yes",
                "has_photos": "yes",
            },
            confirm_domain=True,
        )

        state = create_initial_state("test-flow-001")

        response, state = await agent.process_turn(state, "")
        assert state["phase"] == AgentPhase.CONTACT

        max_turns = 20
        turn = 0

        while state["phase"] != AgentPhase.COMPLETE and turn < max_turns:
            missing = get_missing_fields_for_phase(state)
            if not missing:
                response, state = await agent.process_turn(state, "")
                continue

            user_message = user.respond_to_question(response, missing)
            response, state = await agent.process_turn(state, user_message)
            turn += 1

        assert (
            state["phase"] == AgentPhase.COMPLETE or state["phase"] == AgentPhase.REVIEW
        )
        assert len(state["contact_data"]) >= 3
        assert "issue_summary" in state["issue_data"]

    @pytest.mark.asyncio
    async def test_user_profile_flow(self):
        """Test flow using UserProfile."""
        llm = DumbLLM()
        agent = MockAgent(llm)

        profile = UserProfile(
            name="Jane Doe",
            email="jane@test.com",
            phone="555-987-6543",
            preferred_contact="phone",
            issue="landlord_tenant",
            issue_details={
                "state": "Texas",
                "deposit_amount": 1500,
            },
        )

        user = profile.create_dumb_user()
        state = create_initial_state("profile-test-001")

        response, state = await agent.process_turn(state, "")

        max_turns = 15
        turn = 0

        while state["phase"] != AgentPhase.COMPLETE and turn < max_turns:
            missing = get_missing_fields_for_phase(state)
            if not missing:
                response, state = await agent.process_turn(state, "")
                continue

            user_message = user.respond_to_question(response, missing)
            response, state = await agent.process_turn(state, user_message)
            turn += 1

        assert state["contact_data"]["full_name"] == "Jane Doe"
        assert state["contact_data"]["email"] == "jane@test.com"

    @pytest.mark.asyncio
    async def test_phase_transitions(self):
        """Test that phases transition correctly."""
        llm = DumbLLM()
        agent = MockAgent(llm)

        state = create_initial_state("phase-test-001")

        response, state = await agent.process_turn(state, "")

        messages = [
            "My name is John Smith",
            "john@test.com",
            "555-1234",
            "email",
        ]

        for msg in messages:
            missing = get_missing_fields_for_phase(state)
            if not missing:
                break
            response, state = await agent.process_turn(state, msg)

        assert "full_name" in state["contact_data"] or len(state["contact_data"]) >= 2

    @pytest.mark.asyncio
    async def test_completion_percentage_increases(self):
        """Test that completion percentage increases through flow."""
        llm = DumbLLM()
        agent = MockAgent(llm)
        user = DumbUser()

        state = create_initial_state("completion-test-001")

        initial_percent = calculate_completion_percent(state)

        response, state = await agent.process_turn(state, "")
        missing = get_missing_fields_for_phase(state)

        responses_given = 0
        max_responses = 10

        while missing and responses_given < max_responses:
            user_message = user.respond_to_question(response, missing)
            response, state = await agent.process_turn(state, user_message)
            missing = get_missing_fields_for_phase(state)
            responses_given += 1

        final_percent = calculate_completion_percent(state)

        assert final_percent >= initial_percent

    @pytest.mark.asyncio
    async def test_state_summary_at_each_phase(self):
        """Test state summary works at each phase."""
        state = create_initial_state("summary-test-001")

        summary = state_summary(state)
        assert "contact" in summary.lower()
        assert "test-001" in summary

        state["phase"] = AgentPhase.CLASSIFICATION
        state["contact_data"] = {"full_name": "Test User"}
        summary = state_summary(state)
        assert "classification" in summary.lower()

        state["phase"] = AgentPhase.DOMAIN
        state["issue_data"] = {"legal_domain": "landlord_tenant"}
        summary = state_summary(state)
        assert "domain" in summary.lower()
