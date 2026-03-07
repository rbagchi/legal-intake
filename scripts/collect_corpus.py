#!/usr/bin/env python
"""Corpus collection script for legal intake conversations.

Collects conversations across different domains and personas.
Dumps to markdown files for later analysis.

Run with: python scripts/collect_corpus.py
"""

import asyncio
import os
import json
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from legal_intake.llm.base import LLMConfig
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
) -> str:
    """Format conversation as markdown."""
    lines = [
        f"# Legal Intake Conversation",
        f"",
        f"**Domain:** {domain}",
        f"**Personality:** {personality}",
        f"**Session:** {session_id}",
        f"**Status:** {'✅ Complete' if success else '❌ Incomplete'}",
        f"**Turns:** {turns}",
        f"",
        f"---",
        f"",
    ]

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
            conv_log.append({"turn": turn + 1, "role": "agent", "content": agent_message})

            if state.get("phase") == AgentPhase.COMPLETE:
                break

            user_response = await user.respond(agent_message)
            user_message = user_response
            conv_log.append({"turn": turn + 1.5, "role": "user", "content": user_message})
            turn += 1

        return True, turn, session_id, conv_log

    except Exception as e:
        print(f"Error in {domain}/{personality.value}: {e}")
        return False, turn, session_id, conv_log
    finally:
        user.close()
        llm.close()


async def main():
    """Run corpus collection."""
    import argparse

    parser = argparse.ArgumentParser(description="Collect conversation corpus")
    parser.add_argument("--output-dir", "-o", default="./corpus", help="Output directory")
    parser.add_argument(
        "--domains", "-d", nargs="*", default=list(DOMAINS.keys()), help="Domains to test"
    )
    parser.add_argument(
        "--personalities", "-p", nargs="*", default=["informed"], help="Personalities to test"
    )
    parser.add_argument("--max-turns", "-t", type=int, default=25, help="Max turns")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Collecting corpus to {output_dir}")
    print(f"Domains: {args.domains}")
    print(f"Personalities: {args.personalities}")
    print()

    results = []

    for domain in args.domains:
        for personality_name in args.personalities:
            try:
                personality = PersonalityType(personality_name)
            except ValueError:
                print(f"Unknown personality: {personality_name}")
                continue

            print(f"Running: {domain} / {personality_name}...", end=" ")

            success, turns, session_id, conv_log = await run_conversation(
                domain, personality, args.max_turns
            )

            # Save to markdown
            markdown = format_conversation_markdown(
                domain, personality_name, session_id, success, turns, conv_log
            )

            filename = f"{domain}_{personality_name}_{session_id}.md"
            filepath = output_dir / filename
            filepath.write_text(markdown)

            status = "✅" if success else "❌"
            print(f"{status} ({turns} turns) -> {filename}")

            results.append((domain, personality_name, success, turns))

            await asyncio.sleep(1)  # Rate limit

    # Save summary
    summary_path = output_dir / "summary.json"
    summary_path.write_text(json.dumps(results, indent=2))

    print(f"\nDone! Collected {len(results)} conversations")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    asyncio.run(main())
