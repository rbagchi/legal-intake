"""Tests for database layer."""

import pytest

from legal_intake.db import (
    ConversationMessage,
    ConversationRepository,
    ConversationSession,
    IntakeData,
    get_repository,
)
from legal_intake.db.models import create_engine_and_tables
from legal_intake.state.conversation import (
    AgentPhase,
    create_initial_state,
)


class TestModels:
    """Tests for SQLAlchemy models."""

    def test_conversation_session_model(self):
        assert ConversationSession.__tablename__ == "sessions"
        assert hasattr(ConversationSession, "session_id")
        assert hasattr(ConversationSession, "phase")
        assert hasattr(ConversationSession, "turn_count")

    def test_intake_data_model(self):
        assert IntakeData.__tablename__ == "intake_data"
        assert hasattr(IntakeData, "session_id")
        assert hasattr(IntakeData, "data_type")
        assert hasattr(IntakeData, "data")

    def test_conversation_message_model(self):
        assert ConversationMessage.__tablename__ == "messages"
        assert hasattr(ConversationMessage, "session_id")
        assert hasattr(ConversationMessage, "role")
        assert hasattr(ConversationMessage, "content")

    def test_create_engine_and_tables(self):
        engine = create_engine_and_tables("sqlite:///:memory:")
        assert engine is not None

        from sqlalchemy import inspect

        inspector = inspect(engine)
        tables = inspector.get_table_names()

        assert "sessions" in tables
        assert "intake_data" in tables
        assert "messages" in tables


class TestRepository:
    """Tests for ConversationRepository."""

    @pytest.fixture
    def repo(self):
        return get_repository("sqlite:///:memory:")

    def test_get_repository(self, repo):
        assert repo is not None
        assert isinstance(repo, ConversationRepository)

    def test_save_state_new_session(self, repo):
        state = create_initial_state("test-001")
        state["contact_data"] = {"full_name": "Test User"}

        session_model = repo.save_state(state)

        assert session_model.session_id == "test-001"
        assert session_model.phase == "contact"
        assert session_model.turn_count == 0

    def test_save_state_update_existing(self, repo):
        state = create_initial_state("test-002")
        state["turn_count"] = 1
        repo.save_state(state)

        state["turn_count"] = 5
        state["phase"] = AgentPhase.CLASSIFICATION
        updated = repo.save_state(state)

        assert updated.turn_count == 5
        assert updated.phase == "classification"

    def test_load_state_not_found(self, repo):
        state = repo.load_state("nonexistent")
        assert state is None

    def test_load_state_found(self, repo):
        original = create_initial_state("test-003")
        original["contact_data"] = {"full_name": "John Doe"}
        original["issue_data"] = {"legal_domain": "landlord_tenant"}
        repo.save_state(original)

        loaded = repo.load_state("test-003")

        assert loaded is not None
        assert loaded["session_id"] == "test-003"
        assert loaded["contact_data"]["full_name"] == "John Doe"
        assert loaded["issue_data"]["legal_domain"] == "landlord_tenant"

    def test_save_and_load_all_data_types(self, repo):
        state = create_initial_state("test-004")
        state["contact_data"] = {"full_name": "Alice", "email": "alice@test.com"}
        state["issue_data"] = {"issue_summary": "Test issue", "legal_domain": "test"}
        state["domain_data"] = {"state": "California", "deposit_amount": 1000}

        repo.save_state(state)
        loaded = repo.load_state("test-004")

        assert loaded["contact_data"]["full_name"] == "Alice"
        assert loaded["issue_data"]["legal_domain"] == "test"
        assert loaded["domain_data"]["state"] == "California"

    def test_save_message(self, repo):
        repo.save_state(create_initial_state("test-005"))

        msg = repo.save_message("test-005", "user", "Hello", turn=1)

        assert msg.session_id == "test-005"
        assert msg.role == "user"
        assert msg.content == "Hello"
        assert msg.turn == 1

    def test_get_messages(self, repo):
        repo.save_state(create_initial_state("test-006"))
        repo.save_message("test-006", "agent", "What is your name?", turn=1)
        repo.save_message("test-006", "user", "John Smith", turn=2)

        messages = repo.get_messages("test-006")

        assert len(messages) == 2
        assert messages[0]["role"] == "agent"
        assert messages[1]["role"] == "user"

    def test_delete_session(self, repo):
        state = create_initial_state("test-007")
        repo.save_state(state)

        result = repo.delete_session("test-007")
        assert result is True

        loaded = repo.load_state("test-007")
        assert loaded is None

    def test_delete_session_not_found(self, repo):
        result = repo.delete_session("nonexistent")
        assert result is False

    def test_delete_session_removes_all_data(self, repo):
        state = create_initial_state("test-008")
        state["contact_data"] = {"full_name": "Test"}
        repo.save_state(state)
        repo.save_message("test-008", "user", "Hello")

        repo.delete_session("test-008")

        messages = repo.get_messages("test-008")
        assert len(messages) == 0

    def test_list_sessions(self, repo):
        repo.save_state(create_initial_state("session-a"))
        repo.save_state(create_initial_state("session-b"))
        repo.save_state(create_initial_state("session-c"))

        sessions = repo.list_sessions()

        assert len(sessions) == 3
        session_ids = [s["session_id"] for s in sessions]
        assert "session-a" in session_ids
        assert "session-b" in session_ids
        assert "session-c" in session_ids

    def test_list_sessions_pagination(self, repo):
        for i in range(5):
            repo.save_state(create_initial_state(f"session-{i}"))

        page1 = repo.list_sessions(limit=2, offset=0)
        page2 = repo.list_sessions(limit=2, offset=2)

        assert len(page1) == 2
        assert len(page2) == 2


class TestRepositoryWithState:
    """Tests for repository integration with ConversationState."""

    @pytest.fixture
    def repo(self):
        return get_repository("sqlite:///:memory:")

    def test_full_roundtrip(self, repo):
        original = create_initial_state("roundtrip-001")
        original["phase"] = AgentPhase.CLASSIFICATION
        original["turn_count"] = 3
        original["quality_score"] = 85
        original["contact_data"] = {
            "full_name": "Jane Doe",
            "email": "jane@example.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }
        original["issue_data"] = {
            "issue_summary": "Landlord issue",
            "legal_domain": "landlord_tenant",
            "domain_confirmed": True,
        }

        repo.save_state(original)
        loaded = repo.load_state("roundtrip-001")

        assert loaded["phase"] == AgentPhase.CLASSIFICATION
        assert loaded["turn_count"] == 3
        assert loaded["quality_score"] == 85
        assert loaded["contact_data"]["email"] == "jane@example.com"
        assert loaded["issue_data"]["legal_domain"] == "landlord_tenant"

    def test_update_preserves_unmodified_data(self, repo):
        state = create_initial_state("update-001")
        state["contact_data"] = {"full_name": "Original Name"}
        repo.save_state(state)

        state["turn_count"] = 5
        repo.save_state(state)

        loaded = repo.load_state("update-001")
        assert loaded["contact_data"]["full_name"] == "Original Name"
        assert loaded["turn_count"] == 5

    def test_concurrent_updates(self, repo):
        state = create_initial_state("concurrent-001")
        repo.save_state(state)

        state["turn_count"] = 10
        repo.save_state(state)

        state["quality_score"] = 90
        repo.save_state(state)

        loaded = repo.load_state("concurrent-001")
        assert loaded["turn_count"] == 10
        assert loaded["quality_score"] == 90


class TestReviewStatePersistence:
    """Tests for persisting review state fields."""

    @pytest.fixture
    def repo(self):
        return get_repository("sqlite:///:memory:")

    def test_save_state_persists_reviewed_phases(self, repo):
        """Test reviewed_phases is persisted to database."""
        state = create_initial_state("review-db-001")
        state["reviewed_phases"] = ["contact", "classification"]
        repo.save_state(state)

        loaded = repo.load_state("review-db-001")
        assert loaded is not None
        assert set(loaded.get("reviewed_phases", [])) == {"contact", "classification"}

    def test_save_state_persists_awaiting_review(self, repo):
        """Test awaiting_review_confirmation is persisted."""
        state = create_initial_state("review-db-002")
        state["awaiting_review_confirmation"] = True
        repo.save_state(state)

        loaded = repo.load_state("review-db-002")
        assert loaded is not None
        assert loaded.get("awaiting_review_confirmation") is True

    def test_load_state_defaults_reviewed_phases_for_old_sessions(self, repo):
        """Test that old sessions get default reviewed_phases."""
        state = create_initial_state("old-session-001")
        repo.save_state(state)

        loaded = repo.load_state("old-session-001")
        assert loaded.get("reviewed_phases") == []

    def test_load_state_defaults_awaiting_review_for_old_sessions(self, repo):
        """Test that old sessions get default awaiting_review_confirmation."""
        state = create_initial_state("old-session-002")
        repo.save_state(state)

        loaded = repo.load_state("old-session-002")
        assert loaded.get("awaiting_review_confirmation") is False

    def test_update_reviewed_phases(self, repo):
        """Test updating reviewed_phases over time."""
        state = create_initial_state("review-update-001")
        state["reviewed_phases"] = ["contact"]
        repo.save_state(state)

        state["reviewed_phases"] = ["contact", "classification"]
        repo.save_state(state)

        loaded = repo.load_state("review-update-001")
        assert "contact" in loaded.get("reviewed_phases", [])
        assert "classification" in loaded.get("reviewed_phases", [])


class TestResilientPersistence:
    """Tests for resilient state persistence that survive field additions.

    These tests verify CORE data persists without checking exact field equality,
    making them resilient to future schema changes.
    """

    @pytest.fixture
    def repo(self):
        return get_repository("sqlite:///:memory:")

    def test_contact_data_persists(self, repo):
        """Test that contact information core fields persist."""
        state = create_initial_state("core-contact-001")
        state["contact_data"] = {
            "full_name": "John Doe",
            "email": "john@example.com",
            "phone": "555-1234",
            "preferred_contact": "email",
        }

        repo.save_state(state)
        loaded = repo.load_state("core-contact-001")

        assert loaded is not None
        assert loaded["session_id"] == "core-contact-001"
        assert "full_name" in loaded["contact_data"]
        assert "email" in loaded["contact_data"]

    def test_issue_data_persists(self, repo):
        """Test that issue classification core fields persist."""
        state = create_initial_state("core-issue-001")
        state["issue_data"] = {
            "issue_summary": "Landlord won't return deposit",
            "legal_domain": "landlord_tenant",
        }

        repo.save_state(state)
        loaded = repo.load_state("core-issue-001")

        assert loaded is not None
        assert "issue_summary" in loaded["issue_data"]
        assert "legal_domain" in loaded["issue_data"]

    def test_domain_data_persists(self, repo):
        """Test that domain-specific data persists."""
        state = create_initial_state("core-domain-001")
        state["domain_data"] = {"state": "California", "deposit_amount": 2500}

        repo.save_state(state)
        loaded = repo.load_state("core-domain-001")

        assert loaded is not None
        assert "state" in loaded["domain_data"]

    def test_phase_and_turn_count_persist(self, repo):
        """Test that phase progression data persists."""
        state = create_initial_state("core-phase-001")
        state["phase"] = AgentPhase.DOMAIN
        state["turn_count"] = 10

        repo.save_state(state)
        loaded = repo.load_state("core-phase-001")

        assert loaded is not None
        assert loaded["turn_count"] == 10
        assert loaded["phase"] == AgentPhase.DOMAIN

    def test_messages_persist_across_saves(self, repo):
        """Test that messages persist across multiple save calls."""
        state = create_initial_state("core-messages-001")
        repo.save_state(state)

        repo.save_message("core-messages-001", "agent", "Hello", turn=1)
        repo.save_message("core-messages-001", "user", "Hi there", turn=2)
        repo.save_message("core-messages-001", "agent", "How can I help?", turn=3)

        messages = repo.get_messages("core-messages-001")
        assert len(messages) == 3

    def test_session_listing_includes_all_sessions(self, repo):
        """Test that all saved sessions appear in listing."""
        for i in range(10):
            state = create_initial_state(f"list-{i:03d}")
            state["contact_data"] = {"full_name": f"User {i}"}
            repo.save_state(state)

        sessions = repo.list_sessions()
        session_ids = [s["session_id"] for s in sessions]

        for i in range(10):
            assert f"list-{i:03d}" in session_ids

    def test_empty_data_roundtrip(self, repo):
        """Test that state with minimal data survives roundtrip."""
        state = create_initial_state("empty-001")
        repo.save_state(state)

        loaded = repo.load_state("empty-001")
        assert loaded is not None
        assert loaded["session_id"] == "empty-001"
        assert loaded["phase"] == AgentPhase.CONTACT
