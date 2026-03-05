"""Domain-specific question extender for legal intake.

Adds domain-specific follow-up questions to improve completeness
of the intake process based on legal domain requirements.
"""

from typing import Any


class DomainExtender:
    """Extends base questions with domain-specific follow-ups."""

    DOMAIN_QUESTIONS = {
        "immigration": {
            "immigration_status": [
                "What is your current I-94 expiration date?",
                "Who is your petitioning employer?",
                "Have you previously filed for an extension?",
            ],
            "case_type": [
                "Do you have a spouse or children who may need derivative status?",
                "Do you have a copy of your Labor Condition Application (LCA)?",
            ],
        },
        "family_law": {
            "case_type": [
                "Have you already filed for divorce, or are you contemplating filing?",
                "Are there any safety concerns or domestic violence issues?",
                "Do you have a preliminary agreement on custody or support?",
            ],
            "children_involved": [
                "What is the current custody arrangement?",
                "Do you need emergency or temporary orders?",
            ],
        },
        "personal_injury": {
            "state": [
                "What is the approximate date of the incident?",
                "Did you seek medical attention? If so, when?",
                "Do you have medical records or bills related to this?",
            ],
            "injury_type": [
                "What is your current medical treatment?",
                "Have you missed any work due to these injuries?",
                "Do you have insurance information for the at-fault party?",
            ],
        },
        "criminal_defense": {
            "charges": [
                "What was your blood-alcohol level (BAC) at arrest?",
                "Have you had any prior criminal history?",
                "Do you have a pending court date?",
            ],
            "has_attorney": [
                "Have you spoken to a public defender?",
                "Do you know your bail or bond status?",
            ],
        },
        "auto_insurance": {
            "state": [
                "What is the other driver's insurance company and policy number?",
                "Do you have the claim number from your insurer?",
                "What are the estimated repair costs?",
            ],
        },
        "insurance": {
            "claim_type": [
                "When did you receive the denial letter?",
                "Have you filed an internal appeal yet?",
                "Do you have supporting medical records for the procedure?",
            ],
        },
        "contract_law": {
            "contract_type": [
                "Did the contractor provide a written estimate or proposal?",
                "How much have you already paid the contractor?",
                "Do you have photos of the incomplete or defective work?",
            ],
        },
        "employment_law": {
            "issue_type": [
                "When did you report the safety violations?",
                "Did you report to HR or directly to management?",
                "Do you have any documentation of your reports?",
                "Were you terminated immediately after reporting?",
            ],
        },
        "landlord_tenant": {
            "deposit_amount": [
                "Did you provide a forwarding address to your landlord?",
                "Have you sent a written demand letter for the deposit?",
                "Do you have copies of your move-in and move-out checklists?",
            ],
        },
        "product_liability": {
            "defect_type": [
                "When did you purchase the product?",
                "Do you have the original receipt or proof of purchase?",
                "Have you communicated with the manufacturer? If so, what did they say?",
            ],
        },
        "consumer_legal": {
            "vendor_name": [
                "What does the warranty actually say about coverage?",
                "Did the dealer provide any written assurances?",
                "Have you filed a complaint with the state attorney general?",
            ],
        },
    }

    def __init__(self, llm: Any | None = None) -> None:
        """Initialize with optional LLM for dynamic extensions."""
        self._llm = llm

    def get_follow_up_questions(
        self,
        field_name: str,
        domain: str,
        current_value: Any | None = None,
    ) -> list[str]:
        """Get follow-up questions for a field based on domain.

        Args:
            field_name: The field being asked about
            domain: The legal domain (e.g., 'immigration', 'family_law')
            current_value: The value already collected (to avoid duplicates)

        Returns:
            List of follow-up questions to ask
        """
        if domain not in self.DOMAIN_QUESTIONS:
            return []

        domain_questions = self.DOMAIN_QUESTIONS.get(domain, {})

        if field_name not in domain_questions:
            return []

        questions = domain_questions[field_name]

        if isinstance(questions, str):
            return [questions]

        return questions

    def should_ask_follow_ups(
        self,
        field_name: str,
        domain: str,
        state: dict[str, Any],
    ) -> bool:
        """Determine if we should ask follow-up questions.

        Args:
            field_name: The field being asked about
            domain: The legal domain
            state: Current conversation state

        Returns:
            True if follow-ups should be asked
        """
        if not domain or domain not in self.DOMAIN_QUESTIONS:
            return False

        domain_data = state.get("domain_data", {})

        if not domain_data:
            return False

        current_value = domain_data.get(field_name)
        if current_value is None:
            return False

        follow_ups = self.get_follow_up_questions(field_name, domain, current_value)
        return len(follow_ups) > 0

    def enrich_question(
        self,
        base_question: str,
        field_name: str,
        domain: str,
        state: dict[str, Any],
    ) -> str:
        """Enrich a question with domain-specific context.

        Args:
            base_question: The original question from config
            field_name: The field being asked about
            domain: The legal domain
            state: Current conversation state

        Returns:
            Enriched question or original if no enrichment
        """
        follow_ups = self.get_follow_up_questions(field_name, domain)

        if not follow_ups:
            return base_question

        if isinstance(follow_ups, list) and follow_ups:
            next_follow_up = follow_ups[0]
            return f"{base_question}\n\n{next_follow_up}"

        return base_question

    def get_pending_follow_ups(
        self,
        domain: str,
        state: dict[str, Any],
    ) -> list[str]:
        """Get any pending follow-up questions based on collected data.

        Args:
            domain: The legal domain
            state: Current conversation state

        Returns:
            List of pending follow-up questions
        """
        if domain not in self.DOMAIN_QUESTIONS:
            return []

        domain_data = state.get("domain_data", {})
        if not domain_data:
            return []

        domain_questions = self.DOMAIN_QUESTIONS[domain]
        pending = []

        for field_name, follow_ups in domain_questions.items():
            if field_name in domain_data and domain_data[field_name]:
                if isinstance(follow_ups, list):
                    pending.extend(follow_ups)
                elif isinstance(follow_ups, str):
                    pending.append(follow_ups)

        return pending

    def add_follow_up_fields(
        self,
        domain: str,
        state: dict[str, Any],
    ) -> None:
        """Add follow-up fields to missing_fields in state.

        This should be called after field extraction to add any pending
        follow-up questions to the conversation flow.

        Args:
            domain: The legal domain
            state: Current conversation state
        """
        if domain not in self.DOMAIN_QUESTIONS:
            return

        domain_data = state.get("domain_data", {})
        if not domain_data:
            return

        domain_questions = self.DOMAIN_QUESTIONS[domain]
        missing = state.get("missing_fields", [])

        for field_name, follow_ups in domain_questions.items():
            if field_name in domain_data and domain_data[field_name]:
                follow_up_field = f"_followup_{field_name}"
                if follow_up_field not in missing:
                    missing.append(follow_up_field)
                    state[follow_up_field] = follow_ups

        state["missing_fields"] = missing
