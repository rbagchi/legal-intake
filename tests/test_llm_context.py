"""Tests for LLM context module."""

import pytest

from legal_intake.state.conversation import (
    AgentPhase,
    ConversationState,
    create_initial_state,
)
from legal_intake.llm.context import build_context


class TestBuildContext:
    """Tests for build_context function."""

    def test_empty_state(self):
        """Test context from empty initial state."""
        state = create_initial_state("test-123")

        context = build_context(state)

        assert "Turn: 0" in context
        assert "contact" in context.lower()

    def test_includes_phase(self):
        """Test phase is included in context."""
        state = create_initial_state("test-123")
        state["phase"] = AgentPhase.CLASSIFICATION

        context = build_context(state)

        assert "classification" in context.lower()

    def test_includes_contact_data(self):
        """Test contact data included in context."""
        state = create_initial_state("test-123")
        state["contact_data"] = {
            "full_name": "John Doe",
            "email": "john@example.com",
        }

        context = build_context(state)

        assert "John Doe" in context
        assert "john@example.com" in context

    def test_includes_issue_data(self):
        """Test issue data included in context."""
        state = create_initial_state("test-123")
        state["issue_data"] = {
            "issue_summary": "Landlord dispute",
            "legal_domain": "landlord_tenant",
        }

        context = build_context(state)

        assert "Landlord dispute" in context
        assert "landlord_tenant" in context

    def test_includes_domain_data(self):
        """Test domain data included in context."""
        state = create_initial_state("test-123")
        state["domain_data"] = {
            "state": "California",
            "deposit_amount": 2500,
        }

        context = build_context(state)

        assert "California" in context
        assert "2500" in context

    def test_includes_recent_messages(self):
        """Test recent messages included in context."""
        state = create_initial_state("test-123")
        state["messages"] = [
            {"role": "user", "content": "Hello"},
            {"role": "agent", "content": "Hi, how can I help?"},
            {"role": "user", "content": "I need legal help"},
        ]

        context = build_context(state)

        assert "Hello" in context
        assert "legal help" in context

    def test_truncates_long_messages(self):
        """Test long message content is truncated."""
        long_content = "x" * 500
        state = create_initial_state("test-123")
        state["messages"] = [
            {"role": "user", "content": long_content},
            {"role": "agent", "content": long_content},
        ]

        context = build_context(state)

        # Should include some content but not all 1000 chars
        assert len(context) < 2000

    def test_empty_messages(self):
        """Test empty messages list doesn't break."""
        state = create_initial_state("test-123")
        state["messages"] = []

        context = build_context(state)

        assert "Turn:" in context

    def test_turn_count_increments(self):
        """Test turn count is included."""
        state = create_initial_state("test-123")
        state["turn_count"] = 5

        context = build_context(state)

        assert "Turn: 5" in context
