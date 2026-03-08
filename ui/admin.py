"""Admin Interface for Legal Intake - Streamlit app for viewing and managing intakes."""

import requests
import streamlit as st

API_BASE = "http://127.0.0.1:8000/api/v1"

VALID_STATUSES = ["pending", "in_review", "approved", "rejected", "escalated"]
VALID_PRIORITIES = ["low", "normal", "high", "urgent"]

STATUS_COLORS = {
    "pending": "gray",
    "in_review": "blue",
    "approved": "green",
    "rejected": "red",
    "escalated": "orange",
}

PRIORITY_COLORS = {
    "low": "gray",
    "normal": "blue",
    "high": "orange",
    "urgent": "red",
}


def get_sessions(limit=50, offset=0):
    """Fetch sessions from API with pagination."""
    try:
        resp = requests.get(
            f"{API_BASE}/sessions", params={"limit": limit, "offset": offset}, timeout=10
        )
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        st.error(f"Failed to fetch sessions: {e}")
    return {"sessions": [], "total": 0}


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


def update_session(
    session_id: str, status=None, priority=None, specialist_notes=None, assigned_to=None
):
    """Update session workflow fields."""
    try:
        payload = {}
        if status is not None:
            payload["status"] = status
        if priority is not None:
            payload["priority"] = priority
        if specialist_notes is not None:
            payload["specialist_notes"] = specialist_notes
        if assigned_to is not None:
            payload["assigned_to"] = assigned_to

        resp = requests.patch(f"{API_BASE}/session/{session_id}", json=payload, timeout=10)
        if resp.status_code == 200:
            return resp.json()
        else:
            st.error(f"Failed to update: {resp.text}")
    except Exception as e:
        st.error(f"Failed to update session: {e}")
    return None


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

    # Session state for pagination
    if "page_offset" not in st.session_state:
        st.session_state.page_offset = 0
    PAGE_SIZE = 50

    # Get sessions with pagination
    sessions_data = get_sessions(limit=PAGE_SIZE, offset=st.session_state.page_offset)
    sessions = sessions_data.get("sessions", [])
    total = sessions_data.get("total", 0)

    # DASHBOARD SECTION
    st.subheader("📊 Dashboard")

    if sessions:
        # Calculate stats from current page
        status_counts = {}
        priority_counts = {}
        for s in sessions:
            status = s.get("status", "pending")
            priority = s.get("priority", "normal")
            status_counts[status] = status_counts.get(status, 0) + 1
            priority_counts[priority] = priority_counts.get(priority, 0) + 1

        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            st.metric("Total Sessions", total)
        with col2:
            pending = status_counts.get("pending", 0)
            st.metric("Pending Review", pending)
        with col3:
            urgent = priority_counts.get("urgent", 0) + priority_counts.get("high", 0)
            st.metric("High Priority", urgent)
        with col4:
            in_review = status_counts.get("in_review", 0)
            st.metric("In Review", in_review)
        with col5:
            current_count = len(sessions)
            st.metric(
                "Showing",
                f"{st.session_state.page_offset + 1}-{st.session_state.page_offset + current_count}",
            )

        # Status breakdown
        st.markdown("**Status Breakdown:**")
        status_cols = st.columns(len(VALID_STATUSES))
        for i, status in enumerate(VALID_STATUSES):
            count = status_counts.get(status, 0)
            with status_cols[i]:
                color = STATUS_COLORS.get(status, "gray")
                st.markdown(f":{color}[**{status.replace('_', ' ').title()}**: {count}]")

    st.markdown("---")

    # SIDEBAR - Session list with filters
    with st.sidebar:
        st.header("Sessions")

        # Filter by status
        status_filter = st.selectbox("Filter by status", ["All"] + VALID_STATUSES)

        # Filter by priority
        priority_filter = st.selectbox("Filter by priority", ["All"] + VALID_PRIORITIES)

        # Filter by phase
        phases = list(set(s.get("phase", "unknown") for s in sessions))
        phase_filter = st.selectbox("Filter by phase", ["All"] + sorted(phases))

        # Search
        search = st.text_input("🔍 Search", placeholder="Search by session ID...")

        st.markdown("---")

        # Filter sessions
        filtered_sessions = sessions
        if status_filter != "All":
            filtered_sessions = [s for s in filtered_sessions if s.get("status") == status_filter]
        if priority_filter != "All":
            filtered_sessions = [
                s for s in filtered_sessions if s.get("priority") == priority_filter
            ]
        if phase_filter != "All":
            filtered_sessions = [s for s in filtered_sessions if s.get("phase") == phase_filter]
        if search:
            search_lower = search.lower()
            filtered_sessions = [
                s for s in filtered_sessions if search_lower in s.get("session_id", "").lower()
            ]

        st.markdown(f"**{len(filtered_sessions)} sessions**")

        # Session selection
        session_options = [s["session_id"][:8] for s in filtered_sessions]
        if not session_options:
            st.info("No sessions match filters")
            return

        selected_short = st.radio("Select session", session_options)

    # Find full session ID
    selected_session = None
    for s in filtered_sessions:
        if s["session_id"][:8] == selected_short:
            selected_session = s
            break

    if not selected_session:
        return

    session_id = selected_session["session_id"]

    # Fetch full session data
    session_data = get_session_data(session_id)

    # Main area - session details with status management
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

        # STATUS MANAGEMENT
        st.markdown("---")
        st.subheader("⚙️ Workflow")

        current_status = session_data.get("status", "pending")
        current_priority = session_data.get("priority", "normal")

        new_status = st.selectbox(
            "Status",
            VALID_STATUSES,
            index=VALID_STATUSES.index(current_status) if current_status in VALID_STATUSES else 0,
            key="status_select",
        )

        new_priority = st.selectbox(
            "Priority",
            VALID_PRIORITIES,
            index=VALID_PRIORITIES.index(current_priority)
            if current_priority in VALID_PRIORITIES
            else 1,
            key="priority_select",
        )

        assigned_to = st.text_input(
            "Assigned To",
            value=session_data.get("assigned_to") or "",
            placeholder="Enter specialist name...",
        )

        specialist_notes = st.text_area(
            "Specialist Notes",
            value=session_data.get("specialist_notes") or "",
            placeholder="Add notes about this case...",
            height=100,
        )

        if st.button("💾 Save Changes", type="primary"):
            result = update_session(
                session_id,
                status=new_status,
                priority=new_priority,
                specialist_notes=specialist_notes if specialist_notes else None,
                assigned_to=assigned_to if assigned_to else None,
            )
            if result:
                st.success("Saved!")
                st.rerun()

        # Show reviewed_at if set
        reviewed_at = session_data.get("reviewed_at")
        if reviewed_at:
            st.caption(f"Reviewed: {reviewed_at[:19].replace('T', ' ')}")

    with col2:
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

    # Pagination controls
    st.markdown("---")
    col_prev, col_next = st.columns(2)
    with col_prev:
        if st.session_state.page_offset > 0:
            if st.button("⬅️ Previous"):
                st.session_state.page_offset = max(0, st.session_state.page_offset - PAGE_SIZE)
                st.rerun()
    with col_next:
        if st.session_state.page_offset + PAGE_SIZE < total:
            if st.button("Next ➡️"):
                st.session_state.page_offset += PAGE_SIZE
                st.rerun()


if __name__ == "__main__":
    main()
