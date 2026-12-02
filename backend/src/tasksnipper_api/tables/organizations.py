from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Sequence, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from tasksnipper_api.database import Base

ORGANIZATION_IDS = Sequence("organizations_id_seq", data_type=BigInteger())


class OrganizationRow(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OrganizationCreateRequestRow(Base):
    __tablename__ = "organization_create_requests"

    idempotency_key: Mapped[UUID] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ReportRow(Base):
    __tablename__ = "organization_analytics_reports"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    organization_id: Mapped[int] = mapped_column(BigInteger)
    requested_by_account_id: Mapped[int | None] = mapped_column(BigInteger)
    idempotency_key: Mapped[UUID | None]
    report_type: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    filters: Mapped[dict[str, object]] = mapped_column(JSONB)
    trace_context: Mapped[dict[str, str]] = mapped_column(JSONB, server_default="{}")
    result: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    failure_reason: Mapped[str | None] = mapped_column(Text)
