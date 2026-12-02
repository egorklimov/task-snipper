import asyncio
from signal import SIGINT, SIGTERM

from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from temporalio.client import Client
from temporalio.worker import Worker

from tasksnipper_api.database import create_database_engine
from tasksnipper_api.features.ingestion.activities import ImportActivities
from tasksnipper_api.features.ingestion.providers import Providers
from tasksnipper_api.features.ingestion.repository import ImportRepository
from tasksnipper_api.features.ingestion.workflow import OrganizationIngestion
from tasksnipper_api.features.ingestion.writer import ImportWriter
from tasksnipper_api.features.issues.service import IssueService
from tasksnipper_api.features.organizations.service import OrganizationService
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.features.users.service import UserService
from tasksnipper_api.observability.logging import configure_logging
from tasksnipper_api.settings import Settings


async def run() -> None:
    settings = Settings.load()
    config = settings.ingestion
    client = await Client.connect(config.temporal_address, namespace=config.temporal_namespace)
    engine = create_database_engine(settings.get_db_url(), settings.ingestion_db)
    redis_config = settings.redis_cache
    redis = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        settings.redis_url.get_secret_value(),
        max_connections=redis_config.max_connections,
        socket_connect_timeout=redis_config.socket_connect_timeout,
        socket_timeout=redis_config.socket_timeout,
        retry=Retry(NoBackoff(), redis_config.retry_attempts),
    )
    providers = Providers.create(redis, config)
    organizations = OrganizationService.from_engine(engine)
    projects = ProjectService.from_engine(engine)
    users = UserService.from_engine(engine)
    issues = IssueService.from_engine(
        engine,
        projects=projects,
        embedding_model=settings.assistant.embedding_model if settings.assistant.enabled else None,
    )
    activities = ImportActivities(
        ImportRepository(engine, organizations, projects),
        ImportWriter(engine, issues, organizations=organizations, projects=projects, users=users),
        providers,
        config.page_size,
    )
    try:
        stop = asyncio.Event()
        for signal in (SIGINT, SIGTERM):
            asyncio.get_running_loop().add_signal_handler(signal, stop.set)
        async with Worker(
            client,
            task_queue=config.task_queue,
            workflows=[OrganizationIngestion],
            activities=[
                activities.prepare,
                activities.users,
                activities.projects,
                activities.issues,
                activities.finish,
                activities.fail,
            ],
            max_concurrent_activities=4,
        ):
            await stop.wait()
    finally:
        await providers.close()
        await redis.aclose()
        await engine.dispose()


if __name__ == "__main__":
    configure_logging()
    asyncio.run(run())
