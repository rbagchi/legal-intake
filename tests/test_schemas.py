"""Tests for schema validation."""

import pytest
from pydantic import ValidationError

from legal_intake.llm.schemas import ReviewConfirmationClassification
from legal_intake.schemas import (
    ContactInfo,
    FieldConfig,
    LegalDomain,
    LegalIntake,
    LegalIssue,
    get_domain_config,
    get_phase_config,
)


class TestContactInfo:
    """Tests for ContactInfo schema."""

    def test_valid_contact_info(self):
        """Test creating valid contact info."""
        contact = ContactInfo(
            full_name="John Smith",
            email="john@example.com",
            phone="+14155551234",
            preferred_contact="email",
        )
        assert contact.full_name == "John Smith"
        assert contact.email == "john@example.com"
        assert contact.preferred_contact == "email"

    def test_invalid_email(self):
        """Test that invalid email raises validation error."""
        with pytest.raises(ValidationError):
            ContactInfo(
                full_name="John Smith",
                email="not-an-email",
                phone="+14155551234",
            )

    def test_invalid_phone(self):
        """Test that invalid phone raises validation error."""
        with pytest.raises(ValidationError):
            ContactInfo(
                full_name="John Smith",
                email="john@example.com",
                phone="123",
            )

    def test_invalid_preferred_contact(self):
        """Test that invalid preferred contact raises error."""
        with pytest.raises(ValidationError):
            ContactInfo(
                full_name="John Smith",
                email="john@example.com",
                phone="+14155551234",
                preferred_contact="fax",
            )

    def test_phone_format(self):
        """Test phone number accepts valid formats."""
        contact = ContactInfo(
            full_name="John Smith",
            email="john@example.com",
            phone="+14155551234",
        )
        assert contact.phone is not None


class TestLegalIssue:
    """Tests for LegalIssue schema."""

    def test_valid_legal_issue(self):
        """Test creating valid legal issue."""
        issue = LegalIssue(
            issue_summary="Landlord withholding deposit",
            legal_domain=LegalDomain.LANDLORD_TENANT,
            domain_confirmed=True,
        )
        assert issue.legal_domain == LegalDomain.LANDLORD_TENANT
        assert issue.domain_confirmed is True

    def test_domain_enum_values(self):
        """Test all domain enum values are valid."""
        domains = [
            LegalDomain.LANDLORD_TENANT,
            LegalDomain.FAMILY_LAW,
            LegalDomain.PERSONAL_INJURY,
            LegalDomain.EMPLOYMENT_LAW,
            LegalDomain.CONTRACT_LAW,
            LegalDomain.CONSUMER_LEGAL,
            LegalDomain.IMMIGRATION,
            LegalDomain.CRIMINAL_DEFENSE,
            LegalDomain.PRODUCT_LIABILITY,
            LegalDomain.INSURANCE,
        ]
        assert len(domains) == 10

    def test_invalid_domain(self):
        """Test that invalid domain raises error."""
        with pytest.raises(ValidationError):
            LegalIssue(
                issue_summary="Test issue",
                legal_domain="invalid_domain",
            )


class TestLegalIntake:
    """Tests for LegalIntake schema."""

    def test_empty_intake(self):
        """Test creating empty intake."""
        intake = LegalIntake(session_id="test-123")
        assert intake.session_id == "test-123"
        assert intake.contact is None
        assert intake.issue is None
        assert intake.is_complete() is False

    def test_partial_intake(self):
        """Test creating intake with contact only."""
        contact = ContactInfo(
            full_name="John Smith",
            email="john@example.com",
            phone="+14155551234",
        )
        intake = LegalIntake(session_id="test-123", contact=contact)
        assert intake.contact is not None
        assert intake.is_complete() is False

    def test_complete_intake(self):
        """Test creating complete intake."""
        contact = ContactInfo(
            full_name="John Smith",
            email="john@example.com",
            phone="+14155551234",
        )
        issue = LegalIssue(
            issue_summary="Test issue",
            legal_domain=LegalDomain.LANDLORD_TENANT,
            domain_confirmed=True,
        )
        intake = LegalIntake(
            session_id="test-123",
            contact=contact,
            issue=issue,
            domain_data={"state": "California"},
        )
        assert intake.is_complete() is True


class TestAgentConfig:
    """Tests for agent configuration."""

    def test_get_contact_phase_config(self):
        """Test getting contact phase config."""
        config = get_phase_config("contact")
        assert config is not None
        assert config.name == "contact"
        assert len(config.fields) == 4
        assert config.fields[0].name == "full_name"

    def test_get_classification_phase_config(self):
        """Test getting classification phase config."""
        config = get_phase_config("classification")
        assert config is not None
        assert config.name == "classification"
        assert len(config.fields) == 3

    def test_get_domain_config(self):
        """Test getting domain-specific config."""
        config = get_domain_config("landlord_tenant")
        assert config is not None
        assert config.domain == "landlord_tenant"
        assert config.pre_extract is True

    def test_missing_phase_config(self):
        """Test getting missing phase config."""
        config = get_phase_config("nonexistent")
        assert config is None

    def test_field_config_defaults(self):
        """Test field config defaults."""
        field = FieldConfig(
            name="test_field",
            description="Test field",
            question="Test question?",
        )
        assert field.required is True
        assert field.type == "str"
        assert field.enum_values is None


class TestReviewConfirmationClassification:
    """Tests for ReviewConfirmationClassification schema."""

    def test_affirmative_response(self):
        """Test creating affirmative classification."""
        cls = ReviewConfirmationClassification(is_affirmative=True)
        assert cls.is_affirmative is True
        assert cls.corrections is None
        assert cls.needs_clarification is False

    def test_negative_with_corrections(self):
        """Test classification with corrections."""
        cls = ReviewConfirmationClassification(
            is_affirmative=False,
            corrections={"email": "new@test.com", "phone": "555-9999"},
        )
        assert cls.is_affirmative is False
        assert cls.corrections is not None
        assert cls.corrections["email"] == "new@test.com"

    def test_needs_clarification(self):
        """Test classification needing clarification."""
        cls = ReviewConfirmationClassification(
            is_affirmative=False,
            needs_clarification=True,
        )
        assert cls.needs_clarification is True
        assert cls.is_affirmative is False

    def test_defaults(self):
        """Test default values."""
        cls = ReviewConfirmationClassification(is_affirmative=True)
        assert cls.corrections is None
        assert cls.needs_clarification is False
