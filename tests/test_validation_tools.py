"""Tests for validation tools."""

from legal_intake.tools.validation_tools import (
    get_validation_errors,
    sanitize_field_value,
    validate_contact_data,
    validate_domain_data,
    validate_field_value,
    validate_issue_data,
)


class TestValidateFieldValue:
    """Tests for validate_field_value."""

    def test_valid_email(self):
        """Test valid email validation."""
        is_valid, error = validate_field_value("email", "test@example.com")
        assert is_valid is True
        assert error == ""

    def test_invalid_email(self):
        """Test invalid email validation."""
        is_valid, error = validate_field_value("email", "not-an-email")
        assert is_valid is False
        assert "Invalid email" in error

    def test_valid_phone(self):
        """Test valid phone validation."""
        is_valid, error = validate_field_value("phone", "+1234567890")
        assert is_valid is True

    def test_short_phone(self):
        """Test short phone validation."""
        is_valid, error = validate_field_value("phone", "123")
        assert is_valid is False
        assert "too short" in error

    def test_valid_full_name(self):
        """Test valid full name validation."""
        is_valid, error = validate_field_value("full_name", "John Smith")
        assert is_valid is True

    def test_single_name(self):
        """Test single name fails validation."""
        is_valid, error = validate_field_value("full_name", "John")
        assert is_valid is False
        assert "full name" in error.lower()

    def test_valid_preferred_contact(self):
        """Test valid preferred contact."""
        is_valid, error = validate_field_value("preferred_contact", "email")
        assert is_valid is True

    def test_invalid_preferred_contact(self):
        """Test invalid preferred contact."""
        is_valid, error = validate_field_value("preferred_contact", "fax")
        assert is_valid is False

    def test_valid_legal_domain(self):
        """Test valid legal domain."""
        is_valid, error = validate_field_value("legal_domain", "landlord_tenant")
        assert is_valid is True

    def test_invalid_legal_domain(self):
        """Test invalid legal domain."""
        is_valid, error = validate_field_value("legal_domain", "not_a_domain")
        assert is_valid is False

    def test_valid_state(self):
        """Test valid US state."""
        is_valid, error = validate_field_value("state", "California")
        assert is_valid is True

    def test_invalid_state(self):
        """Test invalid US state."""
        is_valid, error = validate_field_value("state", "NotAState")
        assert is_valid is False

    def test_valid_deposit_amount(self):
        """Test valid deposit amount."""
        is_valid, error = validate_field_value("deposit_amount", 1500.0)
        assert is_valid is True

    def test_string_deposit_amount(self):
        """Test string deposit amount."""
        is_valid, error = validate_field_value("deposit_amount", "$1,500")
        assert is_valid is True

    def test_negative_deposit(self):
        """Test negative deposit fails."""
        is_valid, error = validate_field_value("deposit_amount", -500)
        assert is_valid is False

    def test_boolean_field(self):
        """Test boolean field validation."""
        is_valid, error = validate_field_value("has_written_lease", True)
        assert is_valid is True

        is_valid, error = validate_field_value("has_written_lease", False)
        assert is_valid is True

    def test_non_boolean_field(self):
        """Test non-boolean fails for boolean field."""
        is_valid, error = validate_field_value("has_written_lease", "yes")
        assert is_valid is False

    def test_none_value(self):
        """Test None value fails."""
        is_valid, error = validate_field_value("email", None)
        assert is_valid is False


class TestValidateContactData:
    """Tests for validate_contact_data."""

    def test_valid_contact_data(self):
        """Test valid contact data."""
        data = {
            "full_name": "John Smith",
            "email": "john@test.com",
            "phone": "+1-234-567-8900",
            "preferred_contact": "email",
        }
        is_valid, errors = validate_contact_data(data)
        assert is_valid is True
        assert errors == {}

    def test_missing_required_field(self):
        """Test missing required field."""
        data = {
            "full_name": "John Smith",
            "email": "john@test.com",
        }
        is_valid, errors = validate_contact_data(data)
        assert is_valid is False
        assert "phone" in errors

    def test_invalid_email_in_contact(self):
        """Test invalid email in contact data."""
        data = {
            "full_name": "John Smith",
            "email": "not-an-email",
            "phone": "+1234567890",
            "preferred_contact": "email",
        }
        is_valid, errors = validate_contact_data(data)
        assert is_valid is False
        assert "email" in errors


class TestValidateIssueData:
    """Tests for validate_issue_data."""

    def test_valid_issue_data(self):
        """Test valid issue data."""
        data = {
            "issue_summary": "Landlord won't return my deposit",
            "legal_domain": "landlord_tenant",
            "domain_confirmed": True,
        }
        is_valid, errors = validate_issue_data(data)
        assert is_valid is True
        assert errors == {}

    def test_missing_summary(self):
        """Test missing summary."""
        data = {
            "legal_domain": "landlord_tenant",
        }
        is_valid, errors = validate_issue_data(data)
        assert is_valid is False
        assert "issue_summary" in errors

    def test_invalid_domain(self):
        """Test invalid domain."""
        data = {
            "issue_summary": "My issue",
            "legal_domain": "not_a_domain",
        }
        is_valid, errors = validate_issue_data(data)
        assert is_valid is False
        assert "legal_domain" in errors


class TestValidateDomainData:
    """Tests for validate_domain_data."""

    def test_valid_landlord_tenant_data(self):
        """Test valid landlord tenant data."""
        data = {
            "state": "California",
            "deposit_amount": 1500.0,
        }
        is_valid, errors = validate_domain_data("landlord_tenant", data)
        assert is_valid is True
        assert errors == {}

    def test_valid_family_law_data(self):
        """Test valid family law data."""
        data = {
            "state": "New York",
            "case_type": "divorce",
        }
        is_valid, errors = validate_domain_data("family_law", data)
        assert is_valid is True

    def test_unknown_domain(self):
        """Test unknown domain."""
        data = {"state": "California"}
        is_valid, errors = validate_domain_data("unknown_domain", data)
        assert is_valid is False
        assert "domain" in errors

    def test_negative_deposit(self):
        """Test negative deposit in domain data."""
        data = {
            "state": "California",
            "deposit_amount": -500,
        }
        is_valid, errors = validate_domain_data("landlord_tenant", data)
        assert is_valid is False


class TestSanitizeFieldValue:
    """Tests for sanitize_field_value."""

    def test_sanitize_email(self):
        """Test email sanitization."""
        result = sanitize_field_value("email", "  TEST@example.com  ")
        assert result == "TEST@example.com"

    def test_sanitize_phone(self):
        """Test phone sanitization."""
        result = sanitize_field_value("phone", "(123) 456-7890")
        assert result == "+11234567890"

    def test_sanitize_phone_with_plus(self):
        """Test phone with plus."""
        result = sanitize_field_value("phone", "+1234567890")
        assert result == "+1234567890"

    def test_sanitize_state(self):
        """Test state sanitization."""
        result = sanitize_field_value("state", "california")
        assert result == "California"

    def test_sanitize_deposit_amount_string(self):
        """Test deposit amount string sanitization."""
        result = sanitize_field_value("deposit_amount", "$1,500")
        assert result == 1500.0

    def test_sanitize_boolean_string(self):
        """Test boolean string sanitization."""
        result = sanitize_field_value("has_written_lease", "yes")
        assert result is True

        result = sanitize_field_value("has_written_lease", "no")
        assert result is False

    def test_sanitize_none(self):
        """Test None sanitization."""
        result = sanitize_field_value("email", None)
        assert result is None


class TestGetValidationErrors:
    """Tests for get_validation_errors."""

    def test_empty_state(self):
        """Test empty state has no errors."""
        errors = get_validation_errors({})
        assert errors == {}

    def test_state_with_invalid_contact(self):
        """Test state with invalid contact data."""
        state = {
            "contact_data": {
                "email": "invalid",
            }
        }
        errors = get_validation_errors(state)
        assert "email" in errors

    def test_state_with_valid_contact(self):
        """Test state with valid contact data."""
        state = {
            "contact_data": {
                "full_name": "John Smith",
                "email": "john@test.com",
                "phone": "+1234567890",
                "preferred_contact": "email",
            }
        }
        errors = get_validation_errors(state)
        assert "email" not in errors
