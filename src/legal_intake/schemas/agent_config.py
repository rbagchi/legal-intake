"""Agent configuration - decoupled from domain specifics.

Each interview phase is configurable with:
- Target schema (Pydantic model)
- System prompt
- Questions to ask
- Validation rules

Domain classification is delegated to LLM, not string matching.
DumbLLM uses simple matching for tests only.
"""

from pydantic import BaseModel, Field, create_model

FIELD_TYPE_MAP: dict[str, type] = {
    "str": str,
    "string": str,
    "bool": bool,
    "boolean": bool,
    "int": int,
    "integer": int,
    "float": float,
}


class DomainDescription(BaseModel):
    """Description of a legal domain for LLM classification."""

    name: str = Field(description="Domain identifier")
    display_name: str = Field(description="Human-readable name")
    summary: str = Field(description="Brief description for LLM classification")
    keywords: list[str] = Field(default_factory=list, description="Keywords for DumbLLM fallback")


class FieldConfig(BaseModel):
    """Configuration for a single field in an interview phase."""

    name: str = Field(description="Field name in schema")
    description: str = Field(description="Human-readable description")
    question: str = Field(description="Question to ask user")
    required: bool = Field(default=True, description="Whether field is required")
    type: str = Field(default="str", description="Field type (str, int, float, bool, enum)")
    enum_values: list[str] | None = Field(default=None, description="Valid values if type is enum")
    extraction_hint: str | None = Field(
        default=None, description="Hint for extracting from free text"
    )


class PhaseConfig(BaseModel):
    """Configuration for an interview phase."""

    name: str = Field(description="Phase name (contact, classification, domain)")
    system_prompt: str = Field(description="System prompt for the agent")
    fields: list[FieldConfig] = Field(description="Fields to collect in this phase")
    confirmation_prompt: str = Field(
        default="Please review the information above. Would you like to revise anything?",
        description="Prompt for confirmation",
    )
    revision_prompt: str = Field(
        default="What would you like to revise?",
        description="Prompt when user wants to revise",
    )

    def build_schema(self) -> type[BaseModel]:
        """Build a Pydantic model from field definitions."""
        field_defs: dict = {}
        for f in self.fields:
            field_type = FIELD_TYPE_MAP.get(f.type, str)
            field_defs[f.name] = (field_type | None, Field(default=None, description=f.description))
        model_name = f"{self.name.capitalize()}Extraction"
        return create_model(model_name, __config__={"extra": "forbid"}, **field_defs)


class DomainPhaseConfig(BaseModel):
    """Configuration for domain-specific phase."""

    domain: str = Field(description="Legal domain")
    system_prompt: str = Field(description="System prompt for domain agent")
    fields: list[FieldConfig] = Field(description="Domain-specific fields")
    pre_extract: bool = Field(
        default=True, description="Whether to extract from prior conversation"
    )

    def build_schema(self) -> type[BaseModel]:
        """Build a Pydantic model from field definitions."""
        field_defs: dict = {}
        for f in self.fields:
            field_type = FIELD_TYPE_MAP.get(f.type, str)
            field_defs[f.name] = (field_type | None, Field(default=None, description=f.description))
        model_name = f"{self.domain.replace('_', ' ').title().replace(' ', '')}Extraction"
        return create_model(model_name, __config__={"extra": "forbid"}, **field_defs)


LEGAL_INTAKE_CONFIG: dict[str, PhaseConfig] = {
    "contact": PhaseConfig(
        name="contact",
        system_prompt=(
            "You are a friendly intake assistant collecting contact information. "
            "Be polite and professional. Ask one question at a time unless the user "
            "provides multiple answers. Confirm the information before proceeding. "
            "IMPORTANT: Extract exactly these fields: full_name, email, phone, preferred_contact."
        ),
        fields=[
            FieldConfig(
                name="full_name",
                description="Full name",
                question="May I have your full name?",
                required=True,
            ),
            FieldConfig(
                name="email",
                description="Email address",
                question="What is the best email to reach you?",
                required=True,
                type="str",
                extraction_hint="look for @ symbol",
            ),
            FieldConfig(
                name="phone",
                description="Phone number",
                question="What phone number should we use?",
                required=True,
                type="str",
                extraction_hint="10 digit US phone number",
            ),
            FieldConfig(
                name="preferred_contact",
                description="Preferred contact method",
                question="Do you prefer email, phone, or text message?",
                required=True,
                type="enum",
                enum_values=["email", "phone", "sms"],
            ),
        ],
    ),
    "classification": PhaseConfig(
        name="classification",
        system_prompt=(
            "You are a legal intake assistant classifying the client's issue. "
            "Listen to their description and identify the legal domain. "
            "Propose a classification and ask for confirmation. "
            "If the user disagrees, ask clarifying questions to reclassify. "
            "IMPORTANT: Extract exactly these fields: issue_summary (1-2 sentence summary) "
            "and legal_domain (MUST be one of: landlord_tenant, family_law, personal_injury, "
            "employment_law, contract_law, consumer_legal, immigration, criminal_defense, "
            "product_liability, insurance, auto_insurance). Use landlord_tenant for landlord."
        ),
        fields=[
            FieldConfig(
                name="issue_summary",
                description="Summary of legal issue",
                question="Can you briefly describe your legal issue?",
                required=True,
            ),
            FieldConfig(
                name="legal_domain",
                description="Legal domain classification",
                question=(
                    "Based on your description, this appears to be a {domain} "
                    "matter. Would you agree?"
                ),
                required=True,
                type="enum",
                enum_values=[
                    "landlord_tenant",
                    "family_law",
                    "personal_injury",
                    "employment_law",
                    "contract_law",
                    "consumer_legal",
                    "immigration",
                    "criminal_defense",
                    "product_liability",
                    "insurance",
                    "auto_insurance",
                ],
            ),
            FieldConfig(
                name="domain_confirmed",
                description="Domain confirmation",
                question="",
                required=True,
                type="bool",
            ),
        ],
    ),
}


DOMAIN_CONFIGS: dict[str, DomainPhaseConfig] = {
    "landlord_tenant": DomainPhaseConfig(
        domain="landlord_tenant",
        system_prompt=(
            "You are a legal intake assistant specializing in landlord/tenant matters. "
            "Collect information about the security deposit dispute. "
            "Extract any relevant details already mentioned and ask for missing information."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="State where property is located",
                question="Which state is the property located in?",
                required=True,
            ),
            FieldConfig(
                name="deposit_amount",
                description="Security deposit amount",
                question="What was the amount of your security deposit?",
                required=True,
                type="float",
            ),
            FieldConfig(
                name="move_out_date",
                description="Move-out date",
                question="How long has it been since you moved out?",
                required=False,
            ),
            FieldConfig(
                name="has_written_lease",
                description="Written lease exists",
                question="Do you have a written lease agreement?",
                required=False,
                type="bool",
            ),
            FieldConfig(
                name="has_checklist",
                description="Move-in checklist exists",
                question="Did you receive a move-in checklist when you signed the lease?",
                required=False,
                type="bool",
            ),
            FieldConfig(
                name="has_photos",
                description="Photos of unit condition",
                question="Do you have photos documenting the unit condition?",
                required=False,
                type="bool",
            ),
        ],
        pre_extract=True,
    ),
    "family_law": DomainPhaseConfig(
        domain="family_law",
        system_prompt=(
            "You are a legal intake assistant specializing in family law matters. "
            "Collect information about the family law case. "
            "Be sensitive and professional given the personal nature of these cases."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="State where case would be filed",
                question="Which state would the case be filed in?",
                required=True,
            ),
            FieldConfig(
                name="case_type",
                description="Type of family law case",
                question=(
                    "What type of family law matter is this "
                    "(divorce, custody, child support, etc.)?"
                ),
                required=True,
            ),
            FieldConfig(
                name="children_involved",
                description="Children involved",
                question="Are there children involved?",
                required=False,
                type="bool",
            ),
        ],
        pre_extract=True,
    ),
    "personal_injury": DomainPhaseConfig(
        domain="personal_injury",
        system_prompt=(
            "You are a legal intake assistant specializing in personal injury matters. "
            "Collect information about the injury and incident."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="State where incident occurred",
                question="Which state did the incident occur in?",
                required=True,
            ),
            FieldConfig(
                name="incident_date",
                description="Date of incident",
                question="When did the incident occur?",
                required=False,
            ),
            FieldConfig(
                name="injury_type",
                description="Type of injury",
                question="What type of injury did you sustain?",
                required=False,
            ),
        ],
        pre_extract=True,
    ),
    "employment_law": DomainPhaseConfig(
        domain="employment_law",
        system_prompt=(
            "You are a legal intake assistant specializing in employment law matters. "
            "Collect information about the employment issue."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="State where employment occurred",
                question="Which state did you work in?",
                required=True,
            ),
            FieldConfig(
                name="issue_type",
                description="Type of employment issue",
                question=(
                    "What type of employment issue are you facing "
                    "(wages, termination, discrimination)?"
                ),
                required=False,
            ),
            FieldConfig(
                name="still_employed",
                description="Still employed",
                question="Are you still employed there?",
                required=False,
                type="bool",
            ),
        ],
        pre_extract=True,
    ),
    "auto_insurance": DomainPhaseConfig(
        domain="auto_insurance",
        system_prompt=(
            "You are a legal intake assistant specializing in auto insurance matters. "
            "Collect information about the vehicle accident or insurance dispute."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="State where accident occurred",
                question="In which state did the accident occur?",
                required=True,
            ),
            FieldConfig(
                name="accident_date",
                description="Date of accident",
                question="When did the accident happen?",
                required=False,
            ),
            FieldConfig(
                name="accident_type",
                description="Type of accident",
                question="What type of accident was it?",
                required=False,
            ),
            FieldConfig(
                name="vehicle_description",
                description="Description of vehicle",
                question="What vehicle was involved?",
                required=False,
            ),
            FieldConfig(
                name="other_parties",
                description="Number of other parties involved",
                question="How many other parties were involved?",
                required=False,
            ),
            FieldConfig(
                name="at_fault_insurance",
                description="Insurance status of at-fault party",
                question="Do you know if the at-fault party has insurance?",
                required=False,
            ),
            FieldConfig(
                name="injuries_reported",
                description="Were any injuries reported",
                question="Were any injuries reported?",
                required=False,
                type="bool",
            ),
            FieldConfig(
                name="police_report_filed",
                description="Police report filed",
                question="Was a police report filed?",
                required=False,
                type="bool",
            ),
        ],
        pre_extract=True,
    ),
    "insurance": DomainPhaseConfig(
        domain="insurance",
        system_prompt=(
            "You are a legal intake assistant specializing in insurance disputes. "
            "Collect information about the insurance claim issue."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="State for jurisdiction",
                question="In which state is this insurance dispute?",
                required=True,
            ),
            FieldConfig(
                name="claim_type",
                description="Type of insurance claim",
                question="What type of insurance claim is involved?",
                required=False,
            ),
            FieldConfig(
                name="policy_type",
                description="Type of policy",
                question="What type of insurance policy do you have?",
                required=False,
            ),
            FieldConfig(
                name="denial_reason",
                description="Reason for denial",
                question="What reason was given for the denial?",
                required=False,
            ),
            FieldConfig(
                name="claim_amount",
                description="Amount of claim",
                question="What is the amount of your claim?",
                required=False,
                type="float",
            ),
        ],
        pre_extract=True,
    ),
    "contract_law": DomainPhaseConfig(
        domain="contract_law",
        system_prompt=(
            "You are a legal intake assistant specializing in contract law matters. "
            "Collect information about the contract dispute."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="State governing the contract",
                question="Which state's laws govern this contract?",
                required=True,
            ),
            FieldConfig(
                name="contract_type",
                description="Type of contract",
                question="What type of contract is involved?",
                required=True,
            ),
            FieldConfig(
                name="parties_involved",
                description="Parties to the contract",
                question="Who are the parties involved in this contract?",
                required=False,
            ),
            FieldConfig(
                name="has_written_contract",
                description="Written contract exists",
                question="Do you have a written contract?",
                required=False,
                type="bool",
            ),
        ],
        pre_extract=True,
    ),
    "consumer_legal": DomainPhaseConfig(
        domain="consumer_legal",
        system_prompt=(
            "You are a legal intake assistant specializing in consumer legal matters. "
            "Collect information about the consumer dispute."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="State where transaction occurred",
                question="Which state did the transaction occur in?",
                required=True,
            ),
            FieldConfig(
                name="vendor_name",
                description="Name of contractor/vendor",
                question="What is the name of the contractor or vendor?",
                required=False,
            ),
            FieldConfig(
                name="service_type",
                description="Type of service or product",
                question="What type of service or product was involved?",
                required=False,
            ),
            FieldConfig(
                name="amount_paid",
                description="Amount paid",
                question="How much have you paid?",
                required=False,
                type="float",
            ),
            FieldConfig(
                name="has_contract",
                description="Written contract exists",
                question="Do you have a written contract?",
                required=False,
                type="bool",
            ),
        ],
        pre_extract=True,
    ),
    "immigration": DomainPhaseConfig(
        domain="immigration",
        system_prompt=(
            "You are a legal intake assistant specializing in immigration matters. "
            "Collect information about the immigration case. "
            "Be sensitive and professional given the personal nature of these cases."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="Current state of residence",
                question="What state do you currently reside in?",
                required=True,
            ),
            FieldConfig(
                name="immigration_status",
                description="Current immigration status",
                question="What is your current immigration status?",
                required=False,
            ),
            FieldConfig(
                name="case_type",
                description="Type of immigration case",
                question="What type of immigration matter are you facing?",
                required=False,
            ),
        ],
        pre_extract=True,
    ),
    "criminal_defense": DomainPhaseConfig(
        domain="criminal_defense",
        system_prompt=(
            "You are a legal intake assistant specializing in criminal defense matters. "
            "Collect information about the criminal case. "
            "Be sensitive and professional given the serious nature of these cases."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="State where charges were filed",
                question="In which state were the charges filed?",
                required=True,
            ),
            FieldConfig(
                name="charges",
                description="Type of charges",
                question="What type of charges are you facing?",
                required=False,
            ),
            FieldConfig(
                name="arrest_date",
                description="Date of arrest",
                question="When were you arrested?",
                required=False,
            ),
            FieldConfig(
                name="has_attorney",
                description="Has attorney",
                question="Do you already have an attorney?",
                required=False,
                type="bool",
            ),
        ],
        pre_extract=True,
    ),
    "product_liability": DomainPhaseConfig(
        domain="product_liability",
        system_prompt=(
            "You are a legal intake assistant specializing in product liability matters. "
            "Collect information about the defective product incident."
        ),
        fields=[
            FieldConfig(
                name="state",
                description="State where incident occurred",
                question="In which state did the incident occur?",
                required=True,
            ),
            FieldConfig(
                name="product_type",
                description="Type of product involved",
                question="What type of product was involved?",
                required=False,
            ),
            FieldConfig(
                name="defect_type",
                description="Nature of the defect",
                question="What was the nature of the defect?",
                required=False,
            ),
            FieldConfig(
                name="injury_severity",
                description="Severity of injuries",
                question="What injuries did you sustain?",
                required=False,
            ),
            FieldConfig(
                name="has_evidence",
                description="Has evidence",
                question="Do you have photos, videos, or documentation of the defect?",
                required=False,
                type="bool",
            ),
        ],
        pre_extract=True,
    ),
}


DOMAIN_DESCRIPTIONS: dict[str, DomainDescription] = {
    "landlord_tenant": DomainDescription(
        name="landlord_tenant",
        display_name="Landlord/Tenant",
        summary=(
            "Disputes between landlords and tenants including security deposits, "
            "evictions, lease agreements, repairs, rent issues, and housing conditions."
        ),
        keywords=[
            "landlord",
            "tenant",
            "lease",
            "eviction",
            "security deposit",
            "rent",
            "apartment",
        ],
    ),
    "family_law": DomainDescription(
        name="family_law",
        display_name="Family Law",
        summary=(
            "Legal matters involving family relationships including divorce, "
            "child custody, child support, alimony, adoption, and guardianship."
        ),
        keywords=[
            "divorce",
            "custody",
            "child support",
            "alimony",
            "marriage",
            "family",
        ],
    ),
    "personal_injury": DomainDescription(
        name="personal_injury",
        display_name="Personal Injury",
        summary=(
            "Cases involving physical or psychological injury caused by another's "
            "negligence, including accidents, slips/falls, medical malpractice, "
            "and workplace injuries."
        ),
        keywords=[
            "injury",
            "accident",
            "slip",
            "fall",
            "negligence",
            "hurt",
            "injured",
        ],
    ),
    "employment_law": DomainDescription(
        name="employment_law",
        display_name="Employment Law",
        summary=(
            "Workplace legal issues including wage disputes, wrongful termination, "
            "discrimination, harassment, overtime pay, and employment contracts."
        ),
        keywords=[
            "employment",
            "wage",
            "salary",
            "termination",
            "discrimination",
            "overtime",
            "employee",
        ],
    ),
    "contract_law": DomainDescription(
        name="contract_law",
        display_name="Contract Law",
        summary=(
            "Disputes arising from written or verbal agreements, including breach "
            "of contract, contract formation, and enforcement of contractual obligations."
        ),
        keywords=["contract", "agreement", "breach", "obligation", "terms", "signed"],
    ),
    "consumer_legal": DomainDescription(
        name="consumer_legal",
        display_name="Consumer Legal",
        summary=(
            "Legal protection for consumers including fraud, defective products, "
            "false advertising, contractor disputes, and consumer rights violations."
        ),
        keywords=["consumer", "refund", "warranty", "scam", "fraud", "contractor"],
    ),
    "immigration": DomainDescription(
        name="immigration",
        display_name="Immigration",
        summary=(
            "Legal matters related to entering, staying, or working in a country "
            "including visas, citizenship, green cards, asylum, and deportation defense."
        ),
        keywords=[
            "immigration",
            "visa",
            "citizenship",
            "deportation",
            "green card",
            "asylum",
        ],
    ),
    "criminal_defense": DomainDescription(
        name="criminal_defense",
        display_name="Criminal Defense",
        summary=(
            "Defense against criminal charges including felonies, misdemeanors, "
            "DUI, drug charges, and other criminal matters."
        ),
        keywords=[
            "criminal",
            "arrest",
            "charges",
            "defense",
            "crime",
            "felony",
            "police",
        ],
    ),
    "product_liability": DomainDescription(
        name="product_liability",
        display_name="Product Liability",
        summary=(
            "Cases involving injuries or damages caused by defective or dangerous "
            "products, manufacturing defects, and failure to warn."
        ),
        keywords=[
            "product liability",
            "defective",
            "malfunction",
            "recall",
            "dangerous product",
        ],
    ),
    "insurance": DomainDescription(
        name="insurance",
        display_name="Insurance",
        summary=(
            "Disputes with insurance companies including claim denials, coverage "
            "issues, bad faith practices, and policy interpretation."
        ),
        keywords=["insurance", "claim", "coverage", "policy", "denied", "benefits"],
    ),
    "auto_insurance": DomainDescription(
        name="auto_insurance",
        display_name="Auto Insurance",
        summary=(
            "Vehicle accident disputes and insurance claims including coverage issues, "
            "liability disputes, uninsured motorist claims, and property damage."
        ),
        keywords=[
            "accident",
            "car",
            "vehicle",
            "insurance",
            "collision",
            "driver",
            "claim",
            "damage",
        ],
    ),
}


CLASSIFICATION_PROMPT_TEMPLATE = """
You are classifying a legal issue. Based on the user's description,
determine the most appropriate legal domain.

Available domains:
{domain_descriptions}

User's issue: {issue_summary}

Respond with ONLY the domain name (e.g., "landlord_tenant"), nothing else.
""".strip()


def get_domain_descriptions_text() -> str:
    """Get formatted domain descriptions for LLM classification prompt."""
    try:
        from legal_intake.config import get_all_domain_summaries

        return get_all_domain_summaries()
    except Exception:
        return ""


def get_phase_config(phase: str) -> PhaseConfig | None:
    """Get configuration for a phase (delegates to YAML)."""
    try:
        from legal_intake.config import get_phase_config as yaml_get_phase_config

        yaml_config = yaml_get_phase_config(phase)
        if yaml_config:
            return PhaseConfig(
                name=yaml_config.name or phase,
                system_prompt=yaml_config.system_prompt,
                fields=[
                    FieldConfig(
                        name=f.name,
                        description=f.description,
                        question=f.question,
                        required=f.required,
                        type=f.type,
                        enum_values=f.enum_values,
                        extraction_hint=f.extraction_hint,
                    )
                    for f in yaml_config.fields
                ],
                confirmation_prompt=yaml_config.confirmation_prompt
                or "Please review the information above.",
                revision_prompt=yaml_config.revision_prompt or "What would you like to revise?",
            )
    except Exception:
        pass
    return None


def get_domain_config(domain: str) -> DomainPhaseConfig | None:
    """Get configuration for a domain-specific phase (delegates to YAML)."""
    try:
        from legal_intake.config import get_domain_config as yaml_get_domain_config

        yaml_config = yaml_get_domain_config(domain)
        if yaml_config:
            return DomainPhaseConfig(
                domain=yaml_config.domain or domain,
                system_prompt=yaml_config.system_prompt,
                fields=[
                    FieldConfig(
                        name=f.name,
                        description=f.description,
                        question=f.question,
                        required=f.required,
                        type=f.type,
                        enum_values=f.enum_values,
                        extraction_hint=f.extraction_hint,
                    )
                    for f in yaml_config.fields
                ],
                pre_extract=yaml_config.pre_extract,
            )
    except Exception:
        pass
    return None


def get_domain_description(domain: str) -> DomainDescription | None:
    """Get description for a domain (delegates to YAML)."""
    try:
        from legal_intake.config import get_domain_info

        info = get_domain_info(domain)
        if info:
            return DomainDescription(
                name=info.name,
                display_name=info.display_name,
                summary=info.summary,
                keywords=[],
            )
    except Exception:
        pass
    return None


def get_all_domains() -> list[str]:
    """Get all available domain names (delegates to YAML)."""
    try:
        from legal_intake.config import get_all_domain_names

        return get_all_domain_names()
    except Exception:
        return []


def register_domain_config(domain: str, config: DomainPhaseConfig) -> None:
    """Register a new domain configuration (no-op, using YAML)."""
    pass
