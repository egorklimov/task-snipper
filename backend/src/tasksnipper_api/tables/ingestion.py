from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from tasksnipper_api.database import Base


class ImportRow(Base):
    __tablename__ = "ingestion_imports"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    idempotency_key: Mapped[UUID | None]
    workflow_token: Mapped[UUID | None] = mapped_column(server_default=func.gen_random_uuid())
    source_organization_name: Mapped[str | None] = mapped_column(Text)
    request: Mapped[dict[str, object]] = mapped_column(JSONB)
    organization_id: Mapped[int | None] = mapped_column(BigInteger)
    requested_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(Text, server_default="queued")
    phase: Mapped[str] = mapped_column(Text, server_default="queued")
    counts: Mapped[dict[str, int]] = mapped_column(JSONB)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SourceLink(Base):
    __tablename__ = "ingestion_source_links"

    organization_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    provider: Mapped[str] = mapped_column(primary_key=True)
    source_organization_id: Mapped[str] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(primary_key=True)
    source_id: Mapped[str] = mapped_column(primary_key=True)
    local_id: Mapped[int] = mapped_column(BigInteger)
