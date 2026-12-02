import asyncio
from contextlib import suppress
from datetime import timedelta
from hashlib import sha256
from signal import SIGINT, SIGTERM

import httpx
from opentelemetry.trace import SpanKind
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from temporalio import activity
from temporalio.client import (
    Client,
    Schedule,
    ScheduleActionStartWorkflow,
    ScheduleAlreadyRunningError,
    ScheduleIntervalSpec,
    ScheduleSpec,
)
from temporalio.common import WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.worker import Worker

from tasksnipper_api.database import create_database_engine
from tasksnipper_api.features.issues.search.embeddings import OllamaEmbeddings, vector_parameter
from tasksnipper_api.features.issues.search.queue import EmbeddingQueue
from tasksnipper_api.features.issues.search.workflow import EmbedIssue, ReconcileEmbeddings
from tasksnipper_api.observability.logging import configure_logging
from tasksnipper_api.observability.telemetry import trace_context, tracer
from tasksnipper_api.settings import Settings

_LOAD = text("""
    SELECT i.id, i.title, i.description, j.trace_context
    FROM issue_embedding_jobs j
    JOIN issues i ON i.id = j.issue_id AND i.text_revision = j.text_revision
    LEFT JOIN issue_embeddings e
        ON e.issue_id = i.id AND e.model = j.model AND e.text_revision = i.text_revision
    WHERE j.id = :job_id AND j.model = :model AND e.issue_id IS NULL
""")

_STORE = text("""
    WITH current_issue AS (
        SELECT i.id, i.text_revision, j.model
        FROM issue_embedding_jobs j
        JOIN issues i ON i.id = j.issue_id AND i.text_revision = j.text_revision
        WHERE j.id = :job_id AND j.model = :model
        FOR NO KEY UPDATE OF i
    )
    INSERT INTO issue_embeddings (issue_id, model, text_revision, embedding)
    SELECT id, model, text_revision, CAST(CAST(:embedding AS text) AS vector) FROM current_issue
    ON CONFLICT (issue_id, model) DO UPDATE
    SET text_revision = EXCLUDED.text_revision, embedding = EXCLUDED.embedding
    WHERE issue_embeddings.text_revision < EXCLUDED.text_revision
""")


class EmbeddingActivities:
    def __init__(self, engine: AsyncEngine, embeddings: OllamaEmbeddings) -> None:
        self.sessions = async_sessionmaker(engine)
        self.embeddings = embeddings
        self.queue = EmbeddingQueue(engine, embeddings.model)

    @activity.defn(name="issue-embedding.index")
    async def index(self, job_id: int) -> None:
        params = {"job_id": job_id, "model": self.embeddings.model}
        async with self.sessions() as session:
            issue = (await session.execute(_LOAD, params)).one_or_none()
        if issue is None:
            return
        issue_id, title, description, carrier = issue
        with tracer.start_as_current_span(
            "issue.embedding.process",
            context=trace_context(carrier),
            kind=SpanKind.CONSUMER,
            attributes={
                "tasksnipper.issue.id": issue_id,
                "tasksnipper.embedding.job.id": job_id,
                "tasksnipper.temporal.activity.attempt": activity.info().attempt
                if activity.in_activity()
                else 1,
            },
            record_exception=False,
        ):
            embedding = await self.embeddings.embed(f"{title[:1000]}\n\n{description[:12000]}")
            async with self.sessions.begin() as session:
                await session.execute(_STORE, params | {"embedding": vector_parameter(embedding)})

    @activity.defn(name="issue-embedding.fail")
    async def fail(self, job_id: int) -> None:
        async with self.sessions.begin() as session:
            await session.execute(
                text("UPDATE issue_embedding_jobs SET failed_at = now() WHERE id = :job_id"),
                {"job_id": job_id},
            )

    @activity.defn(name="issue-embedding.reconcile-batch")
    async def reconcile_batch(self, after: int) -> int:
        return await self.queue.reconcile_batch(after) or 0


async def run() -> None:
    settings = Settings.load()
    config = settings.assistant
    client = await Client.connect(config.temporal_address, namespace=config.temporal_namespace)
    engine = create_database_engine(settings.get_db_url(), settings.tagging_db)
    try:
        async with httpx.AsyncClient(
            base_url=config.ollama_url, timeout=config.request_timeout
        ) as http:
            activities = EmbeddingActivities(engine, OllamaEmbeddings(http, config.embedding_model))
            stop = asyncio.Event()
            for signum in (SIGINT, SIGTERM):
                asyncio.get_running_loop().add_signal_handler(signum, stop.set)
            async with Worker(
                client,
                task_queue=config.task_queue,
                workflows=[EmbedIssue, ReconcileEmbeddings],
                activities=[activities.index, activities.fail, activities.reconcile_batch],
                max_concurrent_activities=2,
            ):
                schedule_id = "issue-embedding-reconciliation"
                with suppress(ScheduleAlreadyRunningError):
                    await client.create_schedule(
                        schedule_id,
                        Schedule(
                            action=ScheduleActionStartWorkflow(
                                ReconcileEmbeddings.run,
                                id=schedule_id,
                                task_queue=config.task_queue,
                            ),
                            spec=ScheduleSpec(
                                intervals=[ScheduleIntervalSpec(every=timedelta(minutes=15))]
                            ),
                        ),
                    )
                model_id = sha256(config.embedding_model.encode()).hexdigest()[:16]
                with suppress(WorkflowAlreadyStartedError):
                    await client.start_workflow(
                        ReconcileEmbeddings.run,
                        id=f"{schedule_id}-initial-{model_id}",
                        task_queue=config.task_queue,
                        id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE,
                    )
                await stop.wait()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    configure_logging()
    asyncio.run(run())
