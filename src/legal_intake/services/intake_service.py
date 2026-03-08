"""Intake Service - Business logic layer.

Provides a clean interface for managing intake sessions.
Decouples API from pipeline, agent, and LLM details.
"""

import uuid
from typing import TYPE_CHECKING, Any

from legal_intake.config import get_phase_config, get_initial_quality_score
from legal_intake.db.repository import ConversationRepository
from legal_intake.llm.base import BaseLLM
from legal_intake.pipeline.graph import IntakePipeline
from legal_intake.state.conversation import AgentPhase, ConversationState, create_initial_state

if TYPE_CHECKING:
    pass


class IntakeService:
    """Service for managing legal intake conversations.

    Provides a clean interface that:
    - Wraps pipeline and agent creation
    - Manages session lifecycle
    - Handles state persistence
    """

    def __init__(self, llm: BaseLLM, repository: ConversationRepository):
        """Initialize service with LLM and repository.

        Args:
            llm: LLM instance for agent
            repository: Repository for state persistence
        """
        self._llm = llm
        self._repository = repository

    def create_session(self) -> tuple[ConversationState, str]:
        """Create a new intake session.

        Returns:
            Tuple of (initial state, session_id)
        """
        session_id = str(uuid.uuid4())
        state = create_initial_state(session_id)

        config = get_phase_config("contact")
        pipeline = IntakePipeline(self._llm, config)  # type: ignore[arg-type]
        state, response = pipeline.process_message(state, "")  # type: ignore[misc]

        self._repository.save_state(state)

        return state, session_id

    def process_message(
        self,
        session_id: str,
        user_message: str,
    ) -> tuple[ConversationState, dict[str, Any]]:
        """Process a user message in an existing session.

        Args:
            session_id: Session to process message in
            user_message: User's message

        Returns:
            Tuple of (updated state, response dict)
        """
        state = self._repository.load_state(session_id)
        if not state:
            raise ValueError(f"Session not found: {session_id}")

        phase = state.get("phase", AgentPhase.CONTACT)
        config = get_phase_config(phase.value if isinstance(phase, AgentPhase) else str(phase))

        pipeline = IntakePipeline(self._llm, config)  # type: ignore[arg-type]
        state, agent_response = pipeline.process_message(state, user_message)  # type: ignore[misc]

        self._repository.save_state(state)

        from legal_intake.state.conversation import get_missing_fields_for_phase

        missing = get_missing_fields_for_phase(state)
        from legal_intake.state.conversation import calculate_completion_percent

        completion = calculate_completion_percent(state)

        response = {
            "session_id": session_id,
            "phase": phase.value if isinstance(phase, AgentPhase) else phase,
            "agent_message": agent_response.content,
            "completion_percent": completion,
            "missing_fields": missing,
        }

        return state, response

    def get_session(self, session_id: str) -> dict[str, Any]:
        """Get session status and data.

        Args:
            session_id: Session to retrieve

        Returns:
            Session data dict
        """
        state = self._repository.load_state(session_id)
        if not state:
            raise ValueError(f"Session not found: {session_id}")

        from legal_intake.db.models import ConversationSession
        from legal_intake.state.conversation import calculate_completion_percent

        phase = state.get("phase", AgentPhase.CONTACT)
        completion = calculate_completion_percent(state)

        session_model = (
            self._repository.session.query(ConversationSession)
            .filter(ConversationSession.session_id == session_id)
            .first()
        )

        workflow_fields = {}
        if session_model:
            workflow_fields = {
                "status": session_model.status or "pending",
                "priority": session_model.priority or "normal",
                "specialist_notes": session_model.specialist_notes,
                "assigned_to": session_model.assigned_to,
                "reviewed_at": session_model.reviewed_at.isoformat()
                if session_model.reviewed_at
                else None,
            }

        return {
            "session_id": session_id,
            "phase": phase.value if isinstance(phase, AgentPhase) else phase,
            "turn_count": state.get("turn_count", 0),
            "quality_score": state.get("quality_score", get_initial_quality_score()),
            "completion_percent": completion,
            "contact_data": state.get("contact_data", {}),
            "issue_data": state.get("issue_data", {}),
            "domain_data": state.get("domain_data", {}),
            "reviewed_phases": state.get("reviewed_phases", []),
            **workflow_fields,
        }

    def delete_session(self, session_id: str) -> bool:
        """Delete a session and all its data.

        Args:
            session_id: Session to delete

        Returns:
            True if deleted, False if not found
        """
        return self._repository.delete_session(session_id)

    def list_sessions(self) -> list[dict[str, Any]]:
        """List all sessions.

        Returns:
            List of session summaries
        """
        return self._repository.get_all_sessions()
