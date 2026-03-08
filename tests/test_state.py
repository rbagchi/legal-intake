"""Tests for conversation state."""

from legal_intake.config import get_initial_quality_score
from legal_intake.state.conversation import (
    AgentPhase,
    calculate_completion_percent,
    create_initial_state,
    get_missing_fields_for_phase,
    state_summary,
)


class TestAgentPhase:
    """Tests for AgentPhase enum."""

    def test_phase_values(self):
        """Test all phase values exist."""
        assert AgentPhase.CONTACT.value == "contact"
        assert AgentPhase.CLASSIFICATION.value == "classification"
        assert AgentPhase.DOMAIN.value == "domain"
        assert AgentPhase.REVIEW.value == "review"
        assert AgentPhase.COMPLETE.value == "complete"

    def test_phase_order(self):
        """Test phase progression."""
        phases = list(AgentPhase)
        assert phases[0] == AgentPhase.CONTACT
        assert phases[-1] == AgentPhase.COMPLETE


class TestConversationState:
    """Tests for ConversationState."""

    def test_create_initial_state(self):
        """Test initial state creation."""
        state = create_initial_state("test-123")

        assert state["session_id"] == "test-123"
        assert state["phase"] == AgentPhase.CONTACT
        assert state["turn_count"] == 0
        assert state["contact_data"] == {}
        assert state["quality_score"] == get_initial_quality_score()
        assert len(state["messages"]) == 0

    def test_state_is_mutable(self):
        """Test state can be updated."""
        state = create_initial_state("test-123")
        state["contact_data"]["full_name"] = "John Smith"

        assert state["contact_data"]["full_name"] == "John Smith"


class TestMissingFields:
    """Tests for missing field detection."""

    def test_missing_contact_fields(self):
        """Test missing contact fields."""
        state = create_initial_state("test-123")
        missing = get_missing_fields_for_phase(state)

        assert "full_name" in missing
        assert "email" in missing
        assert "phone" in missing
        assert "preferred_contact" in missing

    def test_partial_contact_fields(self):
        """Test partial contact fields."""
        state = create_initial_state("test-123")
        state["contact_data"] = {"full_name": "John Smith"}

        missing = get_missing_fields_for_phase(state)
        assert "full_name" not in missing
        assert "email" in missing

    def test_missing_classification_fields(self):
        """Test missing classification fields."""
        state = create_initial_state("test-123")
        state["phase"] = AgentPhase.CLASSIFICATION
        missing = get_missing_fields_for_phase(state)

        assert "issue_summary" in missing
        assert "legal_domain" in missing

    def test_missing_domain_fields(self):
        """Test missing domain-specific fields."""
        state = create_initial_state("test-123")
        state["phase"] = AgentPhase.DOMAIN
        state["issue_data"] = {"legal_domain": "landlord_tenant"}
        missing = get_missing_fields_for_phase(state)

        assert "state" in missing
        assert "deposit_amount" in missing


class TestCompletionPercent:
    """Tests for completion percentage."""

    def test_empty_state_completion(self):
        """Test completion for empty state."""
        state = create_initial_state("test-123")
        percent = calculate_completion_percent(state)

        assert 0 <= percent < 25  # Contact phase not complete

    def test_contact_complete(self):
        """Test completion when contact is complete."""
        state = create_initial_state("test-123")
        state["contact_data"] = {
            "full_name": "John",
            "email": "john@test.com",
            "phone": "+1234567890",
            "preferred_contact": "email",
        }

        percent = calculate_completion_percent(state)
        assert percent >= 20  # At least some progress

    def test_complete_state(self):
        """Test completion for done state."""
        state = create_initial_state("test-123")
        state["phase"] = AgentPhase.COMPLETE

        percent = calculate_completion_percent(state)
        assert percent == 100.0


class TestStateSummary:
    """Tests for state summary."""

    def test_summary_output(self):
        """Test summary contains expected fields."""
        state = create_initial_state("test-123")
        summary = state_summary(state)

        assert "test-123" in summary
        assert "contact" in summary
        assert "Turn:" in summary
        assert "Completion:" in summary
        assert "Quality:" in summary


class TestReviewStateFields:
    """Tests for review state fields."""

    def test_reviewed_phases_defaults_empty(self):
        """Test reviewed_phases defaults to empty list."""
        state = create_initial_state("test-review-001")
        assert state.get("reviewed_phases", []) == []

    def test_awaiting_review_confirmation_defaults_false(self):
        """Test awaiting_review_confirmation defaults to False."""
        state = create_initial_state("test-review-002")
        assert state.get("awaiting_review_confirmation", False) is False

    def test_reviewed_phases_mutable(self):
        """Test reviewed_phases can be updated."""
        state = create_initial_state("test-review-003")
        state["reviewed_phases"] = ["contact"]
        assert "contact" in state["reviewed_phases"]

    def test_awaiting_review_confirmation_mutable(self):
        """Test awaiting_review_confirmation can be set."""
        state = create_initial_state("test-review-004")
        state["awaiting_review_confirmation"] = True
        assert state["awaiting_review_confirmation"] is True
