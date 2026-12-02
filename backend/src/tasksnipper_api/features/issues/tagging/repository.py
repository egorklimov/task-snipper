from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from tasksnipper_api.features.issues.updates.publisher import record_issue_event
from tasksnipper_api.tables.issues import IssueRow, TaggingJob
from tasksnipper_api.tables.projects import ProjectRow


@dataclass(frozen=True)
class TaggingInput:
    title: str
    description: str
    allowed_tags: list[str]


class TaggingRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self.sessions = async_sessionmaker(engine)

    async def load(self, job_id: int) -> TaggingInput | None:
        async with self.sessions() as session:
            query = (
                select(IssueRow.title, IssueRow.description, ProjectRow.allowed_tags)
                .select_from(TaggingJob)
                .join(IssueRow, IssueRow.id == TaggingJob.issue_id)
                .join(ProjectRow, ProjectRow.id == IssueRow.project_id)
                .where(
                    TaggingJob.id == job_id,
                    TaggingJob.completed_at.is_(None),
                    IssueRow.text_revision == TaggingJob.text_revision,
                )
            )
            row = (await session.execute(query)).one_or_none()
            return TaggingInput(*row) if row is not None else None

    async def apply(self, job_id: int, tags: Sequence[str]) -> None:
        async with self.sessions.begin() as session:
            job = await session.get(TaggingJob, job_id)
            if job is None or job.completed_at is not None:
                return
            # Lock the project before the issue, as in ordinary issue creation.
            allowed = await session.scalar(
                select(ProjectRow.allowed_tags)
                .join(IssueRow, IssueRow.project_id == ProjectRow.id)
                .where(IssueRow.id == job.issue_id)
                .with_for_update(of=ProjectRow, read=True)
            )
            issue = await session.get(IssueRow, job.issue_id, with_for_update={"key_share": True})
            if issue is None:
                return
            completed = await session.scalar(
                update(TaggingJob)
                .where(TaggingJob.id == job_id, TaggingJob.completed_at.is_(None))
                .values(completed_at=datetime.now(UTC))
                .returning(TaggingJob.id)
            )
            if completed is None or issue.text_revision != job.text_revision:
                return
            accepted = set(tags)
            automatic_tags = [tag for tag in allowed or [] if tag in accepted]
            if issue.automatic_tags != automatic_tags:
                issue.automatic_tags = automatic_tags
                issue.updated_at = datetime.now(UTC)
                await record_issue_event(session, issue, "issue.updated")
