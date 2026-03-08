"""API endpoints for Legal Intake Agent."""

import uuid
from collections.abc import Generator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from legal_intake.agents.base import AgentConfig
from legal_intake.config import get_initial_quality_score
from legal_intake.core.config import settings
from legal_intake.db.repository import ConversationRepository
from legal_intake.llm.dumb import DumbLLM
from legal_intake.pipeline.graph import IntakePipeline
from legal_intake.state.conversation import (
    AgentPhase,
    create_initial_state,
)


class HealthResponse(BaseModel):
    status: str
    version: str


class DiagnosticsResponse(BaseModel):
    """Diagnostic information about the API service."""

    llm_provider: str
    llm_model: str
    database_url: str
    rate_limit_per_minute: int
    is_dumb_llm: bool


router = APIRouter()


class StartSessionResponse(BaseModel):
    session_id: str
    phase: str
    message: str


class SendMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000)


class SendMessageResponse(BaseModel):
    session_id: str
    phase: str
    agent_message: str
    completion_percent: float
    missing_fields: list[str]


class SessionStatusResponse(BaseModel):
    session_id: str
    phase: str
    turn_count: int
    quality_score: int
    completion_percent: float
    contact_data: dict[str, Any]
    issue_data: dict[str, Any]
    domain_data: dict[str, Any]
    reviewed_phases: list[str]
    status: str = "pending"
    priority: str = "normal"
    specialist_notes: str | None = None
    assigned_to: str | None = None
    reviewed_at: str | None = None


class UpdateSessionRequest(BaseModel):
    status: str | None = None
    priority: str | None = None
    specialist_notes: str | None = None
    assigned_to: str | None = None


class UpdateSessionResponse(BaseModel):
    session_id: str
    status: str
    priority: str
    specialist_notes: str | None
    assigned_to: str | None
    reviewed_at: str | None


def get_repository_dep(request: Request) -> Generator[ConversationRepository]:
    engine = request.app.state.db_engine
    from sqlalchemy.orm import Session as SqlSession

    session = SqlSession(engine)
    try:
        repo = ConversationRepository(session)
        yield repo
    finally:
        session.close()


def get_llm():
    if settings.llm_provider == "dumb":
        return DumbLLM()

    from legal_intake.llm import get_facade

    return get_facade()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Health check endpoint."""
    return HealthResponse(status="healthy", version="0.1.0")


@router.get("/diagnostics", response_model=DiagnosticsResponse)
async def diagnostics() -> DiagnosticsResponse:
    """Diagnostic endpoint exposing service configuration."""
    return DiagnosticsResponse(
        llm_provider=settings.llm_provider,
        llm_model=settings.llm_model,
        database_url=settings.database_url,
        rate_limit_per_minute=settings.rate_limit_per_minute,
        is_dumb_llm=(settings.llm_provider == "dumb"),
    )


@router.get("/sessions")
async def get_sessions(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    repo: ConversationRepository = Depends(get_repository_dep),
) -> dict:
    """Get all sessions for admin UI with pagination."""
    all_sessions = repo.get_all_sessions()
    total = len(all_sessions)
    paginated = all_sessions[offset : offset + limit]
    return {
        "sessions": paginated,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + limit) < total,
    }


@router.post("/session/start", response_model=StartSessionResponse)
async def start_session(
    repo: ConversationRepository = Depends(get_repository_dep),
) -> StartSessionResponse:
    session_id = str(uuid.uuid4())
    state = create_initial_state(session_id)

    llm = get_llm()
    config = AgentConfig()
    pipeline = IntakePipeline(llm, config)

    # Always start with empty message to trigger intro generation
    state, agent_response = await pipeline.process_message(state, "")
    message = agent_response.content
    repo.save_message(session_id, "agent", message, 0)

    repo.save_state(state)

    phase = state.get("phase", AgentPhase.CONTACT)

    return StartSessionResponse(
        session_id=session_id,
        phase=phase.value if isinstance(phase, AgentPhase) else phase,
        message=message,
    )


@router.post("/session/{session_id}/message", response_model=SendMessageResponse)
async def send_message(
    session_id: str,
    request: SendMessageRequest,
    repo: ConversationRepository = Depends(get_repository_dep),
) -> SendMessageResponse:
    state = repo.load_state(session_id)
    if not state:
        raise HTTPException(status_code=404, detail="Session not found")

    llm = get_llm()
    config = AgentConfig()
    pipeline = IntakePipeline(llm, config)

    state, agent_response = await pipeline.process_message(state, request.message)

    turn = state.get("turn_count", 0)
    repo.save_message(session_id, "user", request.message, turn)
    repo.save_message(session_id, "agent", agent_response.content, turn)

    repo.save_state(state)

    from legal_intake.state.conversation import (
        calculate_completion_percent,
        get_missing_fields_for_phase,
    )

    completion = calculate_completion_percent(state)
    phase = state.get("phase", AgentPhase.CONTACT)
    missing = get_missing_fields_for_phase(state)

    return SendMessageResponse(
        session_id=session_id,
        phase=phase.value if isinstance(phase, AgentPhase) else phase,
        agent_message=agent_response.content,
        completion_percent=completion,
        missing_fields=missing,
    )


@router.get("/session/{session_id}", response_model=SessionStatusResponse)
async def get_session(
    session_id: str,
    repo: ConversationRepository = Depends(get_repository_dep),
) -> SessionStatusResponse:
    state = repo.load_state(session_id)
    if not state:
        raise HTTPException(status_code=404, detail="Session not found")

    from legal_intake.db.models import ConversationSession
    from legal_intake.state.conversation import calculate_completion_percent

    completion = calculate_completion_percent(state)
    phase = state.get("phase", AgentPhase.CONTACT)

    session_model = (
        repo.session.query(ConversationSession)
        .filter(ConversationSession.session_id == session_id)
        .first()
    )

    workflow_fields = {}
    if session_model:
        workflow_fields = {
            "status": session_model.status or "pending",
            "priority": session_model.priority or "normal",
            "specialist_notes": session_model.specialist_notes or "",
            "assigned_to": session_model.assigned_to or "",
            "reviewed_at": session_model.reviewed_at.isoformat()
            if session_model.reviewed_at
            else "",
        }

    return SessionStatusResponse(
        session_id=session_id,
        phase=phase.value if isinstance(phase, AgentPhase) else phase,
        turn_count=state.get("turn_count", 0),
        quality_score=state.get("quality_score", get_initial_quality_score()),
        completion_percent=completion,
        contact_data=state.get("contact_data", {}),
        issue_data=state.get("issue_data", {}),
        domain_data=state.get("domain_data", {}),
        reviewed_phases=state.get("reviewed_phases", []),
        **workflow_fields,
    )


@router.delete("/session/{session_id}")
async def delete_session(
    session_id: str,
    repo: ConversationRepository = Depends(get_repository_dep),
) -> dict[str, str]:
    deleted = repo.delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found")

    return {"status": "deleted", "session_id": session_id}


@router.get("/session/{session_id}/messages")
async def get_session_messages(
    session_id: str,
    repo: ConversationRepository = Depends(get_repository_dep),
):
    messages = repo.get_messages(session_id)
    if messages is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return messages


@router.patch("/session/{session_id}", response_model=UpdateSessionResponse)
async def update_session(
    session_id: str,
    request: UpdateSessionRequest,
    repo: ConversationRepository = Depends(get_repository_dep),
) -> UpdateSessionResponse:
    valid_statuses = ["pending", "in_review", "approved", "rejected", "escalated"]
    valid_priorities = ["low", "normal", "high", "urgent"]

    if request.status and request.status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Must be one of: {valid_statuses}",
        )

    if request.priority and request.priority not in valid_priorities:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid priority. Must be one of: {valid_priorities}",
        )

    result = repo.update_session_workflow(
        session_id=session_id,
        status=request.status,
        priority=request.priority,
        specialist_notes=request.specialist_notes,
        assigned_to=request.assigned_to,
    )

    if not result:
        raise HTTPException(status_code=404, detail="Session not found")

    return UpdateSessionResponse(**result)
