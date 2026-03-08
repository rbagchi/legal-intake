"""Tests for phone normalization in review classifier."""

import pytest

from legal_intake.llm.review_classifier import extract_phone_digits, is_phone_field


class TestPhoneNormalization:
    """Tests for phone normalization functions."""

    def test_phone_normalization(self):
        """Test extracting digits from phone number."""
        result = extract_phone_digits("555-123-4567")
        assert result == "5551234567"

    def test_phone_with_parentheses(self):
        """Test phone with parentheses."""
        result = extract_phone_digits("(555) 123-4567")
        assert result == "5551234567"

    def test_phone_with_spaces(self):
        """Test phone with spaces."""
        result = extract_phone_digits("555 123 4567")
        assert result == "5551234567"

    def test_non_phone_returns_none(self):
        """Test non-phone field returns None."""
        result = extract_phone_digits("test@example.com")
        assert result is None

    def test_is_phone_field_phone(self):
        """Test phone field detection."""
        assert is_phone_field("phone") is True

    def test_is_phone_field_mobile(self):
        """Test mobile field detection."""
        assert is_phone_field("mobile") is True

    def test_is_phone_field_tel(self):
        """Test tel field detection."""
        assert is_phone_field("tel") is True

    def test_is_phone_field_home_phone(self):
        """Test home_phone field detection."""
        assert is_phone_field("home_phone") is True

    def test_is_phone_field_email(self):
        """Test non-phone field returns False."""
        assert is_phone_field("email") is False

    def test_is_phone_field_name(self):
        """Test name field returns False."""
        assert is_phone_field("full_name") is False
