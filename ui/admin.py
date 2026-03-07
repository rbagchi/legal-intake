"""Admin Interface for Legal Intake - Streamlit app for viewing intakes."""

import requests
import streamlit as st

API_BASE = "http://127.0.0.1:8000/api/v1"


def get_sessions():
    """Fetch all sessions from API."""
    try:
        resp = requests.get(f"{API_BASE}/sessions", timeout=10)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        st.error(f"Failed to fetch sessions: {e}")
    return {}


def get_session_data(session_id: str):
    """Fetch all data for a session."""
    try:
        resp = requests.get(f"{API_BASE}/session/{session_id}", timeout=10)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        st.error(f"Failed to fetch session: {e}")
    return {}


def get_session_messages(session_id: str):
    """Fetch messages for a session."""
    try:
        resp = requests.get(f"{API_BASE}/session/{session_id}/messages", timeout=10)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        st.error(f"Failed to fetch messages: {e}")
    return []


def format_data(data: dict, data_type: str) -> str:
    """Format intake data for display."""
    if not data:
        return "No data"

    if data_type == "contact_data":
        return (
            f"**Name:** {data.get('full_name', 'N/A')}\n\n"
            f"**Email:** {data.get('email', 'N/A')}\n\n"
            f"**Phone:** {data.get('phone', 'N/A')}\n\n"
            f"**Preferred Contact:** {data.get('preferred_contact', 'N/A')}"
        )

    if data_type == "issue_data":
        domain = (
            data.get("legal_domain", "N/A").replace("_", " ").title()
            if data.get("legal_domain")
            else "N/A"
        )
        return f"**Issue:** {data.get('issue_summary', 'N/A')}\n\n**Domain:** {domain}"

    if data_type == "domain_data":
        lines = []
        for key, value in data.items():
            key_formatted = key.replace("_", " ").title()
            lines.append(f"**{key_formatted}:** {value}")
        return "\n\n".join(lines) if lines else "No data"

    return str(data)


def main():
    st.set_page_config(
        page_title="Legal Intake Admin",
        page_icon="📋",
        layout="wide",
    )

    st.title("📋 Legal Intake Admin")
    st.markdown("---")

    # Get all sessions
    sessions_data = get_sessions()
    sessions = sessions_data.get("sessions", [])

    if not sessions:
        st.info("No sessions found. Make sure the API is running.")
        return

    # Sidebar - session list
    with st.sidebar:
        st.header("Sessions")

        # Search
        search = st.text_input("🔍 Search", placeholder="Search by name/email...")

        # Filter by phase
        phases = list(set(s.get("phase", "unknown") for s in sessions))
        phase_filter = st.selectbox("Filter by phase", ["All"] + sorted(phases))

        # Filter sessions
        filtered_sessions = sessions
        if search:
            search_lower = search.lower()
            filtered_sessions = [
                s
                for s in filtered_sessions
                if search_lower in s.get("session_id", "").lower()
                or search_lower in str(s.get("phase", "")).lower()
            ]
        if phase_filter != "All":
            filtered_sessions = [s for s in filtered_sessions if s.get("phase") == phase_filter]

        st.markdown(f"**{len(filtered_sessions)} sessions**")

        # Session selection
        session_options = [s["session_id"][:8] for s in filtered_sessions]
        selected_short = st.radio("Select session", session_options)

    # Find full session ID
    selected_session = None
    for s in sessions:
        if s["session_id"][:8] == selected_short:
            selected_session = s
            break

    if not selected_session:
        return

    session_id = selected_session["session_id"]

    # Main area - session details
    col1, col2 = st.columns([1, 2])

    with col1:
        st.subheader("Session Info")
        st.markdown(f"**Session ID:** `{session_id}`")
        st.markdown(f"**Phase:** {selected_session.get('phase', 'N/A')}")
        st.markdown(f"**Turns:** {selected_session.get('turn_count', 0)}")

        created = selected_session.get("created_at", "")
        if created:
            st.markdown(f"**Created:** {created[:19].replace('T', ' ')}")

        updated = selected_session.get("updated_at", "")
        if updated:
            st.markdown(f"**Updated:** {updated[:19].replace('T', ' ')}")

        # Quality metrics
        st.markdown("---")
        st.markdown("**Quality Metrics**")
        quality = selected_session.get("quality_score", 0)
        st.metric("Quality Score", f"{quality}/100")

        confidence = selected_session.get("confidence_score", 0)
        st.metric("Confidence", f"{confidence:.0%}")

    with col2:
        # Fetch full session data
        session_data = get_session_data(session_id)

        # Intake data tabs
        tab1, tab2, tab3 = st.tabs(["📞 Contact", "📝 Issue", "💼 Domain"])

        with tab1:
            contact = session_data.get("contact_data", {})
            if contact:
                st.markdown(format_data(contact, "contact_data"))
            else:
                st.info("No contact data yet")

        with tab2:
            issue = session_data.get("issue_data", {})
            if issue:
                st.markdown(format_data(issue, "issue_data"))
            else:
                st.info("No issue data yet")

        with tab3:
            domain = session_data.get("domain_data", {})
            if domain:
                st.markdown(format_data(domain, "domain_data"))
            else:
                st.info("No domain data yet")

    # Conversation history
    st.markdown("---")
    st.subheader("💬 Conversation")

    messages = get_session_messages(session_id)

    if messages:
        # Display in chat format
        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            if content:
                with st.chat_message(role):
                    st.markdown(content)
    else:
        st.info("No messages yet")


if __name__ == "__main__":
    main()
