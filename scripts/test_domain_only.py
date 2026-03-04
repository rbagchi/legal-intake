#!/usr/bin/env python
"""Test domain phase specifically to debug field updates."""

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


async def test_domain_phase(provider: str = "nvidia", model: str = "moonshotai/kimi-k2-instruct-0905"):
    """Test domain phase with pre-filled contact and classification data."""

    if provider == "groq" and not os.getenv("GROQ_API_KEY"):
        logger.error("Set GROQ_API_KEY environment variable")
        return
    if provider == "nvidia" and not os.getenv("NVIDIA_API_KEY"):
        logger.error("Set NVIDIA_API_KEY environment variable")
        return

    session_id = f"domain_test_{uuid.uuid4().hex[:8]}"
    logger.info(f"Starting domain phase test - session: {session_id}")

    llm_config = LLMConfig(provider=provider, model=model)
    llm = get_litellm_facade(config=llm_config)
    pipeline = IntakePipeline(llm=llm)

    user = LlamaUser(
        personality=PersonalityType.INFORMED,
        profile=UserProfileData(
            name="Casey Bennett",
            email="casey.b@email.com",
            phone="555-456-7890",
            preferred_contact="email",
            issue_summary=(
                "My landlord won't return my security deposit of $3,000. I moved out 3 months ago."
            ),
            domain_answers={
                "state": "New York",
                "deposit_amount": "$3,000",
                "has_written_lease": "yes",
                "has_photos": "yes",
            },
        ),
        model=model,
    )

    # Create state with contact and classification already complete
    state = create_initial_state(session_id)
    state["phase"] = AgentPhase.DOMAIN
    state["contact_data"] = {
        "full_name": "Casey Bennett",
        "email": "casey.b@email.com",
        "phone": "555-456-7890",
        "preferred_contact": "email",
    }
    state["issue_data"] = {
        "issue_summary": "Landlord withholding $3,000 security deposit",
        "legal_domain": "landlord_tenant",
        "domain_confirmed": True,
    }
    state["reviewed_phases"] = ["contact", "classification"]

    conversation_log = []

    try:
        # Start with domain question
        user_message = "I need help with my security deposit case."
        conversation_log.append({"turn": 0, "role": "user", "content": user_message})

        turn = 0
        max_turns = 15

        while state.get("phase") != AgentPhase.COMPLETE and turn < max_turns:
            logger.info(f"\n--- Turn {turn} ---")
            phase_str = state.get("phase").value
            completion = calculate_completion_percent(state)
            logger.info(f"Phase: {phase_str}, Completion: {completion:.0f}%")
            logger.info(f"Domain data: {state.get('domain_data', {})}")

            state, response = await pipeline.process_message(state, user_message)
            agent_message = response.content
            conversation_log.append({"turn": turn, "role": "agent", "content": agent_message})
            logger.info(f"[AGENT]: {agent_message}")

            if state.get("phase") == AgentPhase.COMPLETE:
                logger.info("Conversation completed!")
                break

            user_response = await user.respond(agent_message)
            user_message = user_response
            conversation_log.append({"turn": turn + 0.5, "role": "user", "content": user_message})
            logger.info(f"[USER]: {user_message}")

            turn += 1

        logger.info(f"\n{'=' * 60}")
        logger.info("DOMAIN PHASE TEST RESULTS")
        logger.info(f"{'=' * 60}")
        logger.info(f"Final phase: {state.get('phase').value}")
        logger.info(f"Final domain_data: {state.get('domain_data', {})}")
        logger.info(f"Turns taken: {turn}")

        logger.info(f"\n{'=' * 60}")
        logger.info("CONVERSATION TRANSCRIPT")
        logger.info(f"{'=' * 60}")
        for entry in conversation_log:
            logger.info(f"[{entry['role'].upper()}]: {entry['content']}")

    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
    finally:
        user.close()
        llm.close()


async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Test domain phase specifically")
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
    
    await test_domain_phase(args.provider, args.model)


if __name__ == "__main__":
    asyncio.run(main())
