#!/usr/bin/env python
"""Quick adversarial test script for LLM rate limiting.

Tests different personalities to see if we hit rate limits.
Run with: python scripts/test_adversarial.py
Supports separate agent and user providers:
  --agent-provider, --agent-model for the intake agent
  --user-provider, --user-model for the user simulator
"""

import asyncio
import logging
import os
import sys
import uuid

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from legal_intake.llm.base import LLMConfig  # noqa: E402
from legal_intake.llm.litellm_facade import get_litellm_facade  # noqa: E402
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


async def run_single_conversation(
    personality: PersonalityType,
    profile: UserProfileData,
    max_turns: int = 25,
    agent_provider: str = "nvidia",
    agent_model: str = "moonshotai/kimi-k2-instruct-0905",
    user_provider: str = "groq",
    user_model: str = "moonshotai/kimi-k2-instruct-0905",
) -> tuple[bool, int, str, list[dict]]:
    """Run a single conversation test.

    Returns:
        Tuple of (success, turns_completed, session_id, conversation_log)
    """
    session_id = f"test_{uuid.uuid4().hex[:8]}"
    logger.info(f"Starting {personality.value} test - session: {session_id}")

    # Use specified provider for agent
    agent_config = LLMConfig(provider=agent_provider, model=agent_model)
    llm = get_litellm_facade(config=agent_config)
    pipeline = IntakePipeline(llm=llm)

    user = LlamaUser(
        personality=personality,
        profile=profile,
        provider=user_provider,
        model=user_model,  # Better personality consistency
    )

    state = create_initial_state(session_id)
    conversation_log = []

    try:
        user_message = await user.start_conversation()
        conversation_log.append({"turn": 0, "role": "user", "content": user_message})
        logger.info(f"[{session_id}] User starts: {user_message[:50]}...")

        turn = 0
        while state.get("phase") != AgentPhase.COMPLETE and turn < max_turns:
            state, response = await pipeline.process_message(state, user_message)
            agent_message = response.content
            conversation_log.append({"turn": turn, "role": "agent", "content": agent_message})

            completion = calculate_completion_percent(state)
            phase = state.get("phase")
            phase_value = phase.value if phase else None
            logger.info(
                f"[{session_id}] Turn {turn}: phase={phase_value}, completion={completion:.0f}%"
            )

            if state.get("phase") == AgentPhase.COMPLETE:
                logger.info(f"[{session_id}] Conversation completed!")
                return True, turn, session_id, conversation_log

            user_response = await user.respond(agent_message)
            user_message = user_response
            conversation_log.append({"turn": turn + 0.5, "role": "user", "content": user_message})
            turn += 1

        logger.warning(f"[{session_id}] Max turns ({max_turns}) reached without completion")
        return False, turn, session_id, conversation_log

    except Exception as e:
        logger.error(f"[{session_id}] Error: {e}")
        return False, 0, session_id, conversation_log
    finally:
        user.close()
        llm.close()


async def main():
    """Run adversarial tests with different personalities."""
    import argparse

    parser = argparse.ArgumentParser(description="Run adversarial conversation tests")
    parser.add_argument(
        "--personalities",
        "-p",
        nargs="*",
        choices=["informed", "confused", "suspicious", "rambling", "hostile"],
        default=None,
        help="Personalities to test (default: all)",
    )
    parser.add_argument(
        "--max-turns",
        "-t",
        type=int,
        default=25,
        help="Maximum turns per conversation (default: 25)",
    )
    parser.add_argument(
        "--agent-provider",
        choices=["groq", "nvidia"],
        default=os.getenv("AGENT_PROVIDER", "nvidia"),
        help="LLM provider for agent (default: from AGENT_PROVIDER env var or nvidia)",
    )
    parser.add_argument(
        "--agent-model",
        default="moonshotai/kimi-k2-instruct-0905",
        help="Model for agent (default: moonshotai/kimi-k2-instruct-0905)",
    )
    parser.add_argument(
        "--user-provider",
        choices=["groq", "nvidia"],
        default=os.getenv("USER_PROVIDER", "groq"),
        help="LLM provider for user simulator (default: from USER_PROVIDER env var or groq)",
    )
    parser.add_argument(
        "--user-model",
        default="moonshotai/kimi-k2-instruct-0905",
        help="Model for user simulator (default: moonshotai/kimi-k2-instruct-0905)",
    )
    args = parser.parse_args()

    if args.agent_provider == "groq" and not os.getenv("GROQ_API_KEY"):
        logger.error("Set GROQ_API_KEY environment variable for agent")
        return
    if args.agent_provider == "nvidia" and not os.getenv("NVIDIA_API_KEY"):
        logger.error("Set NVIDIA_API_KEY environment variable for agent")
        return
    if args.user_provider == "groq" and not os.getenv("GROQ_API_KEY"):
        logger.error("Set GROQ_API_KEY environment variable for user simulator")
        return
    if args.user_provider == "nvidia" and not os.getenv("NVIDIA_API_KEY"):
        logger.error("Set NVIDIA_API_KEY environment variable for user simulator")
        return

    profile = UserProfileData(
        name="Casey Bennett",
        email="casey.b@email.com",
        phone="555-456-7890",
        preferred_contact="email",
        issue_summary=(
            "My landlord won't return my security deposit of $3,000. "
            "I moved out 3 months ago and left the apartment in great condition. "
            "They're claiming damages for things that were already broken."
        ),
        domain_answers={
            "state": "New York",
            "deposit_amount": "$3,000",
            "has_written_lease": "yes",
            "has_photos": "yes",
        },
    )

    personalities_to_test = [
        PersonalityType.INFORMED,
    ]

    logger.info("=" * 60)
    logger.info("ADVERSARIAL TEST STARTING")
    logger.info("=" * 60)

    results = []
    for personality in personalities_to_test:
        logger.info(f"\n--- Testing {personality.value.upper()} personality ---")
        success, turns, session_id, conv_log = await run_single_conversation(
            personality=personality,
            profile=profile,
            max_turns=args.max_turns,
            agent_provider=args.agent_provider,
            agent_model=args.agent_model,
            user_provider=args.user_provider,
            user_model=args.user_model,
        )
        results.append((personality.value, success, turns, session_id, conv_log))
        await asyncio.sleep(2)

    logger.info("\n" + "=" * 60)
    logger.info("ADVERSARIAL TEST RESULTS")
    logger.info("=" * 60)
    for personality, success, turns, session_id, conv_log in results:
        status = "SUCCESS" if success else "FAILED"
        logger.info(f"{personality:12s}: {status} (turns: {turns}, session: {session_id})")

        # Print full conversation
        logger.info(f"\n{'=' * 60}")
        logger.info("FULL CONVERSATION TRANSCRIPT")
        logger.info(f"{'=' * 60}\n")
        for entry in conv_log:
            role = entry["role"].upper()
            content = entry["content"]
            logger.info(f"[{role}]: {content}\n")


if __name__ == "__main__":
    asyncio.run(main())
