from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from tasksnipper_api.database import Base


class IssueRow(Base):
    __tablename__ = "issues"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    project_id: Mapped[int] = mapped_column(BigInteger)
    short_id: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    organization_id: Mapped[int] = mapped_column(BigInteger)
    created_by: Mapped[int | None] = mapped_column(BigInteger)
    assignee_id: Mapped[int | None] = mapped_column(BigInteger)
    manual_tags: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    automatic_tags: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    text_revision: Mapped[int] = mapped_column(BigInteger, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CommentRow(Base):
    __tablename__ = "issue_comments"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    issue_id: Mapped[int] = mapped_column(BigInteger)
    author_id: Mapped[int | None] = mapped_column(BigInteger)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IssueLinkTypeRow(Base):
    __tablename__ = "project_issue_link_types"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    project_id: Mapped[int] = mapped_column(BigInteger)
    name: Mapped[str] = mapped_column(Text)


class IssueLinkRow(Base):
    __tablename__ = "issue_links"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    project_id: Mapped[int] = mapped_column(BigInteger)
    source_issue_id: Mapped[int] = mapped_column(BigInteger)
    target_issue_id: Mapped[int] = mapped_column(BigInteger)
    link_type_id: Mapped[int] = mapped_column(BigInteger)
    comment: Mapped[str] = mapped_column(Text)


class TaggingJob(Base):
    __tablename__ = "issue_tagging_jobs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    issue_id: Mapped[int] = mapped_column(BigInteger)
    text_revision: Mapped[int] = mapped_column(BigInteger)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EmbeddingJob(Base):
    __tablename__ = "issue_embedding_jobs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    issue_id: Mapped[int] = mapped_column(BigInteger)
    text_revision: Mapped[int] = mapped_column(BigInteger)
    model: Mapped[str] = mapped_column(Text)
    trace_context: Mapped[dict[str, str]] = mapped_column(JSONB, server_default="{}")
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
