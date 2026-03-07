"""Streamlit UI for Legal Intake Agent."""

import requests
import streamlit as st

API_BASE = "http://127.0.0.1:8000/api/v1"


def init_session():
    """Initialize a new session."""
    if "session_id" not in st.session_state:
        resp = requests.post(
            f"{API_BASE}/session/start",
            json={"initial_message": "Hi, I need legal help"},
            timeout=30,
        )
        if resp.status_code == 200:
            data = resp.json()
            st.session_state.session_id = data["session_id"]
            st.session_state.messages = [{"role": "assistant", "content": data["message"]}]
        else:
            st.error(f"Failed to start session: {resp.text}")


def send_message(message: str):
    """Send message to API and get response."""
    session_id = st.session_state.get("session_id")
    if not session_id:
        init_session()
        session_id = st.session_state.session_id

    resp = requests.post(
        f"{API_BASE}/session/{session_id}/message",
        json={"message": message},
        timeout=60,
    )

    if resp.status_code == 200:
        data = resp.json()
        return data["agent_message"]
    else:
        return f"Error: {resp.text}"


def main():
    st.set_page_config(
        page_title="Legal Intake Assistant",
        page_icon="⚖️",
        layout="wide",
    )

    st.title("⚖️ Legal Intake Assistant")
    st.markdown("---")

    if "messages" not in st.session_state:
        init_session()

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Type your message here...", key="chat_input"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                response = send_message(prompt)
                st.markdown(response)
                st.session_state.messages.append({"role": "assistant", "content": response})

    with st.sidebar:
        st.header("Session Info")
        if st.session_state.get("session_id"):
            st.code(st.session_state.session_id[:8] + "...", language="text")

        if st.button("🔄 New Session"):
            st.session_state.session_id = None
            st.session_state.messages = []
            init_session()
            st.rerun()

        st.markdown("---")
        st.markdown("**Test Hooks**")
        st.markdown("For automated testing:")
        st.code(
            f"Session: {st.session_state.get('session_id', 'N/A')}",
            language="text",
        )


if __name__ == "__main__":
    main()
