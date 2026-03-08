"""Tests for phase fields module."""

import pytest

from legal_intake.llm.phase_fields import get_fields_for_phase


class TestGetFieldsForPhase:
    """Tests for get_fields_for_phase function."""

    def test_contact_fields(self):
        """Test contact phase returns expected fields."""
        fields = get_fields_for_phase("contact")

        assert "full_name" in fields
        assert "email" in fields
        assert "phone" in fields
        assert "preferred_contact" in fields

    def test_classification_fields(self):
        """Test classification phase returns expected fields."""
        fields = get_fields_for_phase("classification")

        assert "issue_summary" in fields
        assert "legal_domain" in fields

    def test_domain_fields_default(self):
        """Test domain phase uses default domain."""
        fields = get_fields_for_phase("domain")

        # Should have at least 'state' field
        assert "state" in fields

    def test_domain_fields_specific_domain(self):
        """Test domain phase with specific domain."""
        fields = get_fields_for_phase("domain", "landlord_tenant")

        assert "state" in fields

    def test_review_fields_includes_all(self):
        """Test review phase includes fields from all phases."""
        fields = get_fields_for_phase("review")

        # Should include contact + classification + domain fields
        assert "full_name" in fields
        assert "issue_summary" in fields
        assert len(fields) > 5

    def test_unknown_phase_returns_empty(self):
        """Test unknown phase returns empty list."""
        fields = get_fields_for_phase("unknown_phase")

        assert fields == []
