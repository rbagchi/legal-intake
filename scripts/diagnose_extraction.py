#!/usr/bin/env python
"""Diagnostic script to test LLM extraction in isolation.

Run classification and domain phases separately to identify extraction failures.

Usage:
    uv run python scripts/diagnose_extraction.py --phase classification
    uv run python scripts/diagnose_extraction.py --phase domain
"""

import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from legal_intake.llm.litellm_facade import get_litellm_facade
from legal_intake.llm.base import BaseLLM, LLMConfig

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

CLASSIFICATION_INPUTS = [
    {
        "name": "INFORMED user - clear answer",
        "input": "My landlord won't return my $3,000 security deposit. I moved out three months ago and left the apartment in great condition, but now they're claiming damages for things that were already broken when I moved in.",
        "expected": {
            "issue_summary": "landlord withholding security deposit",
            "legal_domain": "landlord_tenant",
        },
    },
    {
        "name": "RAMBLING user - verbose answer",
        "input": "My landlord's sitting on my $3,000 security deposit—been three months since I handed back the keys—and now they're inventing these 'damages' that were already there when I moved in, like that cracked tile in the bathroom that I used to cover with a bathmat.",
        "expected": {
            "issue_summary": "landlord withholding security deposit",
            "legal_domain": "landlord_tenant",
        },
    },
    {
        "name": "Short answer",
        "input": "Landlord keeping my $3000 deposit unfairly",
        "expected": {
            "issue_summary": "security deposit dispute",
            "legal_domain": "landlord_tenant",
        },
    },
]

DOMAIN_INPUTS = [
    {
        "name": "State extraction - New York",
        "input": "The property is in New York.",
        "expected": {"state": "New York"},
    },
    {
        "name": "State and deposit",
        "input": "I live in California. My deposit was $2,500.",
        "expected": {"state": "California", "deposit_amount": "2500"},
    },
    {
        "name": "Full domain info",
        "input": "I'm in Texas. My deposit was $1,800. I have a written lease and I took photos when I moved out.",
        "expected": {
            "state": "Texas",
            "deposit_amount": "1800",
            "has_written_lease": True,
            "has_photos": True,
        },
    },
]


async def test_extraction(facade: BaseLLM, phase: str, inputs: list[dict]) -> None:
    """Test extraction for a specific phase."""
    print(f"\n{'=' * 60}")
    print(f"TESTING {phase.upper()} PHASE")
    print(f"{'=' * 60}\n")

    for i, test_case in enumerate(inputs, 1):
        print(f"\n--- Test {i}: {test_case['name']} ---")
        print(f"Input: {test_case['input'][:100]}...")
        print(f"Expected: {test_case['expected']}")

        print("\nCalling LLM...")

        result = await facade.extract_fields(
            text=test_case["input"],
            fields=list(test_case["expected"].keys()),
            phase=phase,
        )

        print(f"\nResult: {result}")

        matches_expected = all(k in result for k in test_case["expected"])
        status = "PASS" if matches_expected else "FAIL"
        print(f"Status: {status}")

        if not matches_expected:
            missing = [k for k in test_case["expected"] if k not in result]
            print(f"Missing fields: {missing}")


async def test_raw_llm_call(facade: BaseLLM) -> None:
    """Test the raw LLM to verify it's working at all."""
    print("\n" + "=" * 60)
    print("RAW LLM TEST")
    print("=" * 60 + "\n")

    print("Testing basic LLM call...")
    response = await facade.generate("Say 'hello world' and nothing else.")
    print(f"Response: {response.content}")

    print("\nTesting structured extraction...")
    result = await facade.extract_fields(
        "My landlord won't return my $3,000 security deposit.",
        ["issue_summary", "legal_domain"],
        "classification",
    )
    print(f"Extraction result: {result}")


async def main():
    parser = argparse.ArgumentParser(description="Diagnose LLM extraction issues")
    parser.add_argument(
        "--phase",
        choices=["classification", "domain", "raw", "all"],
        default="classification",
        help="Which phase to test",
    )
    parser.add_argument(
        "--model",
        default="moonshotai/kimi-k2-instruct-0905",
        help="Model to use (default: moonshotai/kimi-k2-instruct-0905)",
    )
    parser.add_argument(
        "--provider",
        choices=["groq", "nvidia", "openai"],
        default=os.getenv("LLM_PROVIDER", "nvidia"),
        help="LLM provider to use (default: from LLM_PROVIDER env var or nvidia)",
    )
    args = parser.parse_args()

    if args.provider == "groq" and not os.getenv("GROQ_API_KEY"):
        logger.error("Set GROQ_API_KEY environment variable")
        return
    if args.provider == "nvidia" and not os.getenv("NVIDIA_API_KEY"):
        logger.error("Set NVIDIA_API_KEY environment variable")
        return

    print(f"\nInitializing LLM with provider: {args.provider}")

    config = LLMConfig(provider=args.provider, model=args.model)
    facade = get_litellm_facade(config=config)

    print(f"Model: {config.model}")

    try:
        if args.phase == "raw":
            await test_raw_llm_call(facade)
        elif args.phase == "classification":
            await test_extraction(facade, "classification", CLASSIFICATION_INPUTS)
        elif args.phase == "domain":
            await test_extraction(facade, "domain", DOMAIN_INPUTS)
        elif args.phase == "all":
            await test_raw_llm_call(facade)
            await test_extraction(facade, "classification", CLASSIFICATION_INPUTS)
            await test_extraction(facade, "domain", DOMAIN_INPUTS)
    finally:
        facade.close()


if __name__ == "__main__":
    asyncio.run(main())
