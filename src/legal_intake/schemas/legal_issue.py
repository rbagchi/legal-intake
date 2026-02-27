"""Legal issue classification schema."""

from enum import StrEnum

from pydantic import BaseModel, Field


class LegalDomain(StrEnum):
    """Supported legal domains."""

    LANDLORD_TENANT = "landlord_tenant"
    FAMILY_LAW = "family_law"
    PERSONAL_INJURY = "personal_injury"
    EMPLOYMENT_LAW = "employment_law"
    CONTRACT_LAW = "contract_law"
    CONSUMER_LEGAL = "consumer_legal"
    IMMIGRATION = "immigration"
    CRIMINAL_DEFENSE = "criminal_defense"
    PRODUCT_LIABILITY = "product_liability"
    INSURANCE = "insurance"


DOMAIN_KEYWORDS: dict[LegalDomain, list[str]] = {
    LegalDomain.LANDLORD_TENANT: [
        "landlord",
        "tenant",
        "lease",
        "eviction",
        "security deposit",
        "rent",
        "apartment",
        "housing",
        "landlord/tenant",
    ],
    LegalDomain.FAMILY_LAW: [
        "divorce",
        "custody",
        "child support",
        "alimony",
        "marriage",
        "family",
        "adoption",
        "guardianship",
    ],
    LegalDomain.PERSONAL_INJURY: [
        "injury",
        "accident",
        "slip",
        "fall",
        "negligence",
        "compensation",
        "hurt",
        "injured",
    ],
    LegalDomain.EMPLOYMENT_LAW: [
        "employment",
        "wage",
        "salary",
        "termination",
        "discrimination",
        "harassment",
        "overtime",
        "employee",
        "employer",
    ],
    LegalDomain.CONTRACT_LAW: [
        "contract",
        "agreement",
        "breach",
        "obligation",
        "terms",
        "signed",
        "agreed",
    ],
    LegalDomain.CONSUMER_LEGAL: [
        "consumer",
        "refund",
        "product",
        "warranty",
        "scam",
        "fraud",
        "contractor",
    ],
    LegalDomain.IMMIGRATION: [
        "immigration",
        "visa",
        "citizenship",
        "deportation",
        "green card",
        "asylum",
        "immigrant",
    ],
    LegalDomain.CRIMINAL_DEFENSE: [
        "criminal",
        "arrest",
        "charges",
        "defense",
        "crime",
        "felony",
        "misdemeanor",
        "police",
    ],
    LegalDomain.PRODUCT_LIABILITY: [
        "product liability",
        "defective",
        "malfunction",
        "recall",
        "dangerous product",
    ],
    LegalDomain.INSURANCE: [
        "insurance",
        "claim",
        "coverage",
        "policy",
        "denied",
        "benefits",
    ],
}


class LegalIssue(BaseModel):
    """Legal issue classification."""

    issue_summary: str = Field(description="Brief summary of the legal issue")
    legal_domain: LegalDomain = Field(description="Classified legal domain")
    domain_confirmed: bool = Field(
        default=False, description="Whether user confirmed the domain"
    )
