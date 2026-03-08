#!/usr/bin/env python
"""Corpus collection script for legal intake conversations.

Collects conversations across different domains and personas.
Dumps to markdown files for later analysis.

Run with: python scripts/collect_corpus.py
"""

import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Setup path before any local imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Load env vars before importing modules that need them
from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from legal_intake.llm.base import LLMConfig  # noqa: E402
from legal_intake.llm.facade import get_facade
from legal_intake.pipeline.graph import IntakePipeline
from legal_intake.simulator.llama_user import (
    LlamaUser,
    PersonalityType,
    UserProfileData,
)
from legal_intake.state.conversation import (
    AgentPhase,
    create_initial_state,
)


async def score_conversation_llm(llm, conv_log: list, domain: str) -> dict:
    """Score conversation using LLM evaluation.

    Returns scores 0-100 for each axis.
    """
    scores = {
        "fluidity": 50,
        "empathy": 50,
        "helpfulness": 50,
        "relevance": 50,
        "completion": 0,
    }

    if not conv_log:
        return scores

    last_phase = conv_log[-1].get("phase", "unknown") if conv_log else "unknown"
    scores["completion"] = 100 if last_phase == "complete" else 30

    conversation_text = ""
    for entry in conv_log:
        role = entry.get("role", "unknown")
        content = entry.get("content", "")
        conversation_text += f"{role.upper()}: {content}\n\n"

    evaluation_prompt = f"""You are evaluating a legal intake conversation. Rate the agent's performance on each axis from 0-100.

Conversation:
{conversation_text}

Evaluate ONLY the agent's responses (not the user's). Consider the legal domain: {domain}

Provide scores for:
1. FLUIDITY: Does the conversation flow naturally? Check for abrupt endings, loops, repetitions, or awkward transitions.
2. EMPATHY: Does the agent acknowledge the user's emotions, concerns, or situation? Look for validation, understanding, and supportive language.
3. HELPFULNESS: Does the agent guide the conversation effectively? Check if they ask appropriate questions, provide clear information, and help gather needed details.
4. RELEVANCE: Do the agent's responses address the user's specific situation? Check for domain-appropriate questions and responses relevant to the user's legal issue.

Respond in this exact format:
FLUIDITY: <score>
EMPATHY: <score>
HELPFULNESS: <score>
RELEVANCE: <score>"""

    try:
        response = await llm.generate(evaluation_prompt)
        response_text = response.content if hasattr(response, "content") else str(response)

        for line in response_text.strip().split("\n"):
            line = line.strip()
            if ":" in line:
                key, value = line.split(":", 1)
                key = key.strip().lower()
                try:
                    scores[key] = int(value.strip())
                except ValueError:
                    pass
    except Exception as e:
        print(f"Warning: LLM scoring failed: {e}")

    return scores


DOMAINS = {
    "personal_injury": {
        "issue_summary": "I was hit by a car while crossing the street. I have whiplash and a broken arm. The driver ran a red light.",
        "domain_answers": {
            "state": "California",
            "incident_date": "2024-12-15",
            "injury_type": "whiplash, broken arm",
        },
    },
    "landlord_tenant": {
        "issue_summary": "My landlord won't return my security deposit of $2,200. I left the apartment in great condition but they claim there are damages.",
        "domain_answers": {
            "state": "New York",
            "deposit_amount": "$2,200",
            "has_written_lease": "yes",
        },
    },
    "immigration": {
        "issue_summary": "I need help with my visa application. It's expiring in 60 days and I don't know what options I have.",
        "domain_answers": {"state": "Texas", "visa_type": "H-1B", "expiration_date": "2024-05-15"},
    },
    "employment": {
        "issue_summary": "I was wrongfully terminated from my job. They fired me without warning and didn't give me a reason.",
        "domain_answers": {
            "state": "Washington",
            "employment_type": "full-time",
            "has_documentation": "no",
        },
    },
}

PERSONALITIES = [
    PersonalityType.INFORMED,
    PersonalityType.CONFUSED,
    PersonalityType.SUSPICIOUS,
]


def format_conversation_markdown(
    domain: str,
    personality: str,
    session_id: str,
    success: bool,
    turns: int,
    conv_log: list,
    scores: dict | None = None,
) -> str:
    """Format conversation as markdown."""
    lines = [
        "# Legal Intake Conversation",
        "",
        f"**Domain:** {domain}",
        f"**Personality:** {personality}",
        f"**Session:** {session_id}",
        f"**Status:** {'✅ Complete' if success else '❌ Incomplete'}",
        f"**Turns:** {turns}",
        "",
    ]

    if scores:
        lines.extend(
            [
                "## Scores",
                "",
                "| Metric | Score |",
                "|--------|-------|",
                f"| Fluidity | {scores.get('fluidity', 0)}/100 |",
                f"| Empathy | {scores.get('empathy', 0)}/100 |",
                f"| Helpfulness | {scores.get('helpfulness', 0)}/100 |",
                f"| Relevance | {scores.get('relevance', 0)}/100 |",
                f"| Completion | {scores.get('completion', 0)}/100 |",
                "",
            ]
        )

    lines.append("---")
    lines.append("")

    for entry in conv_log:
        role = "**User**" if entry["role"] == "user" else "**Agent**"
        content = entry["content"]
        lines.append(f"### {role}")
        lines.append(content)
        lines.append("")

    return "\n".join(lines)


async def run_conversation(
    domain: str,
    personality: PersonalityType,
    max_turns: int = 25,
):
    """Run a single conversation and return the log."""
    domain_config = DOMAINS.get(domain, DOMAINS["personal_injury"])

    profile = UserProfileData(
        name="Test User",
        email="test@example.com",
        phone="555-123-4567",
        preferred_contact="email",
        issue_summary=domain_config["issue_summary"],
        domain_answers=domain_config["domain_answers"],
    )

    agent_config = LLMConfig(
        provider=os.getenv("AGENT_PROVIDER", "nvidia"),
        model=os.getenv("AGENT_MODEL", "moonshotai/kimi-k2-instruct-0905"),
    )
    llm = get_facade(config=agent_config)
    pipeline = IntakePipeline(llm, None)

    user = LlamaUser(
        personality=personality,
        profile=profile,
        provider=os.getenv("USER_PROVIDER", "groq"),
        model=os.getenv("USER_MODEL", "moonshotai/kimi-k2-instruct-0905"),
    )

    session_id = f"corpus_{domain}_{personality.value}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    state = create_initial_state(session_id)
    conv_log = []

    try:
        # Get first agent message and respond
        state, response = await pipeline.process_message(state, "")
        agent_message = response.content
        conv_log.append({"turn": 0, "role": "agent", "content": agent_message})

        # User responds to first question
        user_message = await user.start_conversation(agent_message)
        conv_log.append({"turn": 0.5, "role": "user", "content": user_message})

        turn = 0
        while state.get("phase") != AgentPhase.COMPLETE and turn < max_turns:
            state, response = await pipeline.process_message(state, user_message)
            agent_message = response.content
            phase_val = state.get("phase")
            phase_str = (
                phase_val.value
                if hasattr(phase_val, "value")
                else str(phase_val)
                if phase_val
                else "unknown"
            )
            conv_log.append(
                {"turn": turn + 1, "role": "agent", "content": agent_message, "phase": phase_str}
            )

            if state.get("phase") == AgentPhase.COMPLETE:
                break

            user_response = await user.respond(agent_message)
            user_message = user_response
            conv_log.append({"turn": turn + 1.5, "role": "user", "content": user_message})
            turn += 1

        final_phase = state.get("phase")
        final_phase_str = (
            final_phase.value
            if hasattr(final_phase, "value")
            else str(final_phase)
            if final_phase
            else "unknown"
        )
        return True, turn, session_id, conv_log, final_phase_str

    except Exception as e:
        print(f"Error in {domain}/{personality.value}: {e}")
        final_phase = state.get("phase")
        final_phase_str = (
            final_phase.value
            if hasattr(final_phase, "value")
            else str(final_phase)
            if final_phase
            else "unknown"
        )
        return False, turn, session_id, conv_log, final_phase_str
    finally:
        user.close()
        llm.close()


async def main():
    """Run corpus collection."""
    import argparse

    parser = argparse.ArgumentParser(description="Collect conversation corpus")
    parser.add_argument("--output-dir", "-o", default="./corpus", help="Output directory")
    parser.add_argument(
        "--domains", "-d", nargs="*", help="Domains to test (use --all-domains for all)"
    )
    parser.add_argument(
        "--personalities",
        "-p",
        nargs="*",
        help="Personalities to test (use --all-personas for all)",
    )
    parser.add_argument("--all-domains", action="store_true", help="Run all available domains")
    parser.add_argument(
        "--all-personas", action="store_true", help="Run all available personalities"
    )
    parser.add_argument("--max-turns", "-t", type=int, default=25, help="Max turns")
    args = parser.parse_args()

    # Handle --all-domains and --all-personas
    if args.all_domains:
        domains = list(DOMAINS.keys())
    else:
        domains = args.domains if args.domains else list(DOMAINS.keys())

    if args.all_personas:
        personalities = [p.value for p in PersonalityType]
    else:
        personalities = args.personalities if args.personalities else ["informed"]

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Collecting corpus to {output_dir}")
    print(f"Domains: {domains}")
    print(f"Personalities: {personalities}")
    print()

    results = []
    all_scores = []

    for domain in domains:
        for personality_name in personalities:
            try:
                personality = PersonalityType(personality_name)
            except ValueError:
                print(f"Unknown personality: {personality_name}")
                continue

            print(f"Running: {domain} / {personality_name}...", end=" ")

            success, turns, session_id, conv_log, final_phase = await run_conversation(
                domain, personality, args.max_turns
            )

            # Generate scores using LLM
            scoring_config = LLMConfig(
                provider=os.getenv("AGENT_PROVIDER", "nvidia"),
                model=os.getenv("AGENT_MODEL", "moonshotai/kimi-k2-instruct-0905"),
            )
            scoring_llm = get_facade(config=scoring_config)
            scores = await score_conversation_llm(scoring_llm, conv_log, domain)
            scoring_llm.close()

            # Save to markdown with scores
            markdown = format_conversation_markdown(
                domain, personality_name, session_id, success, turns, conv_log, scores
            )

            filename = f"{domain}_{personality_name}_{session_id}.md"
            filepath = output_dir / filename
            filepath.write_text(markdown)

            status = "✅" if success else "❌"
            print(
                f"{status} ({turns} turns, F:{scores['fluidity']} E:{scores['empathy']} H:{scores['helpfulness']} R:{scores['relevance']}) -> {filename}"
            )

            results.append(
                {
                    "domain": domain,
                    "personality": personality_name,
                    "success": success,
                    "turns": turns,
                    "session_id": session_id,
                    "final_phase": final_phase,
                    "scores": scores,
                }
            )
            all_scores.append(scores)

            await asyncio.sleep(1)  # Rate limit

    # Calculate aggregate scores
    if all_scores:
        avg_scores = {
            "fluidity": sum(s["fluidity"] for s in all_scores) / len(all_scores),
            "empathy": sum(s["empathy"] for s in all_scores) / len(all_scores),
            "helpfulness": sum(s["helpfulness"] for s in all_scores) / len(all_scores),
            "relevance": sum(s["relevance"] for s in all_scores) / len(all_scores),
            "completion": sum(s["completion"] for s in all_scores) / len(all_scores),
        }
        results.append({"_aggregates": avg_scores})

    # Save summary with scores
    summary_path = output_dir / "summary.json"
    summary_path.write_text(json.dumps(results, indent=2))

    print(f"\nDone! Collected {len(results)} conversations")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    asyncio.run(main())
