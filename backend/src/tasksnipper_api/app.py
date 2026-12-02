import asyncio
import logging
from collections.abc import AsyncGenerator, Callable, Coroutine
from contextlib import AsyncExitStack, asynccontextmanager
from typing import cast
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI
from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff

from tasksnipper_api.container import ApplicationContainer
from tasksnipper_api.database import create_database_engine
from tasksnipper_api.event_stream import EventStream
from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.authorization.repository import AuthorizationRepository
from tasksnipper_api.features.auth.controller import (
    AuthController,
    SessionSecurity,
    integration_test_cookie,
)
from tasksnipper_api.features.auth.service import AuthService
from tasksnipper_api.features.ingestion.controller import (
    IngestionController,
)
from tasksnipper_api.features.ingestion.events import IMPORT_EVENTS_CHANNEL, ImportEvent
from tasksnipper_api.features.ingestion.providers import Providers
from tasksnipper_api.features.ingestion.repository import ImportRepository
from tasksnipper_api.features.ingestion.workflow import WORKFLOW_NAME as INGESTION_WORKFLOW
from tasksnipper_api.features.issues.assistant.access import AssistantAccess
from tasksnipper_api.features.issues.assistant.controller import AssistantController
from tasksnipper_api.features.issues.assistant.sessions import AssistantSessions
from tasksnipper_api.features.issues.comments.controller import IssueCommentsController
from tasksnipper_api.features.issues.controller import IssuesController
from tasksnipper_api.features.issues.links.controller import IssueLinksController
from tasksnipper_api.features.issues.search.controller import IssueSearchController
from tasksnipper_api.features.issues.search.queue import EmbeddingQueue
from tasksnipper_api.features.issues.search.workflow import INDEX_WORKFLOW
from tasksnipper_api.features.issues.tagging.jobs import TaggingQueue
from tasksnipper_api.features.issues.tagging.workflow import WORKFLOW_NAME as TAGGING_WORKFLOW
from tasksnipper_api.features.issues.updates.controller import IssueUpdatesController
from tasksnipper_api.features.organizations.analytics.controller import (
    OrganizationAnalyticsController,
)
from tasksnipper_api.features.organizations.controller import OrganizationsController
from tasksnipper_api.features.projects.controller import ProjectsController
from tasksnipper_api.features.users.controller import UsersController
from tasksnipper_api.generated.server import create_app as create_rest_app
from tasksnipper_api.generated.server import serve_source_openapi
from tasksnipper_api.generated.server.application import INFO
from tasksnipper_api.generated.server.security import session_cookie
from tasksnipper_api.observability.activity import active_users, enabled, event_loop_lag
from tasksnipper_api.observability.logging import configure_logging
from tasksnipper_api.settings import Settings
from tasksnipper_api.temporal_dispatcher import TemporalDispatcher

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None, *, authentication_required: bool = True
) -> FastAPI:
    settings = settings if settings is not None else Settings.load()
    configure_logging()
    servers = cast("list[dict[str, str]]", INFO.get("servers", []))
    prefix = urlsplit(servers[0]["url"]).path.rstrip("/") if servers else ""
    engine = create_database_engine(settings.get_db_url(), settings.api_db)
    auth = AuthService.from_engine(engine, settings.auth)
    authorization = Authorization(AuthorizationRepository(engine), auth)
    session_security = SessionSecurity(auth, required=authentication_required)
    cache_settings = settings.redis_cache
    redis = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        settings.redis_url.get_secret_value(),
        max_connections=cache_settings.max_connections,
        socket_connect_timeout=cache_settings.socket_connect_timeout,
        socket_timeout=cache_settings.socket_timeout,
        retry=Retry(NoBackoff(), cache_settings.retry_attempts),
    )
    container = ApplicationContainer.create(engine, redis, settings)

    import_repository = ImportRepository(engine, container.organizations, container.projects)
    providers = Providers.create(redis, settings.ingestion)
    import_updates = EventStream(
        engine, IMPORT_EVENTS_CHANNEL, ImportEvent, lambda event: event.import_id
    )
    import_dispatcher = TemporalDispatcher(
        dispatch_next=import_repository.dispatch_next,
        address=settings.ingestion.temporal_address,
        namespace=settings.ingestion.temporal_namespace,
        task_queue=settings.ingestion.task_queue,
        workflow_name=INGESTION_WORKFLOW,
        id_prefix="ingestion",
    )
    tagging = settings.tagging
    tagging_dispatcher = TemporalDispatcher(
        dispatch_next=TaggingQueue(engine).dispatch_next,
        address=tagging.temporal_address,
        namespace=tagging.temporal_namespace,
        task_queue=tagging.task_queue,
        workflow_name=TAGGING_WORKFLOW,
        id_prefix=TAGGING_WORKFLOW,
    )
    ingestion = IngestionController(
        import_repository, providers, import_updates, prefix, authorization
    )

    assistant = settings.assistant
    assistant_controller = AssistantController(
        assistant,
        AssistantAccess(container.users, container.projects),
        AssistantSessions(engine),
        prefix,
        authorization,
    )
    embedding_queue = EmbeddingQueue(engine, assistant.embedding_model)
    embedding_dispatcher = TemporalDispatcher(
        dispatch_next=embedding_queue.dispatch_next,
        address=assistant.temporal_address,
        namespace=assistant.temporal_namespace,
        task_queue=assistant.task_queue,
        workflow_name=INDEX_WORKFLOW,
        id_prefix=INDEX_WORKFLOW,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        jobs: list[tuple[str, Callable[[], Coroutine[object, object, None]]]] = [
            ("issue-events", container.issue_updates.listen),
            ("analytics-events", container.analytics_updates.listen),
            ("ingestion-events", import_updates.listen),
        ]
        if settings.runtime.run_dispatchers:
            jobs.extend(
                (
                    ("analytics-dispatcher", container.report_dispatcher.run),
                    ("ingestion-dispatcher", import_dispatcher.run),
                )
            )
            if tagging.enabled:
                jobs.append(("tagging-dispatcher", tagging_dispatcher.run))
            if assistant.enabled:
                jobs.append(("embedding-dispatcher", embedding_dispatcher.run))
        if enabled():
            jobs.extend(
                (
                    ("active-users", lambda: active_users(engine)),
                    ("event-loop-lag", event_loop_lag),
                )
            )

        async with AsyncExitStack() as cleanup:
            cleanup.push_async_callback(engine.dispose)
            cleanup.push_async_callback(redis.aclose)
            cleanup.push_async_callback(providers.close)
            cleanup.push_async_callback(container.report_dispatcher.close)
            tasks = [asyncio.create_task(run(), name=name) for name, run in jobs]
            for task in tasks:
                task.add_done_callback(_report_background_exit)
            logger.info("TaskSnipper API started", extra={"event": "service.started"})
            try:
                yield
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

    app = create_rest_app(
        authentication=AuthController(auth, authorization),
        authorize=session_security.authorize,
        dependencies=[Depends(session_security.require_same_origin)],
        ingestion=ingestion,
        issue_assistant=assistant_controller,
        issue_search=IssueSearchController(
            assistant, container.users, embedding_queue, authorization
        ),
        organization_analytics=OrganizationAnalyticsController(
            container.analytics, container.analytics_updates, prefix, authorization
        ),
        organizations=OrganizationsController(container.organizations, authorization),
        users=UsersController(container.users, authorization),
        projects=ProjectsController(container.projects, authorization),
        issues=IssuesController(container.issues, authorization),
        issue_links=IssueLinksController(container.issue_links, authorization),
        issue_updates=IssueUpdatesController(container.issue_updates, authorization),
        issue_comments=IssueCommentsController(container.issue_comments, authorization),
        prefix=prefix,
        source_openapi=False,
        lifespan=lifespan,
    )
    serve_source_openapi(app, metadata={"servers": [{"url": prefix or "/"}, *app.servers]})
    if not authentication_required:
        app.dependency_overrides[session_cookie] = integration_test_cookie
    return app


def _report_background_exit(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    logger.error(
        "API background task %s exited unexpectedly",
        task.get_name(),
        exc_info=task.exception(),
        extra={"event": "api.background_task.exited", "task.name": task.get_name()},
    )
