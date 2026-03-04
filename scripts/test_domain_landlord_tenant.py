#!/usr/bin/env python
"""Test landlord_tenant domain with external config."""

import asyncio
import os
import uuid

from dotenv import load_dotenv

load_dotenv()

import logging

logging.basicConfig(level=logging.INFO)

from legal_intake.llm import get_facade
from legal_intake.llm.base import LLMConfig
from legal_intake.pipeline.graph import IntakePipeline
from legal_intake.simulator.llama_user import LlamaUser, PersonalityType, UserProfileData
from legal_intake.state.conversation import create_initial_state, calculate_completion_percent


async def test_landlord_tenant():
    """Test landlord_tenant domain extraction."""

    session_id = f"lt_test_{uuid.uuid4().hex[:8]}"

    # Landlord/tenant specific profile
    profile = UserProfileData(
        name="Sarah Miller",
        email="sarah.miller@email.com",
        phone="555-987-6543",
        preferred_contact="email",
        issue_summary="My landlord won't return my $3,000 security deposit. I moved out 3 months ago and left the apartment in perfect condition.",
        domain_answers={
            "state": "New York",
            "deposit_amount": "$3,000",
            "has_written_lease": True,
            "has_photos": True,
        },
    )

    # Agent on nvidia, user on groq
    llm = get_facade(LLMConfig(provider="nvidia"))
    user = LlamaUser(personality=PersonalityType.INFORMED, profile=profile)  # defaults to groq
    pipeline = IntakePipeline(llm=llm)

    state = create_initial_state(session_id)

    print(f"\n{'=' * 60}")
    print(f"LANDLORD/TENANT DOMAIN TEST")
    print(f"{'=' * 60}\n")

    user_message = await user.start_conversation()
    print(f"[User]: {user_message}\n")

    turn = 0
    max_turns = 15

    while state.get("phase") != "complete" and turn < max_turns:
        state, response = await pipeline.process_message(state, user_message)
        agent_message = response.content

        print(f"[Agent]: {agent_message}\n")
        print(
            f"  Phase: {state.get('phase')}, Completion: {calculate_completion_percent(state):.0f}%"
        )

        domain_data = state.get("domain_data", {})
        if domain_data:
            print(f"  Domain Data: {domain_data}")

        if state.get("phase") == "complete":
            break

        user_response = await user.respond(agent_message)
        user_message = user_response
        print(f"[User]: {user_message}\n")

        turn += 1

    print(f"\n{'=' * 60}")
    print(f"FINAL STATE")
    print(f"{'=' * 60}")
    print(f"Phase: {state.get('phase')}")
    print(f"Turns: {turn}")
    print(f"Contact Data: {state.get('contact_data', {})}")
    print(f"Issue Data: {state.get('issue_data', {})}")
    print(f"Domain Data: {state.get('domain_data', {})}")

    user.close()
    llm.close()


if __name__ == "__main__":
    asyncio.run(test_landlord_tenant())
