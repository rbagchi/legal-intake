#!/usr/bin/env python3
"""E2E test using UserSimulator to interact with UI via Playwright.

Like adversarial test, but records video and transcripts.
Run with: uv run python scripts/e2e_user_simulator.py
"""

import argparse
import asyncio
import datetime
import json
import os
import subprocess
from pathlib import Path

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

import requests  # noqa: E402

DEFAULT_OUTPUT_DIR = "/Volumes/video/tmp/playwright/"
UI_URL = "http://localhost:8501"
API_BASE = "http://127.0.0.1:8000/api/v1"


def ensure_dir(path):
    Path(path).mkdir(parents=True, exist_ok=True)


def save_transcript(messages, filepath):
    with open(filepath, "w") as f:
        json.dump(messages, f, indent=2)
    print(f"💾 Saved: {filepath}")


def convert_to_mp4(webm_path):
    """Convert webm to mp4 using ffmpeg."""
    mp4_path = str(webm_path).replace(".webm", ".mp4")
    cmd = [
        "ffmpeg",
        "-i",
        str(webm_path),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        "-y",
        mp4_path,
    ]
    print("🎬 Converting to MP4...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        mp4_size = Path(mp4_path).stat().st_size / (1024 * 1024)
        print(f"✅ MP4 saved: {Path(mp4_path).name} ({mp4_size:.2f} MB)")
        os.remove(webm_path)
    else:
        print(f"❌ FFmpeg error: {result.stderr}")
    return mp4_path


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
}


async def run_ui_with_simulator(
    output_dir,
    personality="informed",
    max_turns=25,
    agent_provider="nvidia",
    agent_model="moonshotai/kimi-k2-instruct-0905",
    user_provider="groq",
    user_model="moonshotai/kimi-k2-instruct-0905",
    domain="personal_injury",
):
    """Run UI test with LlamaUser simulator via Playwright."""
    from playwright.async_api import async_playwright

    from legal_intake.simulator.llama_user import (
        LlamaUser,
        PersonalityType,
        UserProfileData,
    )

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    video_name = f"E2E_USER_SIM_{timestamp}"

    # Setup profile based on domain
    domain_config = DOMAIN_PROFILES.get(domain, DOMAIN_PROFILES["personal_injury"])
    profile = UserProfileData(
        name=domain_config["name"],
        email=domain_config["email"],
        phone=domain_config["phone"],
        preferred_contact=domain_config["preferred_contact"],
        issue_summary=domain_config["issue_summary"],
        domain_answers=domain_config["domain_answers"],
    )

    personality_type = PersonalityType(personality)

    # Setup agent
    # Start session via API
    print("📡 Starting session via API...")
    resp = requests.post(f"{API_BASE}/session/start", json={"initial_message": "Hi"})
    data = resp.json()
    session_id = data["session_id"]
    agent_message = data["message"]
    print(f"   Session: {session_id[:8]}...")
    print(f"   Agent: {agent_message[:80]}...")

    # Setup user simulator (for generating responses)
    user = LlamaUser(
        personality=personality_type,
        profile=profile,
        provider=user_provider,
        model=user_model,
    )

    transcript = []
    ui_messages = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            record_video_dir=output_dir,
            record_video_size={"width": 1280, "height": 720},
        )
        page = await context.new_page()

        try:
            print("🌐 Loading UI...")
            # Clear storage to ensure fresh session
            await context.clear_cookies()
            await page.goto(UI_URL, timeout=30000)
            await page.wait_for_load_state("networkidle")

            # Clear localStorage/sessionStorage to clear Streamlit state
            await page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")

            # Force reload after clearing storage
            await page.reload()
            await page.wait_for_load_state("networkidle")

            print("✅ UI Loaded (fresh)")
            await page.wait_for_timeout(2000)

            transcript.append({"turn": 0, "role": "agent", "content": agent_message})
            print("   Turn 0: started via API")

            # Now generate user response - pass the CTA so user responds to it
            user_message = await user.start_conversation(agent_message)
            transcript.append({"turn": 0.5, "role": "user", "content": user_message})
            print(f"   User (responding to CTA): {user_message[:60]}...")

            turn = 1
            while turn < max_turns:
                # Send to agent via API instead of pipeline
                print(f"   [API CALL] Sending: {user_message[:50]}...")
                api_resp = requests.post(
                    f"{API_BASE}/session/{session_id}/message", json={"message": user_message}
                )
                if api_resp.status_code != 200:
                    print(f"   [API ERROR] {api_resp.status_code}: {api_resp.text[:100]}")
                    break
                api_data = api_resp.json()
                agent_message = api_data.get("agent_message", "")
                print(f"   [API RESP] {agent_message[:80]}...")
                transcript.append({"turn": turn, "role": "agent", "content": agent_message})

                # Get phase from API response
                api_phase = api_data.get("phase", "unknown")
                print(f"   Turn {turn}: phase={api_phase}")

                # Check if conversation is complete
                if api_phase == "complete":
                    print("✅ Conversation completed!")
                    # Type the final user confirmation that led to completion
                    print(f"   📤 UI: {user_message[:50]}...")
                    chat_input = await page.query_selector("[data-testid='stChatInputTextArea']")
                    if chat_input:
                        await chat_input.fill(user_message)
                        await page.keyboard.press("Enter")
                    # Wait for final message to render in UI
                    await page.wait_for_timeout(5000)
                    break

                # Type user response in UI
                print(f"   📤 UI: {user_message[:50]}...")
                chat_input = await page.query_selector("[data-testid='stChatInputTextArea']")
                if chat_input:
                    await chat_input.fill(user_message)
                    await page.keyboard.press("Enter")
                    await page.wait_for_timeout(3000)

                # Get next user response
                print(f"   🤖 Agent message to user sim: {agent_message[:80]}...")
                user_response = await user.respond(agent_message)
                print(f"   📥 User sim response: {user_response[:80]}...")
                user_message = user_response
                transcript.append({"turn": turn + 0.5, "role": "user", "content": user_message})
                turn += 1

            # Extract UI conversation
            print("📥 Extracting UI conversation...")

            # Dump full page HTML for debugging
            page_content = await page.content()
            html_file = Path(output_dir) / f"{video_name}_page.html"
            with open(html_file, "w") as f:
                f.write(page_content)
            print(f"💾 Saved page HTML: {html_file}")

            # Get all chat messages with better extraction
            ui_messages = await page.evaluate("""() => {
                const result = [];
                
                // Try multiple selectors for chat messages
                const selectors = [
                    '[data-testid="stChatMessage"]',
                    '.stChatMessage',
                    '[class*="chat-message"]'
                ];
                
                let chatMessages = [];
                for (const selector of selectors) {
                    chatMessages = document.querySelectorAll(selector);
                    if (chatMessages.length > 0) break;
                }
                
                chatMessages.forEach((msg, idx) => {
                    // Try multiple ways to get content
                    let content = '';
                    const contentDiv = msg.querySelector('[data-testid="stChatMessageContent"]');
                    if (contentDiv) {
                        content = contentDiv.textContent;
                    } else {
                        content = msg.textContent;
                    }
                    
                    // Try to determine role from aria-label or class
                    let role = 'unknown';
                    const ariaLabel = msg.getAttribute('aria-label');
                    if (ariaLabel) {
                        if (ariaLabel.toLowerCase().includes('user') || ariaLabel.toLowerCase().includes('you')) {
                            role = 'user';
                        } else if (ariaLabel.toLowerCase().includes('assistant') || ariaLabel.toLowerCase().includes('bot')) {
                            role = 'assistant';
                        }
                    } else {
                        // Fallback: alternate based on index
                        role = idx % 2 === 0 ? 'user' : 'assistant';
                    }
                    
                    if (content && content.trim()) {
                        result.push({
                            role: role,
                            content: content.trim(),
                            index: idx,
                            ariaLabel: ariaLabel
                        });
                    }
                });
                
                return result;
            }""")

            # Also get session info from sidebar
            session_info = await page.evaluate("""() => {
                const sidebar = document.querySelector('[data-testid="stSidebar"]');
                if (!sidebar) return null;
                return {
                    text: sidebar.textContent,
                    html: sidebar.innerHTML.substring(0, 1000)
                };
            }""")

            if ui_messages:
                print(f"✅ Extracted {len(ui_messages)} UI messages")
                print("\n📋 UI Conversation:")
                for msg in ui_messages:
                    role = msg.get("role", "unknown")[:4].upper()
                    content = msg.get("content", "")[:80]
                    print(f"   [{role}]: {content}...")
            else:
                print("⚠️  No UI messages extracted")
                print(f"   Session info: {session_info}")

        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback

            traceback.print_exc()
        finally:
            # Save video
            video_path = None
            if page.video:
                try:
                    video_path = await page.video.path()
                except:
                    pass

            await context.close()
            await browser.close()

            if video_path:
                webm_files = list(Path(output_dir).glob("*.webm"))
                if webm_files:
                    latest = max(webm_files, key=lambda f: f.stat().st_mtime)
                    dest = Path(output_dir) / f"{video_name}.webm"
                    if latest != dest:
                        latest.rename(dest)
                    convert_to_mp4(dest)

    user.close()

    # Save transcript
    transcript_file = Path(output_dir) / f"{video_name}_transcript.json"
    save_transcript(transcript, str(transcript_file))

    # Save UI messages separately
    if ui_messages:
        ui_file = Path(output_dir) / f"{video_name}_ui_messages.json"
        save_transcript(ui_messages, str(ui_file))

    return transcript, ui_messages, video_name


async def main():
    parser = argparse.ArgumentParser(description="E2E test with UserSimulator")
    parser.add_argument(
        "--output-dir",
        "-o",
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "--personality",
        "-p",
        choices=["informed", "confused", "suspicious", "rambling", "hostile"],
        default="informed",
        help="User personality (default: informed)",
    )
    parser.add_argument(
        "--max-turns",
        "-t",
        type=int,
        default=25,
        help="Maximum turns (default: 25)",
    )
    parser.add_argument(
        "--agent-provider",
        choices=["groq", "nvidia"],
        default=os.getenv("AGENT_PROVIDER", "nvidia"),
        help="Agent provider",
    )
    parser.add_argument(
        "--agent-model",
        default="moonshotai/kimi-k2-instruct-0905",
        help="Agent model",
    )
    parser.add_argument(
        "--user-provider",
        choices=["groq", "nvidia"],
        default=os.getenv("USER_PROVIDER", "groq"),
        help="User simulator provider",
    )
    parser.add_argument(
        "--user-model",
        default="moonshotai/kimi-k2-instruct-0905",
        help="User simulator model",
    )
    parser.add_argument(
        "--domain",
        choices=list(DOMAIN_PROFILES.keys()),
        default="personal_injury",
        help="Legal domain to test (determines user profile)",
    )
    args = parser.parse_args()

    # Validate API keys
    if args.agent_provider == "groq" and not os.getenv("GROQ_API_KEY"):
        print("❌ Set GROQ_API_KEY for agent")
        return
    if args.agent_provider == "nvidia" and not os.getenv("NVIDIA_API_KEY"):
        print("❌ Set NVIDIA_API_KEY for agent")
        return
    if args.user_provider == "groq" and not os.getenv("GROQ_API_KEY"):
        print("❌ Set GROQ_API_KEY for user simulator")
        return
    if args.user_provider == "nvidia" and not os.getenv("NVIDIA_API_KEY"):
        print("❌ Set NVIDIA_API_KEY for user simulator")
        return

    print("=" * 60)
    print("E2E USER SIMULATOR TEST")
    print(f"Personality: {args.personality}")
    print(f"Agent: {args.agent_provider}/{args.agent_model}")
    print(f"User: {args.user_provider}/{args.user_model}")
    print("=" * 60)

    transcript, ui_messages, video_name = await run_ui_with_simulator(
        output_dir=args.output_dir,
        personality=args.personality,
        max_turns=args.max_turns,
        agent_provider=args.agent_provider,
        agent_model=args.agent_model,
        user_provider=args.user_provider,
        user_model=args.user_model,
        domain=args.domain,
    )

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Transcript turns: {len(transcript)}")
    print(f"UI messages: {len(ui_messages) if ui_messages else 0}")
    print(f"Video: {video_name}.mp4")
    print(f"\nFiles saved to: {args.output_dir}")
    print(f"  - {video_name}_transcript.json")
    print(f"  - {video_name}.mp4")


if __name__ == "__main__":
    asyncio.run(main())
