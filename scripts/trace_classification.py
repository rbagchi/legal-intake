#!/usr/bin/env python
"""Trace the classification phase through the full agent flow.

Run: uv run python scripts/trace_classification.py
"""

import asyncio
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

from legal_intake.agents.react_agent import ReActInterviewAgent
from legal_intake.llm.base import LLMConfig
from legal_intake.llm.litellm_facade import get_litellm_facade
from legal_intake.state.conversation import AgentPhase, create_initial_state


async def trace_classification(provider: str = "nvidia", model: str = "moonshotai/kimi-k2-instruct-0905"):
    """Trace through classification phase step by step."""

    config = LLMConfig(provider=provider, model=model)
    llm = get_litellm_facade(config=config)
    agent = ReActInterviewAgent(llm=llm)

    state = create_initial_state("test_session_123")

    # Simulate contact phase completion
    state["phase"] = AgentPhase.CLASSIFICATION
    state["contact_data"] = {
        "full_name": "Casey Bennett",
        "email": "casey.b@email.com",
        "phone": "+15554567890",
        "preferred_contact": "email",
    }
    state["reviewed_phases"] = ["contact"]

    print("\n" + "=" * 60)
    print("INITIAL STATE")
    print("=" * 60)
    print(f"Phase: {state['phase']}")
    print(f"Issue data: {state.get('issue_data', {})}")
    print(f"Reviewed phases: {state.get('reviewed_phases', [])}")

    user_message = "My landlord won't return my $3,000 security deposit. I moved out three months ago and left the apartment in great condition, but now they're claiming damages for things that were already broken when I moved in."

    print("\n" + "=" * 60)
    print("USER MESSAGE")
    print("=" * 60)
    print(user_message)

    print("\n" + "=" * 60)
    print("PROCESSING TURN 1")
    print("=" * 60)

    state, response = await agent.process_turn(state, user_message)

    print(f"\nAgent response: {response.content}")
    print(f"Action taken: {response.action_taken}")
    print(f"\nState after turn 1:")
    print(f"  Phase: {state['phase']}")
    print(f"  Issue data: {state.get('issue_data', {})}")
    print(f"  Missing fields: {state.get('missing_fields', [])}")
    print(f"  Reviewed phases: {state.get('reviewed_phases', [])}")
    print(f"  Awaiting review: {state.get('awaiting_review_confirmation', False)}")

    if response.reasoning:
        print("\nReasoning trace:")
        for r in response.reasoning:
            print(f"  {r}")

    # Try a second turn to see what happens
    print("\n" + "=" * 60)
    print("PROCESSING TURN 2")
    print("=" * 60)

    user_message2 = "Yes that's correct"
    print(f"User message: {user_message2}")

    state, response = await agent.process_turn(state, user_message2)

    print(f"\nAgent response: {response.content}")
    print(f"Action taken: {response.action_taken}")
    print(f"\nState after turn 2:")
    print(f"  Phase: {state['phase']}")
    print(f"  Issue data: {state.get('issue_data', {})}")
    print(f"  Missing fields: {state.get('missing_fields', [])}")
    print(f"  Reviewed phases: {state.get('reviewed_phases', [])}")
    print(f"  Awaiting review: {state.get('awaiting_review_confirmation', False)}")

    if response.reasoning:
        print("\nReasoning trace:")
        for r in response.reasoning:
            print(f"  {r}")

    llm.close()


async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Trace classification phase")
    parser.add_argument(
        "--provider",
        choices=["groq", "nvidia"],
        default=os.getenv("LLM_PROVIDER", "nvidia"),
        help="LLM provider to use (default: from LLM_PROVIDER env var or nvidia)",
    )
    parser.add_argument(
        "--model",
        default="moonshotai/kimi-k2-instruct-0905",
        help="Model to use (default: moonshotai/kimi-k2-instruct-0905)",
    )
    args = parser.parse_args()
    
    if args.provider == "groq" and not os.getenv("GROQ_API_KEY"):
        logger.error("Set GROQ_API_KEY environment variable")
        return
    if args.provider == "nvidia" and not os.getenv("NVIDIA_API_KEY"):
        logger.error("Set NVIDIA_API_KEY environment variable")
        return
    
    await trace_classification(args.provider, args.model)


if __name__ == "__main__":
    asyncio.run(main())
