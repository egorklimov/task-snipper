from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy import BigInteger, func, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tasksnipper_api.tables.issues import TaggingJob
from tasksnipper_api.tables.projects import ProjectRow


async def enqueue_tagging(
    session: AsyncSession, issue_id: int, project_id: int, revision: int
) -> None:
    candidate = select(literal(issue_id, BigInteger), literal(revision, BigInteger)).where(
        ProjectRow.id == project_id, func.cardinality(ProjectRow.allowed_tags) > 0
    )
    await session.execute(
        insert(TaggingJob)
        .from_select(["issue_id", "text_revision"], candidate)
        .on_conflict_do_nothing(index_elements=["issue_id", "text_revision"])
    )


class TaggingQueue:
    def __init__(self, engine: AsyncEngine) -> None:
        self.sessions = async_sessionmaker(engine)

    async def dispatch_next(self, publish: Callable[[int], Awaitable[None]]) -> bool:
        async with self.sessions.begin() as session:
            job = await session.scalar(
                select(TaggingJob)
                .where(TaggingJob.dispatched_at.is_(None))
                .order_by(TaggingJob.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if job is None:
                return False
            await publish(job.id)
            job.dispatched_at = datetime.now(UTC)
        return True
