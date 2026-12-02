from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, Column, DateTime, Sequence, Table, Text, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from tasksnipper_api.database import Base

PROJECT_IDS = Sequence("projects_id_seq", data_type=BigInteger())


PROJECT_MEMBERS = Table(
    "project_members",
    Base.metadata,
    Column("project_id", BigInteger, primary_key=True),
    Column("user_id", BigInteger, primary_key=True),
    Column("organization_id", BigInteger, nullable=False),
)


class ProjectRow(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    organization_id: Mapped[int] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    allowed_tags: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProjectCreateRequestRow(Base):
    __tablename__ = "project_create_requests"

    idempotency_key: Mapped[UUID] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(BigInteger)
    organization_id: Mapped[int] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    allowed_tags: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
