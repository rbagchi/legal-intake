#!/usr/bin/env python3
"""E2/bin/env python3E test with API transcript, UI transcript, and video recording."""

import argparse
import asyncio
import datetime
import json
import os
import subprocess
from pathlib import Path

import requests
from playwright.async_api import async_playwright


DEFAULT_OUTPUT_DIR = "/Volumes/video/tmp/playwright/"
API_BASE = "http://127.0.0.1:8000/api/v1"
UI_URL = "http://localhost:8501"


def ensure_dir(path):
    Path(path).mkdir(parents=True, exist_ok=True)


def save_transcript(messages, filepath):
    with open(filepath, "w") as f:
        json.dump(messages, f, indent=2)
    print(f"💾 Saved: {filepath}")


def convert_to_mp4(webm_path):
    """Convert webm to mp4 using ffmpeg with h264 codec."""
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

    print(f"🎬 Converting to MP4...")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode == 0:
        mp4_size = Path(mp4_path).stat().st_size / (1024 * 1024)
        print(f"✅ MP4 saved: {Path(mp4_path).name} ({mp4_size:.2f} MB)")
        os.remove(webm_path)
    else:
        print(f"❌ FFmpeg error: {result.stderr}")

    return mp4_path


async def run_api_conversation():
    """Run conversation via API and capture transcript."""
    print("\n" + "=" * 50)
    print("API CONVERSATION")
    print("=" * 50)

    transcript = []

    # Start session
    print("📤 Starting session...")
    resp = requests.post(
        f"{API_BASE}/session/start",
        json={"initial_message": "Hi, I need help with a personal injury case"},
    )
    if resp.status_code != 200:
        print(f"❌ Error: {resp.status_code} - {resp.text}")
        resp.raise_for_status()
    data = resp.json()
    session_id = data["session_id"]
    transcript.append({"turn": 0, "speaker": "agent", "message": data["message"]})
    print(f"   Session: {session_id[:8]}...")

    # Turn 1: name
    print("📤 Giving name...")
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message", json={"message": "My name is John Doe"}
    )
    data = resp.json()
    transcript.append({"turn": 1, "speaker": "user", "message": "My name is John Doe"})
    transcript.append({"turn": 1, "speaker": "agent", "message": data["agent_message"]})

    # Turn 2: email
    print("📤 Giving email...")
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message", json={"message": "john@example.com"}
    )
    data = resp.json()
    transcript.append({"turn": 2, "speaker": "user", "message": "john@example.com"})
    transcript.append({"turn": 2, "speaker": "agent", "message": data["agent_message"]})

    # Turn 3: phone
    print("📤 Giving phone...")
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message", json={"message": "555-123-4567"}
    )
    data = resp.json()
    transcript.append({"turn": 3, "speaker": "user", "message": "555-123-4567"})
    transcript.append({"turn": 3, "speaker": "agent", "message": data["agent_message"]})

    # Turn 4: single word "email"
    print("📤 Single word 'email'...")
    resp = requests.post(f"{API_BASE}/session/{session_id}/message", json={"message": "email"})
    data = resp.json()
    transcript.append({"turn": 4, "speaker": "user", "message": "email"})
    transcript.append({"turn": 4, "speaker": "agent", "message": data["agent_message"]})

    # Turn 5: confirm
    print("📤 Confirming contact...")
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message", json={"message": "Yes, that's correct"}
    )
    data = resp.json()
    transcript.append({"turn": 5, "speaker": "user", "message": "Yes, that's correct"})
    transcript.append({"turn": 5, "speaker": "agent", "message": data["agent_message"]})

    # Turn 6: issue
    print("📤 Describing issue...")
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message",
        json={
            "message": "I was hit by a car while crossing the street. I have whiplash and a broken arm."
        },
    )
    data = resp.json()
    transcript.append(
        {
            "turn": 6,
            "speaker": "user",
            "message": "I was hit by a car while crossing the street. I have whiplash and a broken arm.",
        }
    )
    transcript.append({"turn": 6, "speaker": "agent", "message": data["agent_message"]})

    # Turn 7: confirm classification
    print("📤 Confirming classification...")
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message", json={"message": "Yes, that's correct"}
    )
    data = resp.json()
    transcript.append({"turn": 7, "speaker": "user", "message": "Yes, that's correct"})
    transcript.append({"turn": 7, "speaker": "agent", "message": data["agent_message"]})

    # Turn 8: state
    print("📤 Giving state...")
    resp = requests.post(f"{API_BASE}/session/{session_id}/message", json={"message": "California"})
    data = resp.json()
    transcript.append({"turn": 8, "speaker": "user", "message": "California"})
    transcript.append({"turn": 8, "speaker": "agent", "message": data["agent_message"]})

    # Turn 9: confirm domain
    print("📤 Confirming domain...")
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message", json={"message": "Yes, that's correct"}
    )
    data = resp.json()
    transcript.append({"turn": 9, "speaker": "user", "message": "Yes, that's correct"})
    transcript.append({"turn": 9, "speaker": "agent", "message": data["agent_message"]})

    # Turn 10: final confirm
    print("📤 Final confirmation...")
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message", json={"message": "Yes, everything is correct"}
    )
    data = resp.json()
    transcript.append({"turn": 10, "speaker": "user", "message": "Yes, everything is correct"})
    transcript.append({"turn": 10, "speaker": "agent", "message": data["agent_message"]})

    # Get final status
    status = requests.get(f"{API_BASE}/session/{session_id}").json()
    print(f"   Final phase: {status['phase']}")

    return transcript, session_id


async def record_ui_with_playwright(session_id, output_dir):
    """Record UI interaction with Playwright and extract conversation from Streamlit state."""
    print("\n" + "=" * 50)
    print("UI RECORDING")
    print("=" * 50)

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    video_name = f"E2E_TEST_{timestamp}"

    ensure_dir(output_dir)
    ui_transcript = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        context = await browser.new_context(
            record_video_dir=output_dir,
            record_video_size={"width": 1280, "height": 720},
        )

        page = await context.new_page()

        try:
            print("🌐 Loading UI...")
            await page.goto(UI_URL, timeout=30000)
            await page.wait_for_load_state("networkidle")
            print("✅ UI Loaded")

            # Wait for connection
            await page.wait_for_timeout(3000)

            print("💬 Starting conversation in UI...")

            # Chat messages to send
            messages = [
                "Hi, I need help with a personal injury case",
                "My name is John Doe",
                "john@example.com",
                "555-123-4567",
                "email",
                "Yes, that's correct",
                "I was hit by a car while crossing the street. I have whiplash and a broken arm.",
                "Yes, that's correct",
                "California",
                "Yes, that's correct",
                "Yes, everything is correct",
            ]

            for i, msg in enumerate(messages):
                print(f"📤 [{i + 1}] {msg[:40]}...")

                # Find and fill chat input
                chat_input = await page.query_selector("[data-testid='stChatInputTextArea']")
                if chat_input:
                    await chat_input.fill(msg)
                    await page.keyboard.press("Enter")

                # Wait for response
                await page.wait_for_timeout(5000)

            # Final wait for UI to settle
            await page.wait_for_timeout(3000)

            # Extract conversation - alternate user/assistant since pattern is predictable
            print("📥 Extracting conversation from UI...")
            js_result = await page.evaluate("""() => {
                const result = [];
                
                // Get all stChatMessage elements
                const chatMessages = document.querySelectorAll('[data-testid="stChatMessage"]');
                
                // Alternate roles: user sends first message, then assistant responds
                chatMessages.forEach((msg, idx) => {
                    const contentDiv = msg.querySelector('[data-testid="stChatMessageContent"]');
                    const content = contentDiv ? contentDiv.textContent : '';
                    
                    // Alternate: even index = user (sent message), odd = assistant (response)
                    const role = idx % 2 === 0 ? 'user' : 'assistant';
                    
                    if (content) {
                        result.push({role: role, content: content});
                    }
                });
                
                return result;
            }""")

            if js_result and len(js_result) > 0:
                ui_transcript = js_result
                print(f"✅ Extracted {len(ui_transcript)} messages from UI")
            else:
                print("⚠️  Could not extract from UI")

        except Exception as e:
            print(f"❌ UI Error: {e}")
            import traceback

            traceback.print_exc()
        finally:
            # Get video path before closing
            video_path = None
            if page.video:
                try:
                    video_path = await page.video.path()
                except:
                    pass

            await context.close()
            await browser.close()

            # Find and rename video file
            webm_files = list(Path(output_dir).glob("*.webm"))
            if webm_files:
                latest = max(webm_files, key=lambda f: f.stat().st_mtime)
                dest = Path(output_dir) / f"{video_name}.webm"
                if latest != dest:
                    latest.rename(dest)
                convert_to_mp4(dest)

    return ui_transcript


async def main():
    parser = argparse.ArgumentParser(description="E2E test with API, UI, and video")
    parser.add_argument(
        "--output-dir",
        "-o",
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory for transcripts and video (default: {DEFAULT_OUTPUT_DIR})",
    )
    args = parser.parse_args()

    output_dir = args.output_dir
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    video_name = f"E2E_TEST_{timestamp}"

    ensure_dir(output_dir)

    print("=" * 60)
    print("E2E TEST WITH API + UI + VIDEO")
    print(f"Timestamp: {timestamp}")
    print(f"Output: {output_dir}")
    print("=" * 60)

    # Run API conversation
    api_transcript, session_id = await run_api_conversation()

    # Save API transcript
    api_transcript_file = Path(output_dir) / f"{video_name}_api_transcript.json"
    save_transcript(api_transcript, str(api_transcript_file))

    # Record UI
    ui_transcript = await record_ui_with_playwright(session_id, output_dir)

    # Save UI transcript
    ui_transcript_file = Path(output_dir) / f"{video_name}_ui_transcript.json"
    save_transcript(ui_transcript, str(ui_transcript_file))

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"API turns: {len(api_transcript)}")
    print(f"UI messages: {len(ui_transcript) if ui_transcript else 0}")
    print(f"Video: {video_name}.mp4")
    print(f"\nFiles saved to: {output_dir}")
    print(f"  - {video_name}_api_transcript.json")
    print(f"  - {video_name}_ui_transcript.json")
    print(f"  - {video_name}.mp4")


if __name__ == "__main__":
    asyncio.run(main())
