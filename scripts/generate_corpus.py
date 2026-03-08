#!/usr/bin/env python3
"""Corpus generation script - generates conversations across all domains and personalities.

Usage:
    python scripts/generate_corpus.py --max-turns 20 --output-dir corpus/sprint_9

This generates conversations for all combinations of:
- 11 domains: landlord_tenant, family_law, personal_injury, employment_law,
              contract_law, consumer_legal, immigration, criminal_defense,
              product_liability, insurance, auto_insurance
- 5 personalities: informed, confused, suspicious, rambling, hostile
"""

import argparse
import asyncio
import datetime
import json
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

import requests  # noqa: E402

DEFAULT_OUTPUT_DIR = "corpus/sprint_9"
UI_URL = "http://localhost:8501"
API_BASE = "http://127.0.0.1:8000/api/v1"


async def score_conversation(conv_log: list, domain: str) -> dict:
    """Score conversation using LLM evaluation.

    Returns scores 0-100 for each axis.
    """
    from legal_intake.llm.facade import LLMFacade

    scores = {
        "fluidity": 50,
        "empathy": 50,
        "helpfulness": 50,
        "relevance": 50,
        "completion": 0,
    }

    if not conv_log:
        return scores

    # Check for completion in agent messages
    completion_phrases = [
        "completing the intake",
        "thank you for completing",
        "intake is complete",
        "we'll be in touch soon",
    ]

    is_complete = False
    for entry in conv_log:
        if isinstance(entry, dict) and entry.get("role") == "agent":
            content = entry.get("content", "").lower()
            if any(phrase in content for phrase in completion_phrases):
                is_complete = True
                break

    scores["completion"] = 100 if is_complete else 30

    conversation_text = ""
    for entry in conv_log:
        if not isinstance(entry, dict):
            continue
        role = entry.get("role", "unknown")
        content = entry.get("content", "")
        conversation_text += f"{role.upper()}: {content}\n\n"

    evaluation_prompt = f"""You are evaluating a legal intake conversation. Rate the agent's performance on each axis from 0-100.

Conversation:
{conversation_text}

Evaluate ONLY the agent's responses (not the user's). Consider the legal domain: {domain}

Provide scores for:
1. FLUIDITY: Does the conversation flow naturally? Check for abrupt endings, loops, repetitions, or awkward transitions.
2. EMPATHY: Does the agent acknowledge the user's emotions, concerns, or situation? Look for validation, understanding, and supportive language.
3. HELPFULNESS: Does the agent guide the conversation effectively? Check if they ask appropriate questions, provide clear information, and help gather needed details.
4. RELEVANCE: Do the agent's responses address the user's specific situation? Check for domain-appropriate questions and responses relevant to the user's legal issue.

Respond in this exact format:
FLUIDITY: <score>
EMPATHY: <score>
HELPFULNESS: <score>
RELEVANCE: <score>"""

    try:
        llm = LLMFacade()
        response = await llm.generate(evaluation_prompt)
        response_text = response.content if hasattr(response, "content") else str(response)
        llm.close()

        for line in response_text.strip().split("\n"):
            line = line.strip()
            if ":" in line:
                key, value = line.split(":", 1)
                key = key.strip().lower()
                try:
                    scores[key] = int(value.strip())
                except ValueError:
                    pass  # SIM105
    except Exception as e:
        print(f"    Warning: LLM scoring failed: {e}")

    return scores


DOMAIN_PROFILES = {
    "personal_injury": {
        "name": "Jordan Mitchell",
        "email": "jordan.mitchell@email.com",
        "phone": "555-234-5678",
        "preferred_contact": "email",
        "issue_summary": "I was hit by a car while crossing the street. I have whiplash and a broken arm. The driver ran a red light.",
        "domain_answers": {
            "state": "California",
            "incident_date": "2024-12-15",
            "injury_type": "whiplash, broken arm",
        },
    },
    "landlord_tenant": {
        "name": "Sarah Chen",
        "email": "sarah.chen@email.com",
        "phone": "555-123-4567",
        "preferred_contact": "email",
        "issue_summary": "My landlord is refusing to return my security deposit of $2,200. The apartment was in good condition when I moved out but they claim there are damages.",
        "domain_answers": {
            "state": "New York",
            "deposit_amount": "$2,200",
            "has_written_lease": "yes",
        },
    },
    "immigration": {
        "name": "Maria Garcia",
        "email": "maria.garcia@email.com",
        "phone": "555-987-6543",
        "preferred_contact": "phone",
        "issue_summary": "I need help with my visa application. It's expiring in 60 days and I don't know what options I have.",
        "domain_answers": {"state": "Texas", "visa_type": "H-1B", "expiration_date": "2024-05-15"},
    },
    "employment": {
        "name": "David Kim",
        "email": "david.kim@email.com",
        "phone": "555-456-7890",
        "preferred_contact": "email",
        "issue_summary": "I was wrongfully terminated from my job. They fired me without warning and didn't give me a reason.",
        "domain_answers": {
            "state": "Washington",
            "employment_type": "full-time",
            "has_documentation": "no",
        },
    },
    "family_law": {
        "name": "Lisa Johnson",
        "email": "lisa.johnson@email.com",
        "phone": "555-111-2222",
        "preferred_contact": "email",
        "issue_summary": "I need help with a divorce. My spouse and I have been married for 10 years and have two children.",
        "domain_answers": {
            "state": "Florida",
            "marriage_length": "10 years",
            "children": "yes",
        },
    },
    "contract_law": {
        "name": "Mike Brown",
        "email": "mike.brown@email.com",
        "phone": "555-333-4444",
        "preferred_contact": "email",
        "issue_summary": "A contractor did poor work on my home renovation and won't fix it. I paid $15,000 but the work is incomplete.",
        "domain_answers": {
            "state": "Illinois",
            "contract_amount": "$15,000",
            "written_contract": "yes",
        },
    },
    "consumer_legal": {
        "name": "Amy Wilson",
        "email": "amy.wilson@email.com",
        "phone": "555-555-6666",
        "preferred_contact": "email",
        "issue_summary": "I bought a used car that has major problems. The dealer won't refund my money or fix the issues.",
        "domain_answers": {
            "state": "Ohio",
            "purchase_amount": "$8,000",
            "written_warranty": "no",
        },
    },
    "criminal_defense": {
        "name": "James Taylor",
        "email": "james.taylor@email.com",
        "phone": "555-777-8888",
        "preferred_contact": "phone",
        "issue_summary": "I was arrested for DUI. This is my first offense and I need to know what options I have.",
        "domain_answers": {
            "state": "Arizona",
            "prior_offenses": "none",
            "breathalyzer_result": "0.08",
        },
    },
    "product_liability": {
        "name": "Patricia Lee",
        "email": "patricia.lee@email.com",
        "phone": "555-999-0000",
        "preferred_contact": "email",
        "issue_summary": "A kitchen appliance exploded while I was using it and caused second-degree burns on my hands.",
        "domain_answers": {
            "state": "Colorado",
            "product_purchase_date": "2024-06-01",
            "has_receipt": "yes",
        },
    },
    "insurance": {
        "name": "Robert Martinez",
        "email": "robert.martinez@email.com",
        "phone": "555-222-3333",
        "preferred_contact": "email",
        "issue_summary": "My insurance company denied my claim for water damage. They say it's not covered but I have comprehensive coverage.",
        "domain_answers": {
            "state": "Georgia",
            "claim_amount": "$12,000",
            "policy_type": "homeowners",
        },
    },
    "auto_insurance": {
        "name": "Jennifer Davis",
        "email": "jennifer.davis@email.com",
        "phone": "555-444-5555",
        "preferred_contact": "email",
        "issue_summary": "I was in a car accident and the other driver's insurance is denying liability. They say their driver wasn't at fault.",
        "domain_answers": {
            "state": "Nevada",
            "accident_date": "2024-11-20",
            "police_report_filed": "yes",
        },
    },
}


def ensure_dir(path):
    Path(path).mkdir(parents=True, exist_ok=True)


def save_transcript(messages, filepath):
    with open(filepath, "w") as f:
        json.dump(messages, f, indent=2)
    print(f"  Saved: {filepath}")


async def run_conversation(
    output_dir: str,
    personality: str,
    domain: str,
    max_turns: int = 20,
    user_provider: str = "groq",
    user_model: str = "meta-llama/llama-4-scout-17b-16e-instruct",
) -> tuple[list, dict, str, dict]:
    """Run a single conversation with given personality and domain."""
    from legal_intake.simulator.llama_user import (
        LlamaUser,
        PersonalityType,
        UserProfileData,
    )

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    video_name = f"CORPUS_{domain}_{personality}_{timestamp}"

    domain_config = DOMAIN_PROFILES.get(domain, DOMAIN_PROFILES["personal_injury"])

    # Create unique email with Gmail+ pattern to verify session isolation
    base_email = domain_config["email"].split("@")[0]
    email_domain = (
        domain_config["email"].split("@")[1] if "@" in domain_config["email"] else "email.com"
    )
    unique_email = (
        f"{base_email}+{domain[:2]}{personality[:2]}{timestamp.replace('-', '').replace(':', '')}@"
    )
    unique_phone = f"{domain_config['phone'].replace('-', '')[:6]}{timestamp[-4:]}"

    profile = UserProfileData(
        name=domain_config["name"],
        email=unique_email + email_domain,
        phone=unique_phone,
        preferred_contact=domain_config["preferred_contact"],
        issue_summary=domain_config["issue_summary"],
        domain_answers=domain_config["domain_answers"],
    )

    personality_type = PersonalityType(personality)

    print(f"  Starting session: {domain} / {personality}")

    print("    Starting session via API...")
    resp = requests.post(f"{API_BASE}/session/start", json={"initial_message": "Hi"})
    data = resp.json()
    session_id = data["session_id"]
    agent_message = data["message"]

    user = LlamaUser(
        personality=personality_type,
        profile=profile,
        provider=user_provider,
        model=user_model,
    )

    transcript = []

    # Pure API conversation - no Playwright needed
    transcript.append({"turn": 0, "role": "agent", "content": agent_message})

    user_message = await user.start_conversation(agent_message)
    transcript.append({"turn": 0.5, "role": "user", "content": user_message})

    turn = 1
    while turn < max_turns:
        api_resp = requests.post(
            f"{API_BASE}/session/{session_id}/message",
            json={"message": user_message},
        )
        if api_resp.status_code != 200:
            print(f"    API error: {api_resp.status_code}")
            break
        api_data = api_resp.json()
        agent_message = api_data.get("agent_message", "")
        transcript.append({"turn": turn, "role": "agent", "content": agent_message})

        api_phase = api_data.get("phase", "unknown")
        if api_phase == "complete":
            print(f"    ✓ Completed ({turn} turns)")
            break
        elif turn == max_turns - 1:
            print(f"    ✓ Max turns reached ({turn} turns)")

        user_response = await user.respond(agent_message)
        user_message = user_response
        transcript.append({"turn": turn + 0.5, "role": "user", "content": user_message})
        turn += 1

    user.close()

    transcript_file = Path(output_dir) / f"{video_name}_transcript.json"

    scores = await score_conversation(transcript, domain)

    full_data = {
        "conversation_id": session_id,
        "domain": domain,
        "personality": personality_type.value,
        "profile": profile.to_context_string(),
        "transcript": transcript,
        "scores": scores,
    }
    save_transcript(full_data, str(transcript_file))

    return transcript, profile.to_context_string(), video_name, scores


async def main():
    parser = argparse.ArgumentParser(description="Generate corpus across domains and personalities")
    parser.add_argument(
        "--output-dir",
        "-o",
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "--max-turns",
        "-t",
        type=int,
        default=20,
        help="Maximum turns per conversation (default: 20)",
    )
    parser.add_argument(
        "--user-provider",
        default="groq",
        help="User simulator provider",
    )
    parser.add_argument(
        "--user-model",
        default="meta-llama/llama-4-scout-17b-16e-instruct",
        help="User simulator model",
    )
    parser.add_argument(
        "--domains",
        nargs="+",
        default=None,
        help="Specific domains to run (default: all)",
    )
    parser.add_argument(
        "--personalities",
        nargs="+",
        default=None,
        help="Specific personalities to run (default: all)",
    )
    args = parser.parse_args()

    all_domains = list(DOMAIN_PROFILES.keys())
    all_personalities = ["informed", "confused", "suspicious", "rambling", "hostile"]

    domains = args.domains or all_domains
    personalities = args.personalities or all_personalities

    ensure_dir(args.output_dir)

    print("=" * 60)
    print("CORPUS GENERATION")
    print(f"Domains: {len(domains)}")
    print(f"Personalities: {len(personalities)}")
    print(f"Total runs: {len(domains) * len(personalities)}")
    print("=" * 60)

    try:
        from tqdm import tqdm
    except ImportError:
        print("Installing tqdm...")
        import subprocess

        subprocess.run([".venv/bin/pip", "install", "tqdm"], check=True)
        from tqdm import tqdm

    results = []
    total = len(domains) * len(personalities)
    task_times: list[float] = []

    # Build list of (domain, personality) tuples
    tasks = [(domain, personality) for domain in domains for personality in personalities]

    with tqdm(total=total, desc="Generating corpus", unit="conv", ncols=80) as pbar:
        for domain, personality in tasks:
            task_start = datetime.datetime.now()

            try:
                transcript, profile_ctx, video_name, scores = await run_conversation(
                    output_dir=args.output_dir,
                    personality=personality,
                    domain=domain,
                    max_turns=args.max_turns,
                    user_provider=args.user_provider,
                    user_model=args.user_model,
                )
                results.append(
                    {
                        "domain": domain,
                        "personality": personality,
                        "video_name": video_name,
                        "turns": len(transcript),
                        "scores": scores,
                    }
                )
            except Exception as e:
                results.append(
                    {
                        "domain": domain,
                        "personality": personality,
                        "error": str(e),
                    }
                )

            task_time = (datetime.datetime.now() - task_start).total_seconds()
            task_times.append(task_time)

            # Calculate and display ETA
            avg_time = sum(task_times) / len(task_times)
            remaining = total - len(results)
            eta = avg_time * remaining

            pbar.update(1)
            pbar.set_postfix(
                {"domain": domain[:12], "eta": f"{int(eta)}s" if eta < 60 else f"{int(eta / 60)}m"}
            )

    results_file = Path(args.output_dir) / "corpus_summary.json"
    with open(results_file, "w") as f:
        json.dump(
            {
                "generated": datetime.datetime.now().isoformat(),
                "total_runs": len(results),
                "successful": len([r for r in results if "error" not in r]),
                "failed": len([r for r in results if "error" in r]),
                "results": results,
            },
            f,
            indent=2,
        )

    print("\n" + "=" * 60)
    print("COMPLETE")
    print(f"  Successful: {len([r for r in results if 'error' not in r])}")
    print(f"  Failed: {len([r for r in results if 'error' in r])}")
    print(f"  Output: {results_file}")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
