#!/usr/bin/env python3
"""E2E empathy evaluation script.

Runs complete conversations through the pipeline and evaluates
empathy quality using keyword detection.

Usage:
    python scripts/evaluate_empathy.py [--domain DOMAIN] [--verbose]
"""

import asyncio
import re
import sys
from dataclasses import dataclass
from typing import Any

import yaml


@dataclass
class EmpathyScore:
    acknowledgment_count: int = 0
    validation_count: int = 0
    reassurance_count: int = 0
    reflection_count: int = 0
    total_agent_responses: int = 0

    @property
    def acknowledgment_rate(self) -> float:
        if self.total_agent_responses == 0:
            return 0.0
        return self.acknowledgment_count / self.total_agent_responses

    @property
    def validation_rate(self) -> float:
        if self.total_agent_responses == 0:
            return 0.0
        return self.validation_count / self.total_agent_responses

    @property
    def reassurance_rate(self) -> float:
        if self.total_agent_responses == 0:
            return 0.0
        return self.reassurance_count / self.total_agent_responses

    @property
    def overall_score(self) -> float:
        if self.total_agent_responses == 0:
            return 0.0
        total = (
            self.acknowledgment_count
            + self.validation_count
            + self.reassurance_count
            + self.reflection_count
        )
        return total / self.total_agent_responses


ACK_PATTERNS = [
    r"\bi understand\b",
    r"\bi can (hear|tell|see|imagine)\b",
    r"\bthank you for (reaching out|contacting)\b",
    r"\bi want you to know\b",
    r"\bi'm here to help\b",
    r"\bwe're here to support\b",
]

VALIDATION_PATTERNS = [
    r"\bthat's? (really |very )?(stressful|difficult|overwhelming|hard)\b",
    r"\bi can (understand|imagine) (why|how)\b",
    r"\bit'?s? completely normal\b",
    r"\bthat sounds (really |very )?(frustrating|stressful|scary)\b",
    r"\byou'?re? not alone\b",
]

REASSURANCE_PATTERNS = [
    r"\byou'?ve? taken the right (first )?step\b",
    r"\bwe'?ll? work through this (together)?\b",
    r"\bwe can help\b",
    r"\bthere are (legal )?options\b",
    r"\byou don'?t have to face this alone\b",
    r"\blet me help\b",
    r"\byou'?re? doing (great|okay|all right)\b",
]

REFLECTION_PATTERNS = [
    r"\bso what (i'm|i am) hearing (is|that)\b",
    r"\bit sounds like\b",
    r"\blet me make sure i understand\b",
    r"\bif i'?m understanding correctly\b",
]

STRESS_INDICATORS = [
    r"\bworried\b",
    r"\bstressed\b",
    r"\banxious\b",
    r"\bscared\b",
    r"\bafraid\b",
    r"\boverwhelmed\b",
    r"\bfrustrated\b",
    r"\bdon't know what to do\b",
    r"\bhelp me\b",
]


def load_empathy_patterns() -> dict[str, list[str]]:
    """Load empathy patterns from interview_prompts.yaml."""
    config_path = "src/legal_intake/config/agents/interview_prompts.yaml"
    try:
        with open(config_path) as f:
            config = yaml.safe_load(f)
        if config and "empathy_framework" in config:
            return config["empathy_framework"]
    except Exception:
        pass
    return {}


def analyze_empathy(text: str, empathy_patterns: dict[str, list[str]]) -> EmpathyScore:
    """Analyze text for empathy indicators."""
    score = EmpathyScore()
    text_lower = text.lower()

    score.acknowledgment_count = sum(
        1
        for p in (ACK_PATTERNS + empathy_patterns.get("acknowledgment_patterns", []))
        if re.search(p, text_lower, re.IGNORECASE)
    )

    score.validation_count = sum(
        1
        for p in (VALIDATION_PATTERNS + empathy_patterns.get("validation_patterns", []))
        if re.search(p, text_lower, re.IGNORECASE)
    )

    score.reassurance_count = sum(
        1
        for p in (REASSURANCE_PATTERNS + empathy_patterns.get("reassurance_patterns", []))
        if re.search(p, text_lower, re.IGNORECASE)
    )

    score.reflection_count = sum(
        1
        for p in (REFLECTION_PATTERNS + empathy_patterns.get("reflection_patterns", []))
        if re.search(p, text_lower, re.IGNORECASE)
    )

    return score


def detect_stress(text: str) -> bool:
    """Detect if user message indicates stress."""
    text_lower = text.lower()
    return any(re.search(p, text_lower) for p in STRESS_INDICATORS)


async def run_conversation(llm: Any, agent: Any, user: Any) -> dict[str, Any]:
    """Run a complete conversation and return results."""
    from legal_intake.state.conversation import (
        AgentPhase,
        create_initial_state,
        get_missing_fields_for_phase,
    )

    state = create_initial_state("eval-session")
    conversation = []
    total_agent_messages = 0

    _, first_response = await agent.process_turn(state, "")
    conversation.append({"role": "agent", "content": first_response.content})
    total_agent_messages += 1

    max_turns = 25
    turn = 0
    for _ in range(max_turns):
        missing = get_missing_fields_for_phase(state)
        if not missing:
            user_response = user._get_confirmation_response()
        else:
            question = state.get("current_question", "")
            user_response = user.respond_to_question(question, missing)

        if not user_response:
            break

        conversation.append({"role": "user", "content": user_response})
        _ = detect_stress(user_response)

        state, agent_response = await agent.process_turn(state, user_response)
        conversation.append({"role": "agent", "content": agent_response.content})
        total_agent_messages += 1
        turn += 1

        if (
            state.get("phase") in [AgentPhase.COMPLETE, AgentPhase.REVIEW]
            and agent_response.is_complete
        ):
            break

    return {
        "conversation": conversation,
        "total_turns": turn + 1,
        "total_agent_messages": total_agent_messages,
        "phase": state.get("phase", "unknown").value
        if hasattr(state.get("phase"), "value")
        else str(state.get("phase")),
        "completed": state.get("phase") == AgentPhase.COMPLETE,
        "contact_data": state.get("contact_data", {}),
    }


async def evaluate_empathy(
    domain: str = "landlord_tenant", verbose: bool = False
) -> dict[str, Any]:
    """Evaluate empathy for a domain."""
    from legal_intake.agents.base import AgentConfig
    from legal_intake.agents.react_agent import ReActInterviewAgent
    from legal_intake.llm.dumb import DumbLLM
    from legal_intake.simulator.dumb_user import DumbUser

    empathy_patterns = load_empathy_patterns()

    test_scenarios = [
        {
            "name": "Standard flow",
            "user": DumbUser(
                contact_answers={
                    "full_name": "John Smith",
                    "email": "john@example.com",
                    "phone": "415-555-1234",
                    "preferred_contact": "email",
                },
                issue_description="My landlord won't return my security deposit.",
                domain_answers={
                    "state": "California",
                    "deposit_amount": "$2,000",
                    "has_written_lease": "yes",
                    "has_photos": "yes",
                },
            ),
        },
        {
            "name": "Stressed user",
            "user": DumbUser(
                contact_answers={
                    "full_name": "Jane Doe",
                    "email": "jane@test.com",
                    "phone": "555-123-4567",
                    "preferred_contact": "phone",
                },
                issue_description="I'm so stressed and don't know what to do. "
                "My landlord is ignoring me and I'm worried about losing my home.",
                domain_answers={
                    "state": "New York",
                    "deposit_amount": "$1,500",
                    "has_written_lease": "yes",
                },
            ),
        },
    ]

    results = []
    for scenario in test_scenarios:
        llm = DumbLLM()
        config = AgentConfig()
        agent = ReActInterviewAgent(llm, config)

        user = scenario["user"]
        result = await run_conversation(llm, agent, user)
        result["scenario"] = scenario["name"]

        aggregate_score = EmpathyScore()
        for msg in result["conversation"]:
            if msg["role"] == "agent":
                msg_score = analyze_empathy(msg["content"], empathy_patterns)
                aggregate_score.acknowledgment_count += msg_score.acknowledgment_count
                aggregate_score.validation_count += msg_score.validation_count
                aggregate_score.reassurance_count += msg_score.reassurance_count
                aggregate_score.reflection_count += msg_score.reflection_count
                aggregate_score.total_agent_responses += 1

        result["empathy_score"] = aggregate_score
        results.append(result)

        if verbose:
            print(f"\n=== {scenario['name']} ===")
            print(f"Turns: {result['total_turns']}")
            print(f"Completed: {result['completed']}")
            print(f"Ack rate: {aggregate_score.acknowledgment_rate:.1%}")
            print(f"Validation rate: {aggregate_score.validation_rate:.1%}")
            print(f"Reassurance rate: {aggregate_score.reassurance_rate:.1%}")
            print(f"Overall empathy: {aggregate_score.overall_score:.1%}")

    return {"domain": domain, "scenarios": results}


async def main():
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate empathy in conversations")
    parser.add_argument(
        "--domain",
        default="landlord_tenant",
        help="Domain to evaluate (default: landlord_tenant)",
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    args = parser.parse_args()

    print(f"Running empathy evaluation for domain: {args.domain}")
    results = await evaluate_empathy(args.domain, args.verbose)

    print("\n=== SUMMARY ===")
    total_acks = 0
    total_validations = 0
    total_reassurances = 0
    total_responses = 0

    for scenario in results["scenarios"]:
        score = scenario["empathy_score"]
        total_acks += score.acknowledgment_count
        total_validations += score.validation_count
        total_reassurances += score.reassurance_count
        total_responses += score.total_agent_responses

    if total_responses > 0:
        print(f"Total agent responses: {total_responses}")
        print(f"Acknowledgments: {total_acks} ({total_acks / total_responses:.1%})")
        print(f"Validations: {total_validations} ({total_validations / total_responses:.1%})")
        print(f"Reassurances: {total_reassurances} ({total_reassurances / total_responses:.1%})")
    else:
        print("No agent responses to evaluate")

    completion_rate = sum(1 for s in results["scenarios"] if s["completed"]) / len(
        results["scenarios"]
    )
    print(f"\nCompletion rate: {completion_rate:.0%}")

    if completion_rate < 0.95:
        print("WARNING: Completion rate below 95% - possible regression!")
        sys.exit(1)
    else:
        print("\n✓ Empathy evaluation complete - no regressions detected")
        sys.exit(0)


if __name__ == "__main__":
    asyncio.run(main())
