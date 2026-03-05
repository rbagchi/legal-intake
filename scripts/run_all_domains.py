#!/usr/bin/env python3
"""Run domain interviews and save results to markdown."""

import argparse
import asyncio
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

from legal_intake.llm import get_facade  # noqa: E402
from legal_intake.llm.base import LLMConfig  # noqa: E402
from legal_intake.pipeline.graph import IntakePipeline  # noqa: E402
from legal_intake.simulator.llama_user import (  # noqa: E402
    LlamaUser,
    PersonalityType,
    UserProfileData,
)
from legal_intake.state.conversation import (  # noqa: E402
    AgentPhase,
    calculate_completion_percent,
    create_initial_state,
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


EVALUATION_PROMPT = """You are an expert evaluator of legal intake conversations.
Evaluate the following conversation between a legal intake agent and a client.

Rate each category from 1-10:

1. COMPLETENESS: Did the agent collect all necessary info? (10=complete, 1=incomplete)
2. EMPATHY: Did the agent show understanding for the client's situation? (10=empathetic, 1=none)
3. HELPFULNESS: Was the agent helpful in guiding the client? (10=helpful, 1=not helpful)
4. RELEVANCE: Did the agent stay on topic? (10=on topic, 1=off topic)
5. CLARITY: Was the agent's communication clear? (10=clear, 1=unclear)

Provide your ratings in this format:
COMPLETION: <score>
EMPATHY: <score>
HELPFULNESS: <score>
RELEVANCE: <score>
CLARITY: <score>

Then provide a brief explanation for each score.

Finally, suggest 3 specific improvements that would make this intake better.
Format:
IMPROVEMENTS:
1. <specific suggestion>
2. <specific suggestion>
3. <specific suggestion>"""


def format_conversation_for_evaluation(conversation_log: list[dict]) -> str:
    """Format conversation log for LLM evaluation."""
    lines = []
    for entry in conversation_log:
        role = entry["role"].upper()
        content = entry["content"]
        lines.append(f"{role}: {content}")
    return "\n\n".join(lines)


class ConversationEvaluation(BaseModel):
    completeness: int = 0
    empathy: int = 0
    helpfulness: int = 0
    relevance: int = 0
    clarity: int = 0
    explanation: str = ""
    improvements: list[str] = []


async def evaluate_conversation(
    conversation_log: list[dict],
    llm: Any,
) -> dict[str, Any]:
    """Evaluate a conversation using the LLM."""
    conversation_text = format_conversation_for_evaluation(conversation_log)

    prompt = f"""{EVALUATION_PROMPT}

CONVERSATION:
{conversation_text}

Your evaluation:"""

    try:
        response = await llm.generate(prompt)
        content = response.content if hasattr(response, "content") else str(response)

        scores = ConversationEvaluation()
        explanation_lines = []
        in_improvements = False

        for line in content.split("\n"):
            line = line.strip()
            if not line:
                continue
            line_lower = line.lower()

            if "completion:" in line_lower and scores.completeness == 0:
                parts = line.split(":")
                if len(parts) >= 2:
                    try:
                        scores.completeness = int(parts[1].strip())
                    except ValueError:
                        pass
            elif "empathy:" in line_lower and scores.empathy == 0:
                parts = line.split(":")
                if len(parts) >= 2:
                    try:
                        scores.empathy = int(parts[1].strip())
                    except ValueError:
                        pass
            elif "helpfulness:" in line_lower and scores.helpfulness == 0:
                parts = line.split(":")
                if len(parts) >= 2:
                    try:
                        scores.helpfulness = int(parts[1].strip())
                    except ValueError:
                        pass
            elif "relevance:" in line_lower and scores.relevance == 0:
                parts = line.split(":")
                if len(parts) >= 2:
                    try:
                        scores.relevance = int(parts[1].strip())
                    except ValueError:
                        pass
            elif "clarity:" in line_lower and scores.clarity == 0:
                parts = line.split(":")
                if len(parts) >= 2:
                    try:
                        scores.clarity = int(parts[1].strip())
                    except ValueError:
                        pass
            elif "improvements:" in line_lower:
                in_improvements = True
            elif in_improvements and line.strip():
                if line.strip()[0].isdigit() or line.strip().startswith("-"):
                    scores.improvements.append(line.strip())
            elif any(c.isdigit() for c in line) and not in_improvements:
                explanation_lines.append(line)

        scores.completeness = max(1, min(10, scores.completeness))
        scores.empathy = max(1, min(10, scores.empathy))
        scores.helpfulness = max(1, min(10, scores.helpfulness))
        scores.relevance = max(1, min(10, scores.relevance))
        scores.clarity = max(1, min(10, scores.clarity))
        scores.explanation = " ".join(explanation_lines)

        return {
            "scores": scores.model_dump(),
            "explanation": scores.explanation,
            "raw_response": content,
        }
    except Exception as e:
        print(f"  DEBUG: Evaluation error: {e}")
        return {
            "scores": {
                "completeness": 0,
                "empathy": 0,
                "helpfulness": 0,
                "relevance": 0,
                "clarity": 0,
            },
            "error": str(e),
            "raw_response": "",
        }


async def run_domain_interview_with_eval(
    domain: str,
    personality: str,
    max_turns: int,
) -> tuple[str, list[dict], dict, float, int, dict]:
    """Run interview for a single domain with evaluation."""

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

    completion = calculate_completion_percent(state)

    evaluation = await evaluate_conversation(conversation_log, llm)

    llm.close()

    return (
        session_id,
        conversation_log,
        dict(state),
        completion,
        turn,
        evaluation,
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

    all_scores = []

    for domain in domains:
        print(f"Running {domain}...")

        try:
            (
                session_id,
                conversation_log,
                final_state,
                completion,
                turn_count,
                evaluation,
            ) = await run_domain_interview_with_eval(
                domain,
                args.personality,
                args.max_turns,
            )

            scores = evaluation.get("scores", {})
            all_scores.append({"domain": domain, **scores})

            markdown = format_conversation_markdown(
                domain,
                session_id,
                conversation_log,
                final_state,
                completion,
                turn_count,
            )
            all_markdown.append(markdown)

            all_markdown.append("### Evaluation Scores")
            all_markdown.append("")
            for key, value in scores.items():
                if key != "improvements":
                    all_markdown.append(f"- **{key.title()}:** {value}/10")

            improvements = scores.get("improvements", [])
            if improvements:
                all_markdown.append("")
                all_markdown.append("### Suggested Improvements")
                for imp in improvements:
                    all_markdown.append(f"- {imp}")
            all_markdown.append("")

            raw = evaluation.get("raw_response", "")
            if raw:
                all_markdown.append("### Raw LLM Response")
                all_markdown.append("```")
                all_markdown.append(raw[:1500])
                all_markdown.append("```")
                all_markdown.append("")

            all_markdown.append("---")
            all_markdown.append("")

            print(f"  Completed: {turn_count} turns, {int(completion)}%")
            em = scores.get("empathy", 0)
            hp = scores.get("helpfulness", 0)
            comp = scores.get("completeness", 0)
            print(f"  Scores: empathy={em}, helpfulness={hp}, completeness={comp}")

        except Exception as e:
            print(f"  Error: {e}")
            all_markdown.append(f"## {domain}")
            all_markdown.append("")
            all_markdown.append(f"**Error:** {e}")
            all_markdown.append("")
            all_markdown.append("---")
            all_markdown.append("")

    if all_scores:
        all_markdown.append("# Summary Statistics")
        all_markdown.append("")

        avg_scores = {}
        for key in ["completeness", "empathy", "helpfulness", "relevance", "clarity"]:
            values = [s[key] for s in all_scores if key in s and s[key] > 0]
            if values:
                avg_scores[key] = sum(values) / len(values)

        all_markdown.append("## Average Scores Across All Domains")
        all_markdown.append("")
        for key, value in avg_scores.items():
            all_markdown.append(f"- **{key.title()}:** {value:.1f}/10")
        all_markdown.append("")

        all_markdown.append("## Scores by Domain")
        all_markdown.append("")
        for score_dict in all_scores:
            domain_name = score_dict.pop("domain")
            scores_str = ", ".join([f"{k}: {v}/10" for k, v in score_dict.items()])
            all_markdown.append(f"- **{domain_name}:** {scores_str}")

    output_path = Path(args.output)
    output_path.write_text("\n".join(all_markdown))
    print()
    print(f"Results saved to {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
