from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from tasksnipper_api.database import Base


class AssistantSessionRow(Base):
    __tablename__ = "assistant_sessions"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(BigInteger)
    user_id: Mapped[int] = mapped_column(BigInteger)
    project_id: Mapped[int | None] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(Text)
    trace_context: Mapped[dict[str, str]] = mapped_column(JSONB, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TurnRow(Base):
    __tablename__ = "assistant_turns"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    turn_id: Mapped[UUID]
    session_id: Mapped[UUID]
    organization_id: Mapped[int] = mapped_column(BigInteger)
    user_id: Mapped[int] = mapped_column(BigInteger)
    idempotency_key: Mapped[UUID]
    request: Mapped[dict[str, object]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, server_default="queued")
    stage: Mapped[str | None] = mapped_column(Text)
    reply: Mapped[str] = mapped_column(Text, server_default="")
    issues: Mapped[list[dict[str, object]]] = mapped_column(JSONB, server_default="[]")
    blocks: Mapped[list[dict[str, object]]] = mapped_column(JSONB, server_default="[]")
    pending_issue: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))
    failure_reason: Mapped[str | None] = mapped_column(Text)
    last_event_id: Mapped[int] = mapped_column(BigInteger, server_default="0")
    replay_floor: Mapped[int] = mapped_column(BigInteger, server_default="0")
    claim_token: Mapped[UUID | None]
    claim_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    trace_context: Mapped[dict[str, str]] = mapped_column(JSONB, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TurnEvent(Base):
    __tablename__ = "assistant_turn_events"

    turn_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    sequence: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    data: Mapped[dict[str, object]] = mapped_column(JSONB)
