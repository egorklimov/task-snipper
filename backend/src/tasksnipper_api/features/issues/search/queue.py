from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tasksnipper_api.observability.telemetry import trace_carrier
from tasksnipper_api.tables.issues import EmbeddingJob


async def enqueue_embedding(
    session: AsyncSession, issue_id: int, revision: int, model: str
) -> None:
    await session.execute(
        insert(EmbeddingJob)
        .values(
            issue_id=issue_id, text_revision=revision, model=model, trace_context=trace_carrier()
        )
        .on_conflict_do_nothing(index_elements=["issue_id", "text_revision", "model"])
    )


_RECONCILE = text("""
    WITH batch AS (
        SELECT i.id, i.text_revision
        FROM issues i
        LEFT JOIN issue_embeddings e
            ON e.issue_id = i.id AND e.model = :model AND e.text_revision = i.text_revision
        WHERE i.id > :after AND e.issue_id IS NULL
          AND NOT EXISTS (
              SELECT 1 FROM issue_embedding_jobs j
              WHERE j.issue_id = i.id AND j.model = :model
                AND j.text_revision = i.text_revision
          )
        ORDER BY i.id LIMIT 128
    ), enqueued AS (
        INSERT INTO issue_embedding_jobs (issue_id, text_revision, model)
        SELECT id, text_revision, :model FROM batch
        ON CONFLICT (issue_id, text_revision, model) DO NOTHING
    )
    SELECT max(id) FROM batch
""")


_INDEX_COVERAGE = text("""
    SELECT count(*) AS total,
           count(e.issue_id) AS indexed,
           count(*) FILTER (WHERE e.issue_id IS NULL AND j.failed_at IS NOT NULL) AS failed
    FROM projects p
    JOIN issues i ON i.project_id = p.id AND i.organization_id = p.organization_id
    LEFT JOIN issue_embeddings e
        ON e.issue_id = i.id AND e.model = :model AND e.text_revision = i.text_revision
    LEFT JOIN issue_embedding_jobs j
        ON j.issue_id = i.id AND j.model = :model AND j.text_revision = i.text_revision
    WHERE p.organization_id = :organization_id
""")


@dataclass(frozen=True)
class IndexCoverage:
    total: int
    indexed: int
    failed: int

    @property
    def pending(self) -> int:
        return self.total - self.indexed - self.failed


class EmbeddingQueue:
    def __init__(self, engine: AsyncEngine, model: str) -> None:
        self.sessions = async_sessionmaker(engine)
        self.model = model

    async def organization_coverage(self, organization_id: int) -> IndexCoverage:
        async with self.sessions() as session:
            result = await session.execute(
                _INDEX_COVERAGE, {"organization_id": organization_id, "model": self.model}
            )
            row = result.one()
            return IndexCoverage(total=row.total, indexed=row.indexed, failed=row.failed)

    async def dispatch_next(self, publish: Callable[[int], Awaitable[None]]) -> bool:
        async with self.sessions.begin() as session:
            job = await session.scalar(
                select(EmbeddingJob)
                .where(EmbeddingJob.dispatched_at.is_(None), EmbeddingJob.model == self.model)
                .order_by(EmbeddingJob.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if job is None:
                return False
            await publish(job.id)
            job.dispatched_at = datetime.now(UTC)
        return True

    async def reconcile_batch(self, after: int) -> int | None:
        async with self.sessions.begin() as session:
            if after == 0:
                await session.execute(
                    text("""
                        DELETE FROM issue_embedding_jobs
                        WHERE model = :model AND failed_at < now() - interval '10 minutes'
                    """),
                    {"model": self.model},
                )
            result: int | None = await session.scalar(
                _RECONCILE, {"model": self.model, "after": after}
            )
            return result
