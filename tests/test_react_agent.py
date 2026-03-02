"""Tests for ReACT Interview Agent."""

import pytest

from legal_intake.agents.base import AgentAction, AgentConfig
from legal_intake.agents.react_agent import ReActInterviewAgent
from legal_intake.agents.state_manager import (
    StateManager,
    get_data_key_for_phase,
    transition_phase,
    update_state_field,
)
from legal_intake.agents.tools import (
    ask_question,
    extract_and_store,
    get_missing_fields,
    validate_field,
)
from legal_intake.llm.dumb import DumbLLM
from legal_intake.simulator.dumb_user import DumbUser, UserProfile
from legal_intake.state.conversation import (
    AgentPhase,
    ConversationState,
    create_initial_state,
    get_missing_fields_for_phase,
)


def debug_state(state: ConversationState, label: str = "State") -> None:
    """Print state for debugging during tests.

    Usage: debug_state(state, "After processing turn")
    """
    print(f"\n=== {label} ===")
    print(f"  Phase: {state.get('phase')}")
    print(f"  Turn: {state.get('turn_count')}")
    print(f"  Contact Data: {state.get('contact_data', {})}")
    print(f"  Issue Data: {state.get('issue_data', {})}")
    print(f"  Domain Data: {state.get('domain_data', {})}")
    print(f"  Missing Fields: {state.get('missing_fields', [])}")
    print(f"  Current Question: {state.get('current_question', '')}")
    missing = get_missing_fields_for_phase(state)
    print(f"  Calculated Missing: {missing}")
    print("=" * 40)


def debug_agent_trace(agent: ReActInterviewAgent) -> None:
    """Print agent's reasoning trace for debugging.

    Usage: debug_agent_trace(agent)
    """
    trace = agent.get_reasoning_trace()
    if not trace:
        print("\n(No reasoning trace - enable with AgentConfig(enable_reasoning_trace=True))")
        return
    print("\n=== Reasoning Trace ===")
    for i, step in enumerate(trace, 1):
        print(f"  Step {i}:")
        print(f"    Thought: {step['thought']}")
        print(f"    Action: {step['action']}")
        print(f"    Observation: {step['observation']}")
    print("=" * 40)


class TestStateManager:
    """Tests for state manager utilities."""

    def test_get_data_key_for_contact_phase(self):
        assert get_data_key_for_phase(AgentPhase.CONTACT) == "contact_data"

    def test_get_data_key_for_classification_phase(self):
        assert get_data_key_for_phase(AgentPhase.CLASSIFICATION) == "issue_data"

    def test_get_data_key_for_domain_phase(self):
        assert get_data_key_for_phase(AgentPhase.DOMAIN) == "domain_data"

    def test_update_state_field_contact(self):
        state = create_initial_state("test-001")
        new_state = update_state_field(state, "full_name", "John Smith")

        assert new_state["contact_data"]["full_name"] == "John Smith"
        assert state["contact_data"] == {}

    def test_update_state_field_missing_fields_updated(self):
        state = create_initial_state("test-001")
        new_state = update_state_field(state, "full_name", "John Smith")

        assert "full_name" not in new_state.get("missing_fields", [])
        assert "email" in new_state.get("missing_fields", [])

    def test_transition_phase_from_contact(self):
        state = create_initial_state("test-001")
        state["contact_data"] = {
            "full_name": "John Smith",
            "email": "john@test.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }
        state["missing_fields"] = []

        new_state = transition_phase(state)
        assert new_state["phase"] == AgentPhase.CLASSIFICATION

    def test_transition_phase_preserves_data(self):
        state = create_initial_state("test-001")
        state["contact_data"] = {"full_name": "Test User"}
        state["missing_fields"] = []

        new_state = transition_phase(state)
        assert new_state["contact_data"] == {"full_name": "Test User"}

    def test_state_manager_init(self):
        state = create_initial_state("test-001")
        manager = StateManager(state)
        assert manager.state["session_id"] == "test-001"

    def test_state_manager_update_field(self):
        state = create_initial_state("test-001")
        manager = StateManager(state)
        manager.update_field("full_name", "Jane Doe")
        assert manager.state["contact_data"]["full_name"] == "Jane Doe"

    def test_state_manager_get_missing_fields(self):
        state = create_initial_state("test-001")
        manager = StateManager(state)
        missing = manager.get_missing_fields()
        assert "full_name" in missing
        assert "email" in missing


class TestReactTools:
    """Tests for ReACT tools."""

    def test_get_missing_fields_returns_list(self):
        state = create_initial_state("test-001")
        result = get_missing_fields(state)

        assert "fields" in result
        assert "phase" in result
        assert len(result["fields"]) == 4

    def test_get_missing_fields_after_update(self):
        state = create_initial_state("test-001")
        state["contact_data"] = {"full_name": "Test"}
        state["missing_fields"] = ["email", "phone", "preferred_contact"]

        result = get_missing_fields(state)
        assert "full_name" not in result["fields"]
        assert "email" in result["fields"]

    def test_ask_question_returns_question(self):
        state = create_initial_state("test-001")
        result = ask_question(state)

        assert result["question"] is not None
        assert result["field"] == "full_name"

    def test_ask_question_none_when_no_missing(self):
        state = create_initial_state("test-001")
        state["missing_fields"] = []
        state["contact_data"] = {
            "full_name": "Test",
            "email": "test@test.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }
        result = ask_question(state)
        assert result["question"] is None

    def test_validate_field_valid_email(self):
        state = create_initial_state("test-001")
        result = validate_field(state, "email", "test@example.com")

        assert result["is_valid"] is True
        assert result["error"] == ""

    def test_validate_field_invalid_email(self):
        state = create_initial_state("test-001")
        result = validate_field(state, "email", "invalid-email")

        assert result["is_valid"] is False
        assert "Invalid" in result["error"]

    def test_validate_field_invalid_phone(self):
        state = create_initial_state("test-001")
        result = validate_field(state, "phone", "123")

        assert result["is_valid"] is False
        assert "short" in result["error"].lower()

    def test_validate_field_sanitizes_phone(self):
        state = create_initial_state("test-001")
        result = validate_field(state, "phone", "415-555-1234")

        assert result["is_valid"] is True
        assert "+" in result["sanitized_value"]

    def test_extract_and_store_success(self):
        state = create_initial_state("test-001")
        result = extract_and_store(state, "email", "test@example.com")

        assert result["success"] is True
        assert result["new_state"]["contact_data"]["email"] == "test@example.com"

    def test_extract_and_store_invalid(self):
        state = create_initial_state("test-001")
        result = extract_and_store(state, "email", "invalid")

        assert result["success"] is False
        assert result["new_state"] == state


class TestReActInterviewAgent:
    """Tests for ReActInterviewAgent."""

    @pytest.mark.asyncio
    async def test_agent_init(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)

        assert agent.llm == llm
        assert agent.config.max_turns == 50

    @pytest.mark.asyncio
    async def test_agent_custom_config(self):
        llm = DumbLLM()
        config = AgentConfig(max_turns=10, enable_reasoning_trace=True)
        agent = ReActInterviewAgent(llm, config)

        assert agent.config.max_turns == 10
        assert agent.config.enable_reasoning_trace is True

    @pytest.mark.asyncio
    async def test_process_turn_returns_response(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-001")

        new_state, response = await agent.process_turn(state, "")

        assert response.content is not None
        assert response.action_taken in [
            AgentAction.ASK_QUESTION,
            AgentAction.RESPOND,
        ]

    @pytest.mark.asyncio
    async def test_process_turn_with_user_message(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-001")

        new_state, response = await agent.process_turn(state, "My name is John Smith")

        assert "full_name" in new_state["contact_data"]
        assert new_state["contact_data"]["full_name"] == "John Smith"

    @pytest.mark.asyncio
    async def test_process_turn_updates_turn_count(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-001")

        new_state, _ = await agent.process_turn(state, "Hello")
        assert new_state["turn_count"] == 1

    @pytest.mark.asyncio
    async def test_should_transition_false_initially(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-001")

        should = await agent.should_transition(state)
        assert should is False

    @pytest.mark.asyncio
    async def test_should_transition_true_when_complete(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-001")
        state["contact_data"] = {
            "full_name": "John",
            "email": "john@test.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }
        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact"]

        should = await agent.should_transition(state)
        assert should is True

    @pytest.mark.asyncio
    async def test_reasoning_trace_when_enabled(self):
        llm = DumbLLM()
        config = AgentConfig(enable_reasoning_trace=True)
        agent = ReActInterviewAgent(llm, config)
        state = create_initial_state("test-001")

        await agent.process_turn(state, "My name is Test User")
        trace = agent.get_reasoning_trace()

        assert len(trace) > 0
        assert "thought" in trace[0]
        assert "action" in trace[0]
        assert "observation" in trace[0]

    @pytest.mark.asyncio
    async def test_no_reasoning_trace_when_disabled(self):
        llm = DumbLLM()
        config = AgentConfig(enable_reasoning_trace=False)
        agent = ReActInterviewAgent(llm, config)
        state = create_initial_state("test-001")

        await agent.process_turn(state, "Hello")
        trace = agent.get_reasoning_trace()

        assert len(trace) == 0

    @pytest.mark.asyncio
    async def test_get_system_prompt_contact(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-001")

        prompt = agent.get_system_prompt(state)
        assert "contact" in prompt.lower()

    @pytest.mark.asyncio
    async def test_get_system_prompt_domain(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("test-001")
        state["phase"] = AgentPhase.DOMAIN
        state["issue_data"] = {"legal_domain": "landlord_tenant"}

        prompt = agent.get_system_prompt(state)
        assert "landlord" in prompt.lower() or "tenant" in prompt.lower()


class TestReActAgentWithDumbUser:
    """Integration tests using DumbUser simulator."""

    @pytest.mark.asyncio
    async def test_contact_phase_flow(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("flow-001")
        user = DumbUser(
            contact_answers={
                "full_name": "Jane Doe",
                "email": "jane@example.com",
                "phone": "555-1234",
                "preferred_contact": "email",
            }
        )

        state, response = await agent.process_turn(state, "")
        missing = get_missing_fields_for_phase(state)

        turns = 0
        max_turns = 10

        while missing and turns < max_turns:
            user_message = user.respond_to_question(response.content, missing)
            state, response = await agent.process_turn(state, user_message)
            missing = get_missing_fields_for_phase(state)
            turns += 1

        assert len(state["contact_data"]) >= 3
        assert state["phase"] in [AgentPhase.CLASSIFICATION, AgentPhase.CONTACT]

    @pytest.mark.asyncio
    async def test_full_contact_to_classification(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("full-001")

        contact_data = {
            "full_name": "John Smith",
            "email": "john@test.com",
            "phone": "4155551234",
            "preferred_contact": "email",
        }

        for field, value in contact_data.items():
            state = update_state_field(state, field, value)

        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact"]

        state, response = await agent.process_turn(state, "")

        assert (
            state["phase"] == AgentPhase.CLASSIFICATION
            or "classification" in response.content.lower()
        )

    @pytest.mark.asyncio
    async def test_extraction_from_natural_language(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("extract-001")

        state, _ = await agent.process_turn(state, "My name is John Smith")

        assert "full_name" in state["contact_data"]


class TestPhaseTransitions:
    """Tests for phase transition behavior."""

    @pytest.mark.asyncio
    async def test_contact_to_classification_transition(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("transition-001")

        state["contact_data"] = {
            "full_name": "Test User",
            "email": "test@test.com",
            "phone": "5551234567",
            "preferred_contact": "email",
        }
        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact"]

        state, response = await agent.process_turn(state, "")
        assert state["phase"] == AgentPhase.CLASSIFICATION

    @pytest.mark.asyncio
    async def test_classification_to_domain_transition(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("transition-002")

        state["phase"] = AgentPhase.CLASSIFICATION
        state["contact_data"] = {
            "full_name": "Test",
            "email": "test@test.com",
            "phone": "5551234567",
            "preferred_contact": "email",
        }
        state["issue_data"] = {
            "issue_summary": "Landlord won't return deposit",
            "legal_domain": "landlord_tenant",
            "domain_confirmed": True,
        }
        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact", "classification"]

        state, response = await agent.process_turn(state, "")
        assert state["phase"] == AgentPhase.DOMAIN

    @pytest.mark.asyncio
    async def test_domain_to_review_transition(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("transition-003")

        state["phase"] = AgentPhase.DOMAIN
        state["contact_data"] = {
            "full_name": "T",
            "email": "t@t.com",
            "phone": "1234567890",
            "preferred_contact": "email",
        }
        state["issue_data"] = {
            "issue_summary": "Test",
            "legal_domain": "landlord_tenant",
            "domain_confirmed": True,
        }
        state["domain_data"] = {"state": "California", "deposit_amount": 2000.0}
        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact", "classification", "domain"]

        state, response = await agent.process_turn(state, "")
        assert state["phase"] == AgentPhase.REVIEW

    @pytest.mark.asyncio
    async def test_review_to_complete_transition(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)
        state = create_initial_state("transition-004")

        state["phase"] = AgentPhase.REVIEW
        state["contact_data"] = {
            "full_name": "T",
            "email": "t@t.com",
            "phone": "1234567890",
            "preferred_contact": "email",
        }
        state["issue_data"] = {
            "issue_summary": "Test",
            "legal_domain": "landlord_tenant",
            "domain_confirmed": True,
        }
        state["domain_data"] = {"state": "California", "deposit_amount": 2000.0}
        state["missing_fields"] = []
        state["reviewed_phases"] = ["contact", "classification", "domain"]
        state["awaiting_review_confirmation"] = True

        state, response = await agent.process_turn(state, "yes")
        assert state["phase"] == AgentPhase.COMPLETE
        assert response.is_complete is True


class TestUserProfileIntegration:
    """Tests using UserProfile for realistic scenarios."""

    @pytest.mark.asyncio
    async def test_profile_based_flow(self):
        llm = DumbLLM()
        agent = ReActInterviewAgent(llm)

        profile = UserProfile(
            name="Test User",
            email="test@example.com",
            phone="555-123-4567",
            preferred_contact="phone",
            issue="landlord_tenant",
        )

        user = profile.create_dumb_user()
        state = create_initial_state("profile-001")

        state, response = await agent.process_turn(state, "")
        missing = get_missing_fields_for_phase(state)

        turns = 0
        max_turns = 15

        while missing and turns < max_turns:
            user_message = user.respond_to_question(response.content, missing)
            state, response = await agent.process_turn(state, user_message)
            missing = get_missing_fields_for_phase(state)
            turns += 1

        assert len(state["contact_data"]) >= 3
