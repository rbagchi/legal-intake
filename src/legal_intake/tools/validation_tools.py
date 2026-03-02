"""Validation tools for agent data validation.

Tools that validate extracted data against schemas:
- Validate contact data
- Validate issue data
- Validate domain-specific data
- Field-level validation
"""

import logging
import re
from typing import Any

from legal_intake.schemas.contact import ContactInfo
from legal_intake.schemas.domain_data import (
    DOMAIN_SCHEMA_MAP,
)
from legal_intake.schemas.legal_issue import LegalDomain, LegalIssue

logger = logging.getLogger(__name__)

EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
PHONE_PATTERN = re.compile(r"^\+?[1-9]\d{1,14}$")
US_STATES = {
    "alabama",
    "alaska",
    "arizona",
    "arkansas",
    "california",
    "colorado",
    "connecticut",
    "delaware",
    "florida",
    "georgia",
    "hawaii",
    "idaho",
    "illinois",
    "indiana",
    "iowa",
    "kansas",
    "kentucky",
    "louisiana",
    "maine",
    "maryland",
    "massachusetts",
    "michigan",
    "minnesota",
    "mississippi",
    "missouri",
    "montana",
    "nebraska",
    "nevada",
    "new hampshire",
    "new jersey",
    "new mexico",
    "new york",
    "north carolina",
    "north dakota",
    "ohio",
    "oklahoma",
    "oregon",
    "pennsylvania",
    "rhode island",
    "south carolina",
    "south dakota",
    "tennessee",
    "texas",
    "utah",
    "vermont",
    "virginia",
    "washington",
    "west virginia",
    "wisconsin",
    "wyoming",
}

BOOLEAN_FIELDS = {
    "domain_confirmed",
    "children_involved",
    "still_employed",
    "insurance_involved",
}


def _validate_email(value: Any) -> tuple[bool, str]:
    """Validate email field."""
    if not isinstance(value, str):
        return False, "Email must be a string"
    if not EMAIL_PATTERN.match(value):
        return False, f"Invalid email format: {value}"
    return True, ""


def _validate_phone(value: Any) -> tuple[bool, str]:
    """Validate phone field."""
    if not isinstance(value, str):
        return False, "Phone must be a string"
    digits = re.sub(r"[^\d]", "", value)
    if len(digits) < 10:
        return False, f"Phone number too short: {value}"
    return True, ""


def _validate_full_name(value: Any) -> tuple[bool, str]:
    """Validate full_name field."""
    if not isinstance(value, str):
        return False, "Name must be a string"
    if len(value.strip()) < 2:
        return False, "Name must be at least 2 characters"
    if len(value.split()) < 2:
        return False, "Please provide full name (first and last)"
    return True, ""


def _validate_preferred_contact(value: Any) -> tuple[bool, str]:
    """Validate preferred_contact field."""
    valid_values = {"email", "phone", "sms"}
    if value not in valid_values:
        return False, f"Invalid contact method: {value}. Use: {valid_values}"
    return True, ""


def _validate_legal_domain(value: Any) -> tuple[bool, str]:
    """Validate legal_domain field."""
    valid_domains = {d.value for d in LegalDomain}
    if value not in valid_domains:
        return False, f"Invalid domain: {value}. Valid: {valid_domains}"
    return True, ""


def _validate_state(value: Any) -> tuple[bool, str]:
    """Validate state field."""
    if not isinstance(value, str):
        return False, "State must be a string"
    if value.lower() not in US_STATES:
        return False, f"Invalid US state: {value}"
    return True, ""


def _validate_deposit_amount(value: Any) -> tuple[bool, str]:
    """Validate deposit_amount field."""
    if isinstance(value, str):
        try:
            value = float(value.replace(",", "").replace("$", ""))
        except ValueError:
            return False, f"Invalid deposit amount: {value}"
    if not isinstance(value, (int, float)):
        return False, "Deposit amount must be a number"
    if value <= 0:
        return False, "Deposit amount must be positive"
    return True, ""


def _validate_boolean_field(field_name: str, value: Any) -> tuple[bool, str]:
    """Validate boolean fields."""
    if not isinstance(value, bool):
        return False, f"{field_name} must be true or false"
    return True, ""


FIELD_VALIDATORS: dict[str, Any] = {
    "email": _validate_email,
    "phone": _validate_phone,
    "full_name": _validate_full_name,
    "preferred_contact": _validate_preferred_contact,
    "legal_domain": _validate_legal_domain,
    "state": _validate_state,
    "deposit_amount": _validate_deposit_amount,
}


def validate_field_value(field_name: str, value: Any, phase: str = "contact") -> tuple[bool, str]:
    """Validate a single field value.

    Args:
        field_name: Name of the field
        value: Value to validate
        phase: Current phase for context

    Returns:
        Tuple of (is_valid, error_message)
    """
    if value is None:
        return False, f"{field_name} is required"

    if field_name in FIELD_VALIDATORS:
        return FIELD_VALIDATORS[field_name](value)

    if field_name.startswith("has_") or field_name in BOOLEAN_FIELDS:
        return _validate_boolean_field(field_name, value)

    return True, ""


def validate_contact_data(data: dict[str, Any]) -> tuple[bool, dict[str, str]]:
    """Validate contact data against ContactInfo schema.

    Args:
        data: Contact data dict

    Returns:
        Tuple of (is_valid, errors_dict)
    """
    errors: dict[str, str] = {}

    required_fields = ["full_name", "email", "phone", "preferred_contact"]
    for field in required_fields:
        if field not in data or data[field] is None:
            errors[field] = f"{field} is required"
            continue

        is_valid, error = validate_field_value(field, data[field], "contact")
        if not is_valid:
            errors[field] = error

    if errors:
        return False, errors

    try:
        ContactInfo.model_validate(data)
        return True, {}
    except Exception as e:
        return False, {"_schema": str(e)}


def validate_issue_data(data: dict[str, Any]) -> tuple[bool, dict[str, str]]:
    """Validate issue classification data.

    Args:
        data: Issue data dict

    Returns:
        Tuple of (is_valid, errors_dict)
    """
    errors: dict[str, str] = {}

    if "issue_summary" not in data or not data.get("issue_summary"):
        errors["issue_summary"] = "Issue summary is required"

    if "legal_domain" in data:
        is_valid, error = validate_field_value(
            "legal_domain", data["legal_domain"], "classification"
        )
        if not is_valid:
            errors["legal_domain"] = error

    if "domain_confirmed" in data:
        is_valid, error = validate_field_value(
            "domain_confirmed", data["domain_confirmed"], "classification"
        )
        if not is_valid:
            errors["domain_confirmed"] = error

    if errors:
        return False, errors

    try:
        LegalIssue.model_validate(data)
        return True, {}
    except Exception as e:
        return False, {"_schema": str(e)}


def validate_domain_data(domain: str, data: dict[str, Any]) -> tuple[bool, dict[str, str]]:
    """Validate domain-specific data.

    Args:
        domain: Legal domain name
        data: Domain data dict

    Returns:
        Tuple of (is_valid, errors_dict)
    """
    errors: dict[str, str] = {}

    schema_class = DOMAIN_SCHEMA_MAP.get(domain)
    if not schema_class:
        return False, {"domain": f"Unknown domain: {domain}"}

    for field, value in data.items():
        is_valid, error = validate_field_value(field, value, "domain")
        if not is_valid:
            errors[field] = error

    if errors:
        return False, errors

    try:
        schema_class.model_validate(data)
        return True, {}
    except Exception as e:
        return False, {"_schema": str(e)}


def get_validation_errors(state: dict[str, Any]) -> dict[str, str]:
    """Get all validation errors for current state.

    Args:
        state: Current conversation state

    Returns:
        Dict of field -> error message
    """
    errors: dict[str, str] = {}

    contact_data = state.get("contact_data", {})
    if contact_data:
        is_valid, contact_errors = validate_contact_data(contact_data)
        errors.update(contact_errors)

    issue_data = state.get("issue_data", {})
    if issue_data:
        is_valid, issue_errors = validate_issue_data(issue_data)
        errors.update(issue_errors)

    domain_data = state.get("domain_data", {})
    domain = state.get("issue_data", {}).get("legal_domain", "")
    if domain_data and domain:
        is_valid, domain_errors = validate_domain_data(domain, domain_data)
        errors.update(domain_errors)

    return errors


def _sanitize_boolean(value: Any) -> bool | None:
    """Sanitize boolean values from various formats."""
    if isinstance(value, str):
        lower = value.lower()
        if lower in {"yes", "true", "y", "1"}:
            return True
        if lower in {"no", "false", "n", "0"}:
            return False
    return bool(value) if value is not None else None


def _sanitize_string_field(value: Any) -> Any:
    """Sanitize simple string fields."""
    return str(value).strip() if value else None


def _sanitize_phone(value: Any) -> str:
    """Sanitize phone number."""
    digits = re.sub(r"[^\d+]", "", str(value))
    if not digits.startswith("+"):
        digits = "+1" + digits if len(digits) == 10 else "+" + digits
    return digits


def _sanitize_state(value: Any) -> str:
    """Sanitize state field."""
    return str(value).strip().title()


def _sanitize_deposit_amount(value: Any) -> float | Any:
    """Sanitize deposit amount."""
    if isinstance(value, str):
        value = value.replace(",", "").replace("$", "")
        try:
            return float(value)
        except ValueError:
            return value
    return float(value) if isinstance(value, (int, float)) else value


SANITIZER_BOOLEAN_FIELDS = {
    "domain_confirmed",
    "children_involved",
    "still_employed",
    "insurance_involved",
}

SANITIZER_STRING_FIELDS = {"email", "full_name", "preferred_contact"}

SANITIZERS: dict[str, Any] = {
    "phone": _sanitize_phone,
    "state": _sanitize_state,
    "deposit_amount": _sanitize_deposit_amount,
}


def sanitize_field_value(field_name: str, value: Any) -> Any:
    """Sanitize a field value for storage.

    Args:
        field_name: Name of the field
        value: Value to sanitize

    Returns:
        Sanitized value
    """
    if value is None:
        return None

    if field_name in SANITIZER_STRING_FIELDS:
        return _sanitize_string_field(value)

    if field_name in SANITIZERS:
        return SANITIZERS[field_name](value)

    if field_name.startswith("has_") or field_name in SANITIZER_BOOLEAN_FIELDS:
        result = _sanitize_boolean(value)
        logger.debug(f"Sanitized boolean field {field_name}: {value!r} -> {result!r}")
        return result

    return value
