"""API endpoints for Legal Intake Agent."""

import uuid
from collections.abc import Generator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from legal_intake.agents.base import AgentConfig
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


class StartSessionRequest(BaseModel):
    initial_message: str | None = Field(
        None, description="Optional first message to start the conversation"
    )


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


@router.post("/session/start", response_model=StartSessionResponse)
async def start_session(
    request: StartSessionRequest,
    repo: ConversationRepository = Depends(get_repository_dep),
) -> StartSessionResponse:
    session_id = str(uuid.uuid4())
    state = create_initial_state(session_id)

    llm = get_llm()
    config = AgentConfig()
    pipeline = IntakePipeline(llm, config)

    if request.initial_message:
        state, agent_response = await pipeline.process_message(state, request.initial_message)
        message = agent_response.content
        repo.save_message(session_id, "user", request.initial_message, 0)
        repo.save_message(session_id, "agent", message, 0)
    else:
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

    from legal_intake.state.conversation import calculate_completion_percent

    completion = calculate_completion_percent(state)
    phase = state.get("phase", AgentPhase.CONTACT)

    return SessionStatusResponse(
        session_id=session_id,
        phase=phase.value if isinstance(phase, AgentPhase) else phase,
        turn_count=state.get("turn_count", 0),
        quality_score=state.get("quality_score", 75),
        completion_percent=completion,
        contact_data=state.get("contact_data", {}),
        issue_data=state.get("issue_data", {}),
        domain_data=state.get("domain_data", {}),
        reviewed_phases=state.get("reviewed_phases", []),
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
