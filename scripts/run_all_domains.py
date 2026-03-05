#!/usr/bin/env python3
"""Run domain interviews and save results to markdown."""

import argparse
import asyncio
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from legal_intake.simulator.llama_user import LlamaUser, PersonalityType, UserProfileData
from legal_intake.llm import get_facade
from legal_intake.llm.base import LLMConfig
from legal_intake.pipeline.graph import IntakePipeline
from legal_intake.state.conversation import (
    create_initial_state,
    AgentPhase,
    calculate_completion_percent,
)

DOMAIN_PROFILES = {
    "landlord_tenant": UserProfileData(
        name="Sarah Miller",
        email="sarah.miller@email.com",
        phone="555-987-6543",
        preferred_contact="email",
        issue_summary=(
            "My landlord won't return my $3,000 security deposit. "
            "I moved out 3 months ago and left the apartment in perfect condition. "
            "They're claiming there were damages that were already there when I moved in."
        ),
        domain_answers={
            "state": "New York",
            "deposit_amount": "$3,000",
            "has_written_lease": True,
            "has_photos": True,
        },
    ),
    "personal_injury": UserProfileData(
        name="John Rodriguez",
        email="john.r@email.com",
        phone="555-123-4567",
        preferred_contact="phone",
        issue_summary=(
            "I was in a car accident last month. The other driver ran a red light "
            "and I suffered a broken arm and whiplash. The police report shows it was their fault."
        ),
        domain_answers={
            "state": "California",
            "incident_date": "2026-02-01",
            "injury_type": "broken arm and whiplash",
        },
    ),
    "auto_insurance": UserProfileData(
        name="Michael Chen",
        email="michael.chen@email.com",
        phone="555-234-5678",
        preferred_contact="email",
        issue_summary=(
            "My insurance company denied my claim for vehicle damage. Another driver hit my car "
            "and their insurance is refusing to pay. I have all the police reports and photos "
            "of the damage but the claim has been pending for 3 months."
        ),
        domain_answers={
            "state": "Florida",
            "accident_date": "2025-11-15",
            "accident_type": "rear-end collision",
            "vehicle_description": "2022 Toyota Camry",
            "other_parties": "1",
            "at_fault_insurance": "yes",
            "injuries_reported": False,
            "police_report_filed": True,
        },
    ),
    "employment_law": UserProfileData(
        name="Emily Watson",
        email="emily.w@email.com",
        phone="555-345-6789",
        preferred_contact="email",
        issue_summary=(
            "I was wrongfully terminated from my job last week. I believe it was retaliation "
            "for reporting workplace safety violations to my manager."
        ),
        domain_answers={
            "state": "Texas",
            "issue_type": "wrongful termination",
            "still_employed": False,
        },
    ),
    "family_law": UserProfileData(
        name="David Park",
        email="david.park@email.com",
        phone="555-456-7890",
        preferred_contact="phone",
        issue_summary=(
            "I'm going through a divorce and we have two young children. We can't agree on "
            "custody arrangements and child support."
        ),
        domain_answers={
            "state": "Illinois",
            "case_type": "divorce",
            "children_involved": True,
        },
    ),
    "contract_law": UserProfileData(
        name="Lisa Johnson",
        email="lisa.j@email.com",
        phone="555-567-8901",
        preferred_contact="email",
        issue_summary=(
            "I hired a contractor to renovate my kitchen but they didn't complete the work "
            "as specified in the contract and now won't return my calls."
        ),
        domain_answers={
            "state": "Washington",
            "contract_type": "service contract",
            "has_written_contract": True,
        },
    ),
    "consumer_legal": UserProfileData(
        name="Robert Martinez",
        email="robert.m@email.com",
        phone="555-678-9012",
        preferred_contact="phone",
        issue_summary=(
            "I bought a used car that has major mechanical problems. The dealer refuses "
            "to honor the warranty or give me a refund."
        ),
        domain_answers={
            "state": "Ohio",
            "vendor_name": "ABC Motors",
            "amount_paid": 15000,
            "has_contract": True,
        },
    ),
    "immigration": UserProfileData(
        name="Ana Garcia",
        email="ana.g@email.com",
        phone="555-789-0123",
        preferred_contact="email",
        issue_summary=(
            "My visa is expiring next month and I need to apply for an extension. "
            "I'm not sure what paperwork I need."
        ),
        domain_answers={
            "state": "New Jersey",
            "immigration_status": "H-1B visa",
            "case_type": "visa extension",
        },
    ),
    "criminal_defense": UserProfileData(
        name="James Wilson",
        email="james.w@email.com",
        phone="555-890-1234",
        preferred_contact="phone",
        issue_summary=(
            "I was arrested last night for a DUI. This is my first offense and I need "
            "to understand my rights and options."
        ),
        domain_answers={
            "state": "Arizona",
            "charges": "DUI",
            "has_attorney": False,
        },
    ),
    "product_liability": UserProfileData(
        name="Susan Brown",
        email="susan.b@email.com",
        phone="555-901-2345",
        preferred_contact="email",
        issue_summary=(
            "My new laptop caught fire while I was using it and caused damage to my desk. "
            "The manufacturer says it's not their problem."
        ),
        domain_answers={
            "state": "Massachusetts",
            "defect_type": "fire hazard",
            "has_evidence": True,
        },
    ),
    "insurance": UserProfileData(
        name="Kevin Lee",
        email="kevin.l@email.com",
        phone="555-012-3456",
        preferred_contact="email",
        issue_summary=(
            "My health insurance denied my claim for surgery saying it was pre-existing. "
            "I disagree and need help appealing their decision."
        ),
        domain_answers={
            "state": "Colorado",
            "claim_type": "health insurance",
            "denial_reason": "pre-existing condition",
            "claim_amount": 50000,
        },
    ),
}


def format_conversation_markdown(
    domain: str,
    session_id: str,
    conversation_log: list[dict],
    final_state: dict,
    completion: float,
    turn_count: int,
) -> str:
    """Format conversation as markdown."""

    lines = []
    lines.append(f"## {domain.replace('_', ' ').title()}")
    lines.append("")
    lines.append(f"**Session:** {session_id}")
    lines.append(f"**Completion:** {int(completion)}%")
    lines.append(f"**Turns:** {turn_count}")
    lines.append("")
    lines.append("### Conversation")
    lines.append("")

    for entry in conversation_log:
        role = entry["role"].upper()
        content = entry["content"]
        if role == "USER":
            lines.append(f"**User:** {content}")
        else:
            lines.append(f"**Agent:** {content}")
        lines.append("")

    lines.append("### Collected Data")
    lines.append("")
    lines.append("**Contact:**")
    contact = final_state.get("contact_data", {})
    for k, v in contact.items():
        lines.append(f"- {k}: {v}")
    lines.append("")

    lines.append("**Issue:**")
    issue = final_state.get("issue_data", {})
    for k, v in issue.items():
        lines.append(f"- {k}: {v}")
    lines.append("")

    domain_data = final_state.get("domain_data", {})
    if domain_data:
        lines.append("**Domain:**")
        for k, v in domain_data.items():
            lines.append(f"- {k}: {v}")
        lines.append("")

    return "\n".join(lines)


async def run_domain_interview(
    domain: str,
    personality: str,
    max_turns: int,
) -> tuple[str, list[dict], dict, float, int]:
    """Run interview for a single domain."""

    session_id = f"{domain}_{uuid.uuid4().hex[:8]}"
    profile = DOMAIN_PROFILES.get(domain)
    if not profile:
        raise ValueError(f"Unknown domain: {domain}")

    personality_enum = PersonalityType(personality)
    conversation_log = []

    user = LlamaUser(personality=personality_enum, profile=profile, provider="nvidia")
    llm = get_facade(LLMConfig(provider="nvidia"))
    pipeline = IntakePipeline(llm=llm)

    state = create_initial_state(session_id)

    user_message = await user.start_conversation()
    conversation_log.append({"turn": 0, "role": "user", "content": user_message})

    turn = 0

    while state.get("phase") != AgentPhase.COMPLETE and turn < max_turns:
        state, response = await pipeline.process_message(state, user_message)
        agent_message = response.content

        conversation_log.append({"turn": turn, "role": "agent", "content": agent_message})

        if state.get("phase") == AgentPhase.COMPLETE:
            break

        user_response = await user.respond(agent_message)
        user_message = user_response
        conversation_log.append({"turn": turn + 0.5, "role": "user", "content": user_message})

        turn += 1

    user.close()
    llm.close()

    completion = calculate_completion_percent(state)

    return (
        session_id,
        conversation_log,
        dict(state),
        completion,
        turn,
    )


async def main():
    parser = argparse.ArgumentParser(description="Run domain interviews")
    parser.add_argument(
        "--domains",
        nargs="+",
        default=None,
        help="Domains to run (default: immigration, or all with --all-domains)",
    )
    parser.add_argument(
        "--all-domains",
        action="store_true",
        help="Run all available domains",
    )
    parser.add_argument(
        "--personality",
        default="informed",
        help="User personality (default: informed)",
    )
    parser.add_argument(
        "--max-turns",
        type=int,
        default=20,
        help="Max turns per conversation (default: 20)",
    )
    parser.add_argument(
        "--output",
        default="domain_interviews.md",
        help="Output markdown file (default: domain_interviews.md)",
    )
    args = parser.parse_args()

    if args.all_domains:
        domains = list(DOMAIN_PROFILES.keys())
    elif args.domains:
        domains = args.domains
    else:
        domains = ["immigration"]

    if not os.getenv("NVIDIA_API_KEY"):
        print("ERROR: Set NVIDIA_API_KEY environment variable")
        return

    print(f"Running domains: {domains}")
    print(f"Output: {args.output}")
    print()

    all_markdown = []
    all_markdown.append("# Legal Intake Domain Interviews")
    all_markdown.append("")
    all_markdown.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    all_markdown.append("")
    all_markdown.append(f"**Personality:** {args.personality}")
    all_markdown.append(f"**Max Turns:** {args.max_turns}")
    all_markdown.append("")

    for domain in domains:
        print(f"Running {domain}...")

        try:
            (
                session_id,
                conversation_log,
                final_state,
                completion,
                turn_count,
            ) = await run_domain_interview(
                domain,
                args.personality,
                args.max_turns,
            )

            markdown = format_conversation_markdown(
                domain,
                session_id,
                conversation_log,
                final_state,
                completion,
                turn_count,
            )
            all_markdown.append(markdown)
            all_markdown.append("---")
            all_markdown.append("")

            print(f"  Completed: {turn_count} turns, {int(completion)}%")

        except Exception as e:
            print(f"  Error: {e}")
            all_markdown.append(f"## {domain}")
            all_markdown.append("")
            all_markdown.append(f"**Error:** {e}")
            all_markdown.append("")
            all_markdown.append("---")
            all_markdown.append("")

    output_path = Path(args.output)
    output_path.write_text("\n".join(all_markdown))
    print()
    print(f"Results saved to {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
