"""Domain-specific data schemas for legal intake."""

from typing import Any

from pydantic import BaseModel, Field


class LandlordTenantData(BaseModel):
    """Data specific to landlord/tenant cases."""

    state: str = Field(description="State where the property is located")
    deposit_amount: float = Field(description="Security deposit amount")
    move_out_date: str | None = Field(default=None, description="When tenant moved out")
    has_written_lease: bool | None = Field(
        default=None, description="Whether there was a written lease"
    )
    has_checklist: bool | None = Field(default=None, description="Whether move-in checklist exists")
    has_photos: bool | None = Field(default=None, description="Whether photos exist")
    landlord_communicating: bool | None = Field(
        default=None, description="Whether landlord is responding"
    )


class FamilyLawData(BaseModel):
    """Data specific to family law cases."""

    state: str = Field(description="State where case would be filed")
    case_type: str = Field(description="Type of family law case (divorce, custody, etc.)")
    children_involved: bool | None = Field(
        default=None, description="Whether children are involved"
    )
    previous_court_orders: bool | None = Field(
        default=None, description="Whether existing court orders exist"
    )


class PersonalInjuryData(BaseModel):
    """Data specific to personal injury cases."""

    state: str = Field(description="State where incident occurred")
    incident_date: str | None = Field(default=None, description="Date of incident")
    injury_type: str | None = Field(default=None, description="Type of injury")
    insurance_involved: bool | None = Field(
        default=None, description="Whether insurance is involved"
    )


class EmploymentLawData(BaseModel):
    """Data specific to employment law cases."""

    state: str = Field(description="State where employment occurred")
    employer_name: str | None = Field(default=None, description="Name of employer")
    issue_type: str | None = Field(default=None, description="Type of employment issue")
    still_employed: bool | None = Field(default=None, description="Whether still employed")


class AutoInsuranceData(BaseModel):
    """Data specific to auto insurance cases."""

    state: str = Field(description="State where accident occurred")
    accident_date: str | None = Field(default=None, description="Date of accident")
    accident_type: str | None = Field(default=None, description="Type of accident")
    vehicle_description: str | None = Field(default=None, description="Description of vehicle")
    other_parties: str | None = Field(default=None, description="Number of other parties")
    at_fault_insurance: str | None = Field(
        default=None, description="Insurance status of at-fault party"
    )
    injuries_reported: bool | None = Field(default=None, description="Were injuries reported")
    police_report_filed: bool | None = Field(default=None, description="Police report filed")


DOMAIN_SCHEMA_MAP: dict[str, type[BaseModel]] = {
    "landlord_tenant": LandlordTenantData,
    "family_law": FamilyLawData,
    "personal_injury": PersonalInjuryData,
    "employment_law": EmploymentLawData,
    "auto_insurance": AutoInsuranceData,
}


def get_domain_schema(domain: str) -> type[BaseModel] | None:
    """Get the appropriate schema class for a domain."""
    return DOMAIN_SCHEMA_MAP.get(domain)


class DomainData(BaseModel):
    """Container for domain-specific data."""

    domain: str = Field(description="Legal domain")
    data: dict[str, Any] = Field(default_factory=dict, description="Domain-specific fields")
