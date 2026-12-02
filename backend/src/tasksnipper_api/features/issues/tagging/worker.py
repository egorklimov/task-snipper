import asyncio
from signal import SIGINT, SIGTERM

import httpx
from temporalio import activity
from temporalio.client import Client
from temporalio.worker import Worker

from tasksnipper_api.database import create_database_engine
from tasksnipper_api.features.issues.tagging.classifier import OllamaClassifier
from tasksnipper_api.features.issues.tagging.repository import TaggingRepository
from tasksnipper_api.features.issues.tagging.workflow import TagIssue
from tasksnipper_api.observability.logging import configure_logging
from tasksnipper_api.settings import Settings


class TaggingActivities:
    def __init__(self, repository: TaggingRepository, classifier: OllamaClassifier) -> None:
        self.repository = repository
        self.classifier = classifier

    @activity.defn(name="issue-tagging.classify")
    async def classify(self, job_id: int) -> None:
        issue = await self.repository.load(job_id)
        tags = await self.classifier.classify(issue) if issue is not None else []
        await self.repository.apply(job_id, tags)


async def run() -> None:
    settings = Settings.load()
    config = settings.tagging
    client = await Client.connect(config.temporal_address, namespace=config.temporal_namespace)
    engine = create_database_engine(settings.get_db_url(), settings.tagging_db)
    try:
        async with httpx.AsyncClient(
            base_url=config.ollama_url, timeout=config.request_timeout
        ) as http:
            activities = TaggingActivities(
                TaggingRepository(engine), OllamaClassifier(http, config.model)
            )
            stop = asyncio.Event()
            for signal in (SIGINT, SIGTERM):
                asyncio.get_running_loop().add_signal_handler(signal, stop.set)
            async with Worker(
                client,
                task_queue=config.task_queue,
                workflows=[TagIssue],
                activities=[activities.classify],
                max_concurrent_activities=config.concurrency,
            ):
                await stop.wait()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    configure_logging()
    asyncio.run(run())
