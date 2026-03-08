"""Repository pattern for database operations."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from legal_intake.config import get_initial_quality_score
from legal_intake.db.models import (
    Base,
    ConversationMessage,
    ConversationSession,
    IntakeData,
)
from legal_intake.state.conversation import (
    AgentPhase,
    ConversationState,
    create_initial_state,
)


class ConversationRepository:
    """Repository for conversation state persistence."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def save_state(self, state: ConversationState) -> ConversationSession:
        """Save conversation state to database.

        Args:
            state: ConversationState to save

        Returns:
            Saved ConversationSession model
        """
        session_id = state["session_id"]

        phase = state.get("phase", AgentPhase.CONTACT)
        phase_str = phase.value if isinstance(phase, AgentPhase) else phase

        existing = (
            self.session.query(ConversationSession)
            .filter(ConversationSession.session_id == session_id)
            .first()
        )

        reviewed_phases = state.get("reviewed_phases", [])
        awaiting_review = state.get("awaiting_review_confirmation", False)

        if existing:
            existing.phase = phase_str
            existing.turn_count = state.get("turn_count", 0)
            existing.quality_score = state.get("quality_score", get_initial_quality_score())
            existing.confidence_score = state.get("confidence_score", 0.0)
            existing.reviewed_phases = reviewed_phases
            existing.awaiting_review_confirmation = awaiting_review
            existing.updated_at = datetime.now(UTC)
            session_model = existing
        else:
            session_model = ConversationSession(
                session_id=session_id,
                phase=phase_str,
                turn_count=state.get("turn_count", 0),
                quality_score=state.get("quality_score", get_initial_quality_score()),
                confidence_score=state.get("confidence_score", 0.0),
                reviewed_phases=reviewed_phases,
                awaiting_review_confirmation=awaiting_review,
            )
            self.session.add(session_model)

        self._save_intake_data(state)
        self.session.commit()

        return session_model

    def _save_intake_data(self, state: ConversationState) -> None:
        """Save intake data from state."""
        session_id = state["session_id"]

        for data_type, key in [
            ("contact", "contact_data"),
            ("issue", "issue_data"),
            ("domain", "domain_data"),
        ]:
            data = state.get(key, {})
            if data:
                existing = (
                    self.session.query(IntakeData)
                    .filter(
                        IntakeData.session_id == session_id,
                        IntakeData.data_type == data_type,
                    )
                    .first()
                )

                if existing:
                    existing.data = data
                else:
                    self.session.add(
                        IntakeData(
                            session_id=session_id,
                            data_type=data_type,
                            data=data,
                        )
                    )

    def load_state(self, session_id: str) -> ConversationState | None:
        """Load conversation state from database.

        Args:
            session_id: Session ID to load

        Returns:
            ConversationState or None if not found
        """
        # Ensure we're doing exact match only
        session_model = (
            self.session.query(ConversationSession)
            .filter(ConversationSession.session_id == session_id)
            .first()
        )

        if not session_model:
            return None

        state = create_initial_state(session_id)
        state["phase"] = AgentPhase(session_model.phase)
        state["turn_count"] = session_model.turn_count
        state["quality_score"] = session_model.quality_score
        state["confidence_score"] = session_model.confidence_score
        state["reviewed_phases"] = session_model.reviewed_phases or []
        state["awaiting_review_confirmation"] = bool(session_model.awaiting_review_confirmation)

        # Load conversation history (messages) from database
        messages = self.get_messages(session_id)
        if messages:
            state["messages"] = messages

        # Ensure we're doing exact match only for intake data
        intake_data = (
            self.session.query(IntakeData).filter(IntakeData.session_id == session_id).all()
        )

        for item in intake_data:
            if item.data_type == "contact":
                state["contact_data"] = item.data
            elif item.data_type == "issue":
                state["issue_data"] = item.data
            elif item.data_type == "domain":
                state["domain_data"] = item.data

        return state

    def save_message(
        self,
        session_id: str,
        role: str,
        content: str,
        turn: int = 0,
    ) -> ConversationMessage:
        """Save a conversation message.

        Args:
            session_id: Session ID
            role: Message role (user/agent)
            content: Message content
            turn: Turn number

        Returns:
            Saved ConversationMessage model
        """
        message = ConversationMessage(
            session_id=session_id,
            role=role,
            content=content,
            turn=turn,
        )
        self.session.add(message)
        self.session.commit()
        return message

    def get_messages(self, session_id: str) -> list[dict[str, Any]]:
        """Get all messages for a session.

        Args:
            session_id: Session ID

        Returns:
            List of message dicts
        """
        messages = (
            self.session.query(ConversationMessage)
            .filter(ConversationMessage.session_id == session_id)
            .order_by(ConversationMessage.turn)
            .all()
        )

        return [
            {
                "role": m.role,
                "content": m.content,
                "turn": m.turn,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ]

    def delete_session(self, session_id: str) -> bool:
        """Delete a session and all associated data.

        Args:
            session_id: Session ID to delete

        Returns:
            True if deleted, False if not found
        """
        session_model = (
            self.session.query(ConversationSession)
            .filter(ConversationSession.session_id == session_id)
            .first()
        )

        if not session_model:
            return False

        self.session.query(IntakeData).filter(IntakeData.session_id == session_id).delete()

        self.session.query(ConversationMessage).filter(
            ConversationMessage.session_id == session_id
        ).delete()

        self.session.delete(session_model)
        self.session.commit()

        return True

    def list_sessions(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List all sessions.

        Args:
            limit: Maximum number to return
            offset: Offset for pagination

        Returns:
            List of session summaries
        """
        sessions = (
            self.session.query(ConversationSession)
            .order_by(ConversationSession.updated_at.desc())
            .limit(limit)
            .offset(offset)
            .all()
        )

        return [
            {
                "session_id": s.session_id,
                "phase": s.phase,
                "turn_count": s.turn_count,
                "quality_score": s.quality_score,
                "confidence_score": s.confidence_score,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "updated_at": s.updated_at.isoformat() if s.updated_at else None,
            }
            for s in sessions
        ]

    def get_all_sessions(self) -> list[dict[str, Any]]:
        """Get all sessions (no limit)."""
        sessions = (
            self.session.query(ConversationSession)
            .order_by(ConversationSession.updated_at.desc())
            .all()
        )

        return [
            {
                "session_id": s.session_id,
                "phase": s.phase,
                "turn_count": s.turn_count,
                "quality_score": s.quality_score,
                "confidence_score": s.confidence_score,
                "status": s.status,
                "priority": s.priority,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "updated_at": s.updated_at.isoformat() if s.updated_at else None,
            }
            for s in sessions
        ]

    def update_session_workflow(
        self,
        session_id: str,
        status: str | None = None,
        priority: str | None = None,
        specialist_notes: str | None = None,
        assigned_to: str | None = None,
    ) -> dict[str, Any] | None:
        """Update workflow fields for a session.

        Args:
            session_id: Session to update
            status: New status (pending, in_review, approved, rejected, escalated)
            priority: New priority (low, normal, high, urgent)
            specialist_notes: Notes from specialist
            assigned_to: Specialist assigned to this session

        Returns:
            Updated session dict or None if not found
        """
        session = (
            self.session.query(ConversationSession)
            .filter(ConversationSession.session_id == session_id)
            .first()
        )

        if not session:
            return None

        if status is not None:
            session.status = status
            if status in ("approved", "rejected", "in_review"):
                session.reviewed_at = datetime.now(UTC)

        if priority is not None:
            session.priority = priority

        if specialist_notes is not None:
            session.specialist_notes = specialist_notes

        if assigned_to is not None:
            session.assigned_to = assigned_to

        session.updated_at = datetime.now(UTC)
        self.session.commit()

        return {
            "session_id": session.session_id,
            "status": session.status,
            "priority": session.priority,
            "specialist_notes": session.specialist_notes,
            "assigned_to": session.assigned_to,
            "reviewed_at": session.reviewed_at.isoformat() if session.reviewed_at else None,
        }


def get_repository(db_url: str = "sqlite:///:memory:") -> ConversationRepository:
    """Create a repository with a new database session.

    Args:
        db_url: Database URL

    Returns:
        ConversationRepository instance
    """
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    session = Session(engine)
    return ConversationRepository(session)
