#!/usr/bin/env python
"""Diagnostic script to test domain extraction in isolation.

Captures full API requests to debug why has_written_lease and has_photos are not being extracted.

Run: uv run python scripts/diagnose_domain_extraction.py
"""

import asyncio
import json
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

from legal_intake.llm.litellm_facade import get_litellm_facade, DomainExtraction
from legal_intake.llm.base import LLMConfig

DOMAIN_INPUTS = [
    {
        "name": "Simple affirmative",
        "input": "Yes, I have a written lease.",
        "expected": {"has_written_lease": True},
    },
    {
        "name": "Both booleans affirmative",
        "input": "I have a written lease and I took photos.",
        "expected": {"has_written_lease": True, "has_photos": True},
    },
    {
        "name": "Both booleans negative",
        "input": "No written lease, and I don't have any photos.",
        "expected": {"has_written_lease": False, "has_photos": False},
    },
    {
        "name": "Mixed with state and deposit",
        "input": "I'm in New York. My deposit was $3,000. I have a lease and photos.",
        "expected": {
            "state": "New York",
            "deposit_amount": "3000",
            "has_written_lease": True,
            "has_photos": True,
        },
    },
    {
        "name": "User correction case",
        "input": "Wait, no—I've got a written lease, and I took pictures of everything before I left.",
        "expected": {"has_written_lease": True, "has_photos": True},
    },
]


async def test_raw_extraction(provider: str = "nvidia", model: str = "moonshotai/kimi-k2-instruct-0905"):
    """Test raw LLM structured output for domain extraction."""
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_openai import ChatOpenAI

    print("\n" + "=" * 70)
    print("RAW LLM EXTRACTION TEST")
    print("=" * 70)

    config = LLMConfig(provider=provider, model=model)
    facade = get_litellm_facade(config=config)

    print(f"\nModel: {config.model}")
    print(f"\nDomainExtraction Schema:")
    schema = DomainExtraction.model_json_schema()
    print(json.dumps(schema, indent=2))

    print("\n" + "-" * 70)
    print("Testing extraction through facade...")
    print("-" * 70)

    for test_case in DOMAIN_INPUTS:
        print(f"\n--- {test_case['name']} ---")
        print(f"Input: {test_case['input']}")
        print(f"Expected: {test_case['expected']}")

        try:
            result = await facade.extract_fields(
                test_case["input"], ["has_written_lease", "has_photos", "has_checklist"], "domain"
            )
            if result:
                data = result
                print(f"Result: {data}")

                # Check for mismatches
                mismatches = []
                for key, expected_val in test_case["expected"].items():
                    actual_val = data.get(key)
                    if actual_val != expected_val:
                        mismatches.append(f"{key}: expected {expected_val}, got {actual_val}")

                if mismatches:
                    print(f"MISMATCHES: {', '.join(mismatches)}")
                else:
                    print("OK")
            else:
                print(f"Result (raw): {result}")
        except Exception as e:
            print(f"ERROR: {e}")

    facade.close()


async def test_facade_extraction(provider: str = "nvidia", model: str = "moonshotai/kimi-k2-instruct-0905"):
    """Test extraction through the LiteLLM facade."""
    print("\n" + "=" * 70)
    print("FACADE EXTRACTION TEST")
    print("=" * 70)

    config = LLMConfig(provider=provider, model=model)
    facade = get_litellm_facade(config=config)

    print(f"\nModel: {config.model}")

    for test_case in DOMAIN_INPUTS:
        print(f"\n--- {test_case['name']} ---")
        print(f"Input: {test_case['input']}")
        print(f"Expected: {test_case['expected']}")

        result = await facade.extract_fields(
            text=test_case["input"],
            fields=list(test_case["expected"].keys()),
            phase="domain",
        )

        print(f"Result: {result}")

        # Check for mismatches
        mismatches = []
        for key, expected_val in test_case["expected"].items():
            actual_val = result.get(key)
            if actual_val != expected_val:
                mismatches.append(f"{key}: expected {expected_val}, got {actual_val}")

        if mismatches:
            print(f"MISMATCHES: {', '.join(mismatches)}")
        else:
            print("OK")

    facade.close()


async def test_with_user_simulator(provider: str = "nvidia", model: str = "moonshotai/kimi-k2-instruct-0905"):
    """Test with the actual user simulator flow."""
    print("\n" + "=" * 70)
    print("USER SIMULATOR FLOW TEST")
    print("=" * 70)

    from legal_intake.simulator.llama_user import LlamaUser, PersonalityType, UserProfileData
    from legal_intake.pipeline.graph import IntakePipeline
    from legal_intake.state.conversation import create_initial_state, AgentPhase

    config = LLMConfig(provider=provider, model=model)
    llm = get_litellm_facade(config=config)
    pipeline = IntakePipeline(llm=llm)

    profile = UserProfileData(
        name="Casey Bennett",
        email="casey.b@email.com",
        phone="555-456-7890",
        preferred_contact="email",
        issue_summary="Security deposit $3,000 not returned.",
        domain_answers={
            "state": "New York",
            "deposit_amount": "$3,000",
            "has_written_lease": "yes, I have a written lease",
            "has_photos": "yes, I took photos",
        },
    )

    user = LlamaUser(
        personality=PersonalityType.INFORMED,
        profile=profile,
        model=model,
    )

    state = create_initial_state("test_domain")

    # Pre-populate contact and classification to jump to domain phase
    state["phase"] = AgentPhase.DOMAIN
    state["contact_data"] = {
        "full_name": "Casey Bennett",
        "email": "casey.b@email.com",
        "phone": "+15554567890",
        "preferred_contact": "email",
    }
    state["issue_data"] = {
        "issue_summary": "Security deposit dispute",
        "legal_domain": "landlord_tenant",
    }
    state["reviewed_phases"] = ["contact", "classification"]

    print(f"\nStarting domain phase conversation...")
    print(f"Expected domain data: {profile.domain_answers}")

    user_message = (
        "I'm in New York. My deposit was $3,000. I have a written lease and I took photos."
    )

    for turn in range(5):
        print(f"\n--- Turn {turn} ---")
        state, response = await pipeline.process_message(state, user_message)
        print(f"Agent: {response.content[:100]}...")
        print(f"Domain data: {state.get('domain_data', {})}")

        if state.get("phase") == AgentPhase.COMPLETE or state.get("phase") == AgentPhase.REVIEW:
            break

        user_message = await user.respond(response.content)
        print(f"User: {user_message[:100]}...")

    print(f"\nFinal domain data: {state.get('domain_data', {})}")

    user.close()
    llm.close()


async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Diagnose domain extraction issues")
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

    print("\n" + "=" * 70)
    print("DOMAIN EXTRACTION DIAGNOSTICS")
    print("=" * 70)

    await test_raw_extraction(args.provider, args.model)
    await test_facade_extraction(args.provider, args.model)
    # await test_with_user_simulator(args.provider, args.model)


if __name__ == "__main__":
    asyncio.run(main())
