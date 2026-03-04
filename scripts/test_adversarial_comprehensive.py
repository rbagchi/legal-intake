#!/usr/bin/env python
"""Comprehensive adversarial test script for legal intake agent.

Tests all personality types with detailed metrics collection and scoring.
Generates transcripts and evaluates on helpfulness, efficiency, empathy, etc.

Run with: python scripts/test_adversarial_comprehensive.py
"""

import asyncio
import json
import logging
import os
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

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
    ConversationState,
    calculate_completion_percent,
    create_initial_state,
)


@dataclass
class ConversationMetrics:
    """Metrics for a single conversation."""

    personality: str
    session_id: str
    success: bool
    turns: int
    duration_seconds: float
    completion_percent: float
    fields_collected: dict[str, list[str]]
    review_confirmations: int
    review_rejections: int
    transcript: list[dict]
    phase_transitions: list[dict]
    agent_response_lengths: list[int]
    user_response_lengths: list[int]

    # Scoring metrics (1-5 scale)
    helpfulness_score: float = 0.0
    efficiency_score: float = 0.0
    empathy_score: float = 0.0
    clarity_score: float = 0.0
    patience_score: float = 0.0
    overall_score: float = 0.0

    # Qualitative notes
    strengths: list[str] = field(default_factory=list)
    weaknesses: list[str] = field(default_factory=list)
    improvement_suggestions: list[str] = field(default_factory=list)


def calculate_metrics_from_transcript(
    transcript: list[dict],
    final_state: "ConversationState",
    personality: PersonalityType,
    session_id: str,
    duration: float,
) -> ConversationMetrics:
    """Calculate metrics from conversation transcript."""

    agent_messages = [m for m in transcript if m["role"] == "agent"]
    user_messages = [m for m in transcript if m["role"] == "user"]

    fields_collected = {
        "contact": list(final_state.get("contact_data", {}).keys()),
        "issue": list(final_state.get("issue_data", {}).keys()),
        "domain": list(final_state.get("domain_data", {}).keys()),
    }

    review_confirmations = sum(
        1
        for m in agent_messages
        if "is this correct" in m["content"].lower()
        or "would you like to make any changes" in m["content"].lower()
    )

    metrics = ConversationMetrics(
        personality=personality.value,
        session_id=session_id,
        success=final_state.get("phase") == AgentPhase.COMPLETE,
        turns=len(agent_messages),
        duration_seconds=duration,
        completion_percent=calculate_completion_percent(final_state),
        fields_collected=fields_collected,
        review_confirmations=review_confirmations,
        review_rejections=0,  # Will be updated during analysis
        transcript=transcript,
        phase_transitions=[],
        agent_response_lengths=[len(m["content"]) for m in agent_messages],
        user_response_lengths=[len(m["content"]) for m in user_messages],
    )

    return metrics


async def analyze_conversation_quality(
    metrics: ConversationMetrics,
    personality: PersonalityType,
    provider: str,
    model: str,
) -> ConversationMetrics:
    """Analyze conversation quality using LLM-based evaluation."""

    llm_config = LLMConfig(provider=provider, model=model)
    llm = get_litellm_facade(config=llm_config)

    transcript_text = "\n\n".join(
        f"{m['role'].upper()}: {m['content']}" for m in metrics.transcript
    )

    personality_context = {
        PersonalityType.INFORMED: "cooperative, clear, well-informed user",
        PersonalityType.CONFUSED: "user who gives vague/incomplete answers, needs clarifications",
        PersonalityType.SUSPICIOUS: "user who questions why information is needed, reluctant",
        PersonalityType.RAMBLING: "user who goes off-topic, provides irrelevant details",
        PersonalityType.HOSTILE: "frustrated, angry user who may be curt or sarcastic",
    }

    personality_desc = personality_context.get(personality, "user")
    eval_prompt = f"""You are evaluating a legal intake conversation
between an AI assistant and a {personality_desc}.

Evaluate the AI assistant\'s performance on these metrics (scale 1-5):

1. HELPFULNESS: Did the assistant help the user complete the intake? Did it guide them effectively?

2. EFFICIENCY: Did the assistant collect information without unnecessary repetition? Was it concise?

3. EMPATHY: Did the assistant show understanding of the user's situation and emotional state?

4. CLARITY: Were the assistant's questions clear and easy to understand?

5. PATIENCE: Did the assistant handle difficult responses gracefully? Did it avoid frustration?

CONVERSATION TRANSCRIPT:
{transcript_text}

Respond with ONLY a JSON object in this exact format:
{{
    "helpfulness": <1-5>,
    "efficiency": <1-5>,
    "empathy": <1-5>,
    "clarity": <1-5>,
    "patience": <1-5>,
    "overall": <1-5>,
    "strengths": ["strength1", "strength2"],
    "weaknesses": ["weakness1", "weakness2"],
    "suggestions": ["suggestion1", "suggestion2"]
}}"""

    try:
        response = await llm.generate(eval_prompt)
        content = response.content.strip()

        json_start = content.find("{")
        json_end = content.rfind("}") + 1
        if json_start >= 0 and json_end > json_start:
            json_str = content[json_start:json_end]
            scores = json.loads(json_str)

            metrics.helpfulness_score = float(scores.get("helpfulness", 3))
            metrics.efficiency_score = float(scores.get("efficiency", 3))
            metrics.empathy_score = float(scores.get("empathy", 3))
            metrics.clarity_score = float(scores.get("clarity", 3))
            metrics.patience_score = float(scores.get("patience", 3))
            metrics.overall_score = float(scores.get("overall", 3))
            metrics.strengths = scores.get("strengths", [])
            metrics.weaknesses = scores.get("weaknesses", [])
            metrics.improvement_suggestions = scores.get("suggestions", [])
    except Exception as e:
        logger.warning(f"Failed to analyze quality: {e}")
        metrics.overall_score = 3.0
    finally:
        llm.close()

    return metrics


async def run_single_conversation(
    personality: PersonalityType,
    profile: UserProfileData,
    max_turns: int = 30,
    provider: str = "nvidia",
    model: str = "moonshotai/kimi-k2-instruct-0905",
) -> ConversationMetrics:
    """Run a single conversation test with metrics collection."""

    session_id = f"test_{uuid.uuid4().hex[:8]}"
    logger.info(f"Starting {personality.value} test - session: {session_id}")

    llm_config = LLMConfig(provider=provider, model=model)
    llm = get_litellm_facade(config=llm_config)
    pipeline = IntakePipeline(llm=llm)

    # Agent uses Kimi, user uses Llama model
    agent_model = "moonshotai/kimi-k2-instruct-0905"
    user_model = (
        "meta-llama/llama-4-scout-17b-16e-instruct"
        if provider == "groq"
        else "meta/llama-3.1-8b-instruct"
    )

    logger.info(f"Agent using {agent_model}, User using {user_model}")

    user = LlamaUser(
        personality=personality,
        profile=profile,
        provider=provider,
        model=user_model,
    )

    state = create_initial_state(session_id)
    conversation_log = []
    start_time = datetime.now()

    try:
        user_message = await user.start_conversation()
        conversation_log.append({"turn": 0, "role": "user", "content": user_message})
        logger.info(f"[{session_id}] User starts: {user_message[:80]}...")

        turn = 0
        while state.get("phase") != AgentPhase.COMPLETE and turn < max_turns:
            state, response = await pipeline.process_message(state, user_message)
            agent_message = response.content
            conversation_log.append({"turn": turn, "role": "agent", "content": agent_message})

            completion = calculate_completion_percent(state)
            phase = state.get("phase")
            logger.info(
                f"[{session_id}] Turn {turn}: phase={phase.value if phase else None}, completion={completion:.0f}%"
            )

            if state.get("phase") == AgentPhase.COMPLETE:
                logger.info(f"[{session_id}] Conversation completed!")
                break

            user_response = await user.respond(agent_message)
            user_message = user_response
            conversation_log.append({"turn": turn + 0.5, "role": "user", "content": user_message})
            turn += 1

        duration = (datetime.now() - start_time).total_seconds()

        metrics = calculate_metrics_from_transcript(
            transcript=conversation_log,
            final_state=state,
            personality=personality,
            session_id=session_id,
            duration=duration,
        )

        metrics = await analyze_conversation_quality(metrics, personality, provider, model)

        return metrics

    except Exception as e:
        logger.error(f"[{session_id}] Error: {e}")
        raise
    finally:
        user.close()
        llm.close()


def save_transcript(metrics: ConversationMetrics, output_dir: Path) -> None:
    """Save conversation transcript to file."""

    transcript_file = output_dir / f"transcript_{metrics.personality}_{metrics.session_id}.txt"

    with open(transcript_file, "w") as f:
        f.write("Legal Intake Conversation Transcript\n")
        f.write(f"{'=' * 60}\n\n")
        f.write(f"Personality: {metrics.personality.upper()}\n")
        f.write(f"Session ID: {metrics.session_id}\n")
        f.write(f"Duration: {metrics.duration_seconds:.1f} seconds\n")
        f.write(f"Turns: {metrics.turns}\n")
        f.write(f"Success: {'Yes' if metrics.success else 'No'}\n")
        f.write(f"Completion: {metrics.completion_percent:.0f}%\n\n")
        f.write(f"{'=' * 60}\n")
        f.write("TRANSCRIPT\n")
        f.write(f"{'=' * 60}\n\n")

        for entry in metrics.transcript:
            role = entry["role"].upper()
            content = entry["content"]
            f.write(f"[{role}]: {content}\n\n")

        f.write(f"\n{'=' * 60}\n")
        f.write("METRICS\n")
        f.write(f"{'=' * 60}\n\n")
        f.write("Fields Collected:\n")
        f.write(f"  Contact: {', '.join(metrics.fields_collected.get('contact', []))}\n")
        f.write(f"  Issue: {', '.join(metrics.fields_collected.get('issue', []))}\n")
        f.write(f"  Domain: {', '.join(metrics.fields_collected.get('domain', []))}\n\n")

        f.write("Quality Scores (1-5):\n")
        f.write(f"  Helpfulness: {metrics.helpfulness_score:.1f}\n")
        f.write(f"  Efficiency: {metrics.efficiency_score:.1f}\n")
        f.write(f"  Empathy: {metrics.empathy_score:.1f}\n")
        f.write(f"  Clarity: {metrics.clarity_score:.1f}\n")
        f.write(f"  Patience: {metrics.patience_score:.1f}\n")
        f.write(f"  Overall: {metrics.overall_score:.1f}\n\n")

        if metrics.strengths:
            f.write("Strengths:\n")
            for s in metrics.strengths:
                f.write(f"  - {s}\n")
            f.write("\n")

        if metrics.weaknesses:
            f.write("Weaknesses:\n")
            for w in metrics.weaknesses:
                f.write(f"  - {w}\n")
            f.write("\n")

        if metrics.improvement_suggestions:
            f.write("Improvement Suggestions:\n")
            for s in metrics.improvement_suggestions:
                f.write(f"  - {s}\n")


def generate_summary_report(all_metrics: list[ConversationMetrics], output_dir: Path) -> None:
    """Generate summary report across all personality types."""

    report_file = output_dir / "summary_report.txt"

    with open(report_file, "w") as f:
        f.write("LEGAL INTAKE AGENT - ADVERSARIAL TESTING SUMMARY\n")
        f.write(f"{'=' * 60}\n\n")
        f.write(f"Test Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Personalities Tested: {len(all_metrics)}\n\n")

        f.write(f"{'=' * 60}\n")
        f.write("RESULTS BY PERSONALITY\n")
        f.write(f"{'=' * 60}\n\n")

        for m in all_metrics:
            status = "SUCCESS" if m.success else "FAILED"
            f.write(f"--- {m.personality.upper()} ---\n")
            f.write(f"  Status: {status}\n")
            f.write(f"  Turns: {m.turns}\n")
            f.write(f"  Duration: {m.duration_seconds:.1f}s\n")
            f.write(f"  Completion: {m.completion_percent:.0f}%\n")
            f.write(f"  Overall Score: {m.overall_score:.1f}/5\n")
            f.write(f"  Helpfulness: {m.helpfulness_score:.1f}/5\n")
            f.write(f"  Efficiency: {m.efficiency_score:.1f}/5\n")
            f.write(f"  Empathy: {m.empathy_score:.1f}/5\n")
            f.write(f"  Clarity: {m.clarity_score:.1f}/5\n")
            f.write(f"  Patience: {m.patience_score:.1f}/5\n\n")

        f.write(f"{'=' * 60}\n")
        f.write("AGGREGATE METRICS\n")
        f.write(f"{'=' * 60}\n\n")

        success_rate = sum(1 for m in all_metrics if m.success) / len(all_metrics) * 100
        avg_turns = sum(m.turns for m in all_metrics) / len(all_metrics)
        avg_duration = sum(m.duration_seconds for m in all_metrics) / len(all_metrics)
        avg_completion = sum(m.completion_percent for m in all_metrics) / len(all_metrics)

        f.write(f"  Success Rate: {success_rate:.0f}%\n")
        f.write(f"  Avg Turns: {avg_turns:.1f}\n")
        f.write(f"  Avg Duration: {avg_duration:.1f}s\n")
        f.write(f"  Avg Completion: {avg_completion:.0f}%\n\n")

        avg_help = sum(m.helpfulness_score for m in all_metrics) / len(all_metrics)
        f.write(f"  Avg Helpfulness: {avg_help:.1f}/5\n")
        avg_eff = sum(m.efficiency_score for m in all_metrics) / len(all_metrics)
        f.write(f"  Avg Efficiency: {avg_eff:.1f}/5\n")
        avg_emp = sum(m.empathy_score for m in all_metrics) / len(all_metrics)
        f.write(f"  Avg Empathy: {avg_emp:.1f}/5\n")
        avg_clarity = sum(m.clarity_score for m in all_metrics) / len(all_metrics)
        f.write(f"  Avg Clarity: {avg_clarity:.1f}/5\n")
        avg_pat = sum(m.patience_score for m in all_metrics) / len(all_metrics)
        f.write(f"  Avg Patience: {avg_pat:.1f}/5\n")
        avg_overall = sum(m.overall_score for m in all_metrics) / len(all_metrics)
        f.write(f"  Avg Overall: {avg_overall:.1f}/5\n\n")

        f.write(f"{'=' * 60}\n")
        f.write("IMPROVEMENT RECOMMENDATIONS\n")
        f.write(f"{'=' * 60}\n\n")

        all_suggestions = []
        all_weaknesses = []
        for m in all_metrics:
            all_suggestions.extend(m.improvement_suggestions)
            all_weaknesses.extend(m.weaknesses)

        unique_suggestions = list(set(all_suggestions))
        unique_weaknesses = list(set(all_weaknesses))

        if unique_weaknesses:
            f.write("Common Weaknesses:\n")
            for w in unique_weaknesses[:10]:
                f.write(f"  - {w}\n")
            f.write("\n")

        if unique_suggestions:
            f.write("Top Improvement Suggestions:\n")
            for s in unique_suggestions[:10]:
                f.write(f"  - {s}\n")


async def main():
    """Run comprehensive adversarial tests with all personality types."""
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
        default=30,
        help="Maximum turns per conversation (default: 30)",
    )
    parser.add_argument(
        "--provider",
        choices=["groq", "nvidia"],
        default=os.getenv("LLM_PROVIDER", "nvidia"),
        help="LLM provider to use (default: from LLM_PROVIDER env var or nvidia)",
    )
    parser.add_argument(
        "--model",
        required=True,
        help="Model to use (e.g., 'meta/llama-3.3-70b-instruct' for NVIDIA, 'moonshotai/kimi-k2-instruct-0905' for Groq)",
    )
    args = parser.parse_args()

    if args.provider == "groq" and not os.getenv("GROQ_API_KEY"):
        logger.error("Set GROQ_API_KEY environment variable")
        return
    if args.provider == "nvidia" and not os.getenv("NVIDIA_API_KEY"):
        logger.error("Set NVIDIA_API_KEY environment variable")
        return

    output_dir = Path("llm/test_results")
    output_dir.mkdir(parents=True, exist_ok=True)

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

    all_personalities = {
        "informed": PersonalityType.INFORMED,
        "confused": PersonalityType.CONFUSED,
        "suspicious": PersonalityType.SUSPICIOUS,
        "rambling": PersonalityType.RAMBLING,
        "hostile": PersonalityType.HOSTILE,
    }

    if args.personalities:
        personalities_to_test = [all_personalities[p] for p in args.personalities]
    else:
        personalities_to_test = list(all_personalities.values())

    max_turns = args.max_turns

    logger.info("=" * 60)
    logger.info("COMPREHENSIVE ADVERSARIAL TEST STARTING")
    logger.info(f"Testing {len(personalities_to_test)} personality types")
    logger.info(f"Agent Provider: {args.provider}")
    logger.info(f"Agent Model: {args.model}")
    logger.info("=" * 60)

    # Validate provider/model configuration
    if args.provider == "groq" and not os.getenv("GROQ_API_KEY"):
        logger.error("GROQ_API_KEY environment variable required for Groq provider")
        sys.exit(1)
    if args.provider == "nvidia" and not os.getenv("NVIDIA_API_KEY"):
        logger.error("NVIDIA_API_KEY environment variable required for NVIDIA provider")
        sys.exit(1)

    # Log expected configuration
    logger.info(f"Expected agent calls: {args.provider}/{args.model}")
    logger.info(
        f"Expected user calls: {args.provider}/{'Llama' if args.provider == 'groq' else 'meta/llama-3.1-8b-instruct'}"
    )

    all_metrics = []

    for personality in personalities_to_test:
        logger.info(f"\n--- Testing {personality.value.upper()} personality ---")

        try:
            metrics = await run_single_conversation(
                personality=personality,
                profile=profile,
                max_turns=max_turns,
                provider=args.provider,
                model=args.model,
            )
            all_metrics.append(metrics)

            save_transcript(metrics, output_dir)

            logger.info(
                f"Completed {personality.value}: "
                f"{metrics.turns} turns, score={metrics.overall_score:.1f}/5"
            )

        except Exception as e:
            logger.error(f"Failed to test {personality.value}: {e}")

        await asyncio.sleep(3)

    generate_summary_report(all_metrics, output_dir)

    logger.info("\n" + "=" * 60)
    logger.info("TEST COMPLETE")
    logger.info(f"Results saved to: {output_dir}")
    logger.info("=" * 60)

    for m in all_metrics:
        status = "SUCCESS" if m.success else "FAILED"
        logger.info(
            f"{m.personality:12s}: {status} (turns: {m.turns}, score: {m.overall_score:.1f}/5)"
        )


if __name__ == "__main__":
    asyncio.run(main())
