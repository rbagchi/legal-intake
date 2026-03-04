#!/usr/bin/env python
"""Test personal_injury domain with external config."""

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


async def test_personal_injury():
    """Test personal_injury domain extraction."""

    session_id = f"pi_test_{uuid.uuid4().hex[:8]}"

    profile = UserProfileData(
        name="John Doe",
        email="john.doe@email.com",
        phone="555-123-4567",
        preferred_contact="email",
        issue_summary="I was injured in a car accident last month. The other driver ran a red light.",
        domain_answers={
            "state": "California",
            "incident_date": "2026-02-01",
            "injury_type": "whiplash and broken arm",
        },
    )

    llm = get_facade(LLMConfig(provider="nvidia"))
    user = LlamaUser(personality=PersonalityType.INFORMED, profile=profile)
    pipeline = IntakePipeline(llm=llm)

    state = create_initial_state(session_id)

    print(f"\n{'=' * 60}")
    print(f"PERSONAL INJURY DOMAIN TEST")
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
        print(f"  Domain Data: {state.get('domain_data', {})}\n")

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
    asyncio.run(test_personal_injury())
