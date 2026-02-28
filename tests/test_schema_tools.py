"""Tests for schema tools."""

from legal_intake.state.conversation import create_initial_state
from legal_intake.tools.schema_tools import (
    get_field_extraction_hints,
    get_field_requirements,
    get_next_question,
    get_phase_fields,
    get_required_fields,
    is_field_valid_for_phase,
)


class TestGetRequiredFields:
    """Tests for get_required_fields."""

    def test_contact_required_fields(self):
        """Test contact phase required fields."""
        fields = get_required_fields("contact")
        assert "full_name" in fields
        assert "email" in fields
        assert "phone" in fields
        assert "preferred_contact" in fields

    def test_classification_required_fields(self):
        """Test classification phase required fields."""
        fields = get_required_fields("classification")
        assert "issue_summary" in fields
        assert "legal_domain" in fields
        assert "domain_confirmed" in fields

    def test_domain_required_fields_landlord(self):
        """Test domain phase required fields for landlord_tenant."""
        fields = get_required_fields("domain", "landlord_tenant")
        assert "state" in fields
        assert "deposit_amount" in fields

    def test_domain_required_fields_family(self):
        """Test domain phase required fields for family_law."""
        fields = get_required_fields("domain", "family_law")
        assert "state" in fields
        assert "case_type" in fields

    def test_unknown_phase_returns_empty(self):
        """Test unknown phase returns empty list."""
        fields = get_required_fields("unknown_phase")
        assert fields == []


class TestGetPhaseFields:
    """Tests for get_phase_fields."""

    def test_contact_fields(self):
        """Test contact phase fields."""
        fields = get_phase_fields("contact")
        assert len(fields) == 4
        names = [f.name for f in fields]
        assert "full_name" in names
        assert "email" in names

    def test_classification_fields(self):
        """Test classification phase fields."""
        fields = get_phase_fields("classification")
        assert len(fields) == 3
        names = [f.name for f in fields]
        assert "issue_summary" in names
        assert "legal_domain" in names

    def test_domain_fields_landlord(self):
        """Test domain phase fields for landlord_tenant."""
        fields = get_phase_fields("domain", "landlord_tenant")
        names = [f.name for f in fields]
        assert "state" in names
        assert "deposit_amount" in names
        assert "has_written_lease" in names

    def test_domain_fields_without_domain(self):
        """Test domain phase without domain returns empty."""
        fields = get_phase_fields("domain")
        assert fields == []


class TestGetFieldRequirements:
    """Tests for get_field_requirements."""

    def test_email_field_requirements(self):
        """Test email field requirements."""
        req = get_field_requirements("email", "contact")
        assert req["name"] == "email"
        assert req["type"] == "str"
        assert req["required"] is True
        assert req["extraction_hint"] == "look for @ symbol"

    def test_preferred_contact_requirements(self):
        """Test preferred_contact field requirements."""
        req = get_field_requirements("preferred_contact", "contact")
        assert req["name"] == "preferred_contact"
        assert req["type"] == "enum"
        assert req["enum_values"] == ["email", "phone", "sms"]

    def test_domain_field_requirements(self):
        """Test domain field requirements."""
        req = get_field_requirements("deposit_amount", "domain", "landlord_tenant")
        assert req["name"] == "deposit_amount"
        assert req["type"] == "float"
        assert req["required"] is True

    def test_unknown_field_returns_empty(self):
        """Test unknown field returns empty dict."""
        req = get_field_requirements("unknown_field", "contact")
        assert req == {}


class TestGetNextQuestion:
    """Tests for get_next_question."""

    def test_first_question(self):
        """Test first question for empty state."""
        state = create_initial_state("test-123")
        state["missing_fields"] = ["full_name", "email", "phone", "preferred_contact"]
        question = get_next_question(state)
        assert question is not None
        assert "name" in question.lower()

    def test_question_after_name(self):
        """Test question after name is collected."""
        state = create_initial_state("test-123")
        state["contact_data"] = {"full_name": "John Smith"}
        state["missing_fields"] = ["email", "phone", "preferred_contact"]
        question = get_next_question(state)
        assert question is not None
        assert "email" in question.lower()

    def test_no_question_when_complete(self):
        """Test no question when all fields complete."""
        state = create_initial_state("test-123")
        state["contact_data"] = {
            "full_name": "John Smith",
            "email": "john@test.com",
            "phone": "+1234567890",
            "preferred_contact": "email",
        }
        state["missing_fields"] = []
        question = get_next_question(state)
        assert question is None


class TestGetFieldExtractionHints:
    """Tests for get_field_extraction_hints."""

    def test_contact_hints(self):
        """Test contact phase extraction hints."""
        hints = get_field_extraction_hints("contact")
        assert "email" in hints
        assert hints["email"] == "look for @ symbol"

    def test_domain_hints(self):
        """Test domain phase hints are empty if none defined."""
        hints = get_field_extraction_hints("domain", "landlord_tenant")
        assert isinstance(hints, dict)


class TestIsFieldValidForPhase:
    """Tests for is_field_valid_for_phase."""

    def test_valid_contact_field(self):
        """Test valid contact field."""
        assert is_field_valid_for_phase("full_name", "contact") is True

    def test_invalid_contact_field(self):
        """Test invalid contact field."""
        assert is_field_valid_for_phase("deposit_amount", "contact") is False

    def test_valid_domain_field(self):
        """Test valid domain field."""
        assert (
            is_field_valid_for_phase("deposit_amount", "domain", "landlord_tenant")
            is True
        )

    def test_domain_field_without_domain(self):
        """Test domain field check without domain."""
        assert is_field_valid_for_phase("deposit_amount", "domain") is False
