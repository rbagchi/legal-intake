"""Acceptance test for E2E conversation flow.

This test runs the E2E user simulator, then parses the HTML output
with BeautifulSoup to verify the conversation flows naturally.
"""

import subprocess
import time
from pathlib import Path

from bs4 import BeautifulSoup


def parse_conversation_from_html(html_path: str) -> list[tuple[str, str]]:
    """Parse the HTML file and extract conversation messages."""
    with open(html_path) as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    messages = soup.find_all(
        "div", {"data-testid": lambda x: x and "stChatMessage" in x if x else False}
    )

    conversation = []
    for msg in messages:
        avatar = msg.find("span", {"data-testid": "stIconMaterial"})
        role = "AGENT" if avatar and "smart_toy" in str(avatar) else "USER"

        content_div = msg.find("div", {"data-testid": "stChatMessageContent"})
        if content_div:
            text = content_div.get_text(separator=" ", strip=True)
            if text and len(text) > 5:
                conversation.append((role, text[:200]))

    return conversation


def verify_conversation_flow(conversation: list[tuple[str, str]]) -> tuple[bool, str]:
    """Verify the conversation has contextual phase intros."""
    errors = []

    # Check that contact intro appears (just look for the greeting)
    has_contact_intro = any(
        "legal intake assistant" in text.lower() for role, text in conversation if role == "AGENT"
    )
    if not has_contact_intro:
        errors.append("Contact intro not found")

    # Check classification intro appears with thank you
    has_classification_intro = any(
        "thank you" in text.lower() and "contact information" in text.lower()
        for role, text in conversation
        if role == "AGENT"
    )
    if not has_classification_intro:
        errors.append("Classification intro not found")

    # Check domain intro appears with personal injury acknowledgment
    has_domain_intro = any(
        "personal injury" in text.lower() for role, text in conversation if role == "AGENT"
    )
    if not has_domain_intro:
        errors.append("Domain intro for Personal Injury not found")

    is_valid = len(errors) == 0
    return is_valid, "; ".join(errors) if errors else "All intros present"


def wait_for_api(url: str, max_attempts: int = 30, delay: float = 1.0) -> bool:
    """Wait for API to be available."""
    import requests

    for _ in range(max_attempts):
        try:
            resp = requests.get(url, timeout=5)
            if resp.status_code == 200:
                return True
        except requests.exceptions.RequestException:
            pass
        time.sleep(delay)
    return False


def run_e2e_test() -> bool:
    """Run E2E test and verify the conversation."""
    print("=" * 60)
    print("E2E ACCEPTANCE TEST")
    print("=" * 60)

    # Start servers
    print("\n🚀 Starting servers...")
    subprocess.run(
        ["pkill", "-9", "-f", "streamlit|uvicorn"],
        capture_output=True,
    )
    time.sleep(2)

    subprocess.Popen(
        [
            "uv",
            "run",
            "uvicorn",
            "legal_intake.api.app:get_app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).poll()  # Start but don't wait

    print("   Waiting for API...")
    if not wait_for_api("http://127.0.0.1:8000/api/v1/health"):
        print("❌ API not available")
        return False
    print("   ✅ API ready")

    subprocess.Popen(
        ["uv", "run", "streamlit", "run", "ui/app.py", "--server.port", "8501"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).poll()  # Start but don't wait

    print("   Waiting for UI...")
    if not wait_for_api("http://127.0.0.1:8501"):
        print("❌ UI not available")
        return False
    print("   ✅ UI ready")

    # Run E2E test
    print("🎭 Running E2E user simulator test...")
    result = subprocess.run(
        [
            "uv",
            "run",
            "python",
            "scripts/e2e_user_simulator.py",
            "--personality",
            "informed",
            "--max-turns",
            "15",
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )

    if result.returncode != 0:
        print(f"❌ E2E test failed: {result.stderr}")
        return False

    # Find the generated HTML file
    video_dir = Path("/Volumes/video/tmp/playwright")
    html_files = sorted(video_dir.glob("E2E_USER_SIM_*_page.html"), key=lambda p: p.stat().st_mtime)

    if not html_files:
        print("❌ No HTML file generated")
        return False

    html_path = str(html_files[-1])
    print(f"📄 Parsing: {Path(html_path).name}")

    # Parse and verify
    conversation = parse_conversation_from_html(html_path)

    print(f"\n📋 Found {len(conversation)} messages in conversation")

    # Print first few messages for debugging
    print("\nFirst 6 messages:")
    for i, (role, text) in enumerate(conversation[:6]):
        print(f"  {i}: {role}: {text[:60]}...")

    is_valid, message = verify_conversation_flow(conversation)

    print(f"\n{'✅ PASS' if is_valid else '❌ FAIL'}: {message}")

    return is_valid


if __name__ == "__main__":
    import sys

    success = run_e2e_test()
    sys.exit(0 if success else 1)
