"""SQLAlchemy models for legal intake database."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


class ConversationSession(Base):
    """Model for storing conversation sessions."""

    __tablename__ = "sessions"

    session_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    phase: Mapped[str] = mapped_column(String(20), default="contact")
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    quality_score: Mapped[int] = mapped_column(Integer, default=75)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    reviewed_phases: Mapped[list[str]] = mapped_column(JSON, default=list)
    awaiting_review_confirmation: Mapped[bool] = mapped_column(Integer, default=0)

    # Workflow fields for specialists
    status: Mapped[str] = mapped_column(String(20), default="pending")
    priority: Mapped[str] = mapped_column(String(20), default="normal")
    specialist_notes: Mapped[str | None] = mapped_column(Text, default=None)
    assigned_to: Mapped[str | None] = mapped_column(String(100), default=None)
    reviewed_at: Mapped[datetime | None] = mapped_column(default=None)

    created_at: Mapped[datetime] = mapped_column(default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(default=_utc_now, onupdate=_utc_now)


class IntakeData(Base):
    """Model for storing intake data (contact, issue, domain)."""

    __tablename__ = "intake_data"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    data_type: Mapped[str] = mapped_column(String(20))
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)


class ConversationMessage(Base):
    """Model for storing conversation messages."""

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    turn: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)


def create_engine_and_tables(db_url: str = "sqlite+aiosqlite:///:memory:"):
    """Create engine and tables.

    Args:
        db_url: Database URL (default: in-memory SQLite)

    Returns:
        SQLAlchemy engine
    """
    engine = create_engine(db_url.replace("+aiosqlite", ""))
    Base.metadata.create_all(engine)
    return engine


def get_session(engine) -> Session:
    """Get a database session.

    Args:
        engine: SQLAlchemy engine

    Returns:
        Session instance
    """
    return Session(engine)
