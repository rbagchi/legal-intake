#!/usr/bin/env python3
"""Quick test for employment/confused scenario."""

import asyncio
import requests

API_BASE = "http://127.0.0.1:8000/api/v1"


async def main():
    # Start session
    resp = requests.post(f"{API_BASE}/session/start", json={"initial_message": "Hi"})
    data = resp.json()
    session_id = data["session_id"]
    print(f"Session: {session_id}")

    # Show CTA
    print(f"Agent: {data['message'][:100]}...")
    print()

    # User: "David Kim"
    resp = requests.post(f"{API_BASE}/session/{session_id}/message", json={"message": "David Kim"})
    data = resp.json()
    print(f"Agent: {data.get('agent_message', '')[:100]}...")
    print(f"Phase: {data.get('phase')}")

    # User: "david.kim@email.com"
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message", json={"message": "david.kim@email.com"}
    )
    data = resp.json()
    print(f"Agent: {data.get('agent_message', '')[:100]}...")

    # User: "555-456-7890"
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message", json={"message": "555-456-7890"}
    )
    data = resp.json()
    print(f"Agent: {data.get('agent_message', '')[:100]}...")

    # User: "email"
    resp = requests.post(f"{API_BASE}/session/{session_id}/message", json={"message": "email"})
    data = resp.json()
    print(f"Agent: {data.get('agent_message', '')[:100]}...")

    # User: confirms contact
    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message", json={"message": "Yes, that's correct"}
    )
    data = resp.json()
    print(f"Phase: {data.get('phase')}")
    print(f"Agent: {data.get('agent_message', '')[:100]}...")


if __name__ == "__main__":
    asyncio.run(main())
