import asyncio
import logging
from dataclasses import replace
from datetime import UTC, datetime
from signal import SIGINT, SIGTERM

import httpx
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from opentelemetry.trace import SpanKind, StatusCode, get_current_span
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from tasksnipper_api.database import create_database_engine
from tasksnipper_api.features.issues.assistant.access import AssistantAccess
from tasksnipper_api.features.issues.assistant.chat import AssistantChat
from tasksnipper_api.features.issues.assistant.checkpoints import connection_string
from tasksnipper_api.features.issues.assistant.graph import AssistantGraph
from tasksnipper_api.features.issues.assistant.sessions import (
    AssistantSessions,
    Claim,
    ClaimLost,
    Stage,
    TurnResult,
)
from tasksnipper_api.features.issues.assistant.tools.registry import (
    AssistantTools,
    api_issue_reference,
    issue_reference,
)
from tasksnipper_api.features.issues.models import IssueConflict, IssueCreate
from tasksnipper_api.features.issues.search.embeddings import OllamaEmbeddings
from tasksnipper_api.features.issues.search.repository import IssueSearch
from tasksnipper_api.features.issues.service import IssueService
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.features.users.service import UserService
from tasksnipper_api.observability.genai import AGENT_DURATION, bind_turn, turn_attributes
from tasksnipper_api.observability.logging import configure_logging
from tasksnipper_api.observability.telemetry import (
    ASSISTANT_CONFIRMATION_DURATION,
    ASSISTANT_QUEUE_DELAY,
    observe,
    trace_context,
    tracer,
)
from tasksnipper_api.settings import Settings

logger = logging.getLogger(__name__)


class AssistantWorker:
    def __init__(
        self,
        sessions: AssistantSessions,
        graph: AssistantGraph,
        access: AssistantAccess,
        issues: IssueService,
        timeout: float,
        prefix: str,
    ) -> None:
        self.sessions = sessions
        self.graph = graph
        self.access = access
        self.issues = issues
        self.timeout = timeout
        self.prefix = prefix

    async def run(self, stopping: asyncio.Event) -> None:
        while not stopping.is_set():
            try:
                claim = await self.sessions.claim_next(self.timeout)
                if claim is not None:
                    await self.process(claim)
                    continue
            except SQLAlchemyError:
                logger.exception("Could not process the assistant queue. Retrying.")
            try:
                await asyncio.wait_for(stopping.wait(), timeout=0.5)
            except TimeoutError:
                continue

    async def process(self, claim: Claim) -> None:
        operation = "confirm_issue" if claim.request.confirmed_issue else "invoke_agent"
        labels = {"operation": operation}
        age = max((datetime.now(UTC) - claim.created_at).total_seconds(), 0)
        ASSISTANT_QUEUE_DELAY.record(age, labels)
        with (
            bind_turn(str(claim.session_id), str(claim.turn_id)) as details,
            tracer.start_as_current_span(
                "assistant.turn.process",
                context=trace_context(claim.trace_context),
                attributes={
                    **details,
                    "tasksnipper.organization.id": claim.scope.organization_id,
                    "tasksnipper.assistant.queue.delay": age,
                },
                kind=SpanKind.CONSUMER,
                record_exception=False,
            ) as span,
        ):
            try:
                name = "assistant.confirm_issue"
                histogram = ASSISTANT_CONFIRMATION_DURATION
                attributes = details
                if operation == "invoke_agent":
                    name = "invoke_agent TaskSnipper"
                    histogram = AGENT_DURATION
                    labels = {
                        "gen_ai.operation.name": operation,
                        "gen_ai.agent.name": "TaskSnipper",
                    }
                    attributes = {**details, **labels}
                with observe(name, histogram, dimensions=labels, attributes=attributes):
                    await self._execute(claim)
            except ClaimLost:
                span.set_attribute("tasksnipper.assistant.turn.status", "reclaimed")
                logger.info(
                    "Assistant turn reclaimed",
                    extra={**details, "event": "assistant.turn.reclaimed"},
                )
            except (IssueConflict, PermissionError, LookupError) as error:
                span.set_attribute("tasksnipper.assistant.turn.status", "failed")
                span.set_attribute("error.type", type(error).__name__)
                span.set_status(StatusCode.ERROR)
                await self._fail(claim, str(error))
            except TimeoutError:
                span.set_attribute("tasksnipper.assistant.turn.status", "failed")
                span.set_attribute("error.type", "timeout")
                span.set_status(StatusCode.ERROR)
                await self._fail(claim, "The assistant timed out. Try again.")
            except Exception as error:
                span.set_attribute("tasksnipper.assistant.turn.status", "failed")
                span.set_attribute("error.type", type(error).__name__)
                span.set_status(StatusCode.ERROR)
                logger.error(
                    "Assistant turn failed",
                    extra={
                        **details,
                        "event": "assistant.turn.failed",
                        "error.type": type(error).__name__,
                    },
                )
                await self._fail(claim, "The assistant could not complete this turn. Try again.")
            else:
                span.set_attribute("tasksnipper.assistant.turn.status", "succeeded")
                logger.info(
                    "Assistant turn completed",
                    extra={**details, "event": "assistant.turn.completed", "operation": operation},
                )

    async def _execute(self, claim: Claim) -> None:
        async with asyncio.timeout(self.timeout):
            scope = claim.scope
            confirmed = claim.request.confirmed_issue
            project_id = (
                None if confirmed else claim.request.selected_project_id or scope.project_id
            )
            scope = await self.access.workspace(scope.user_id, scope.organization_id, project_id)
            claim = replace(claim, scope=scope)
            if scope.project_id is not None:
                get_current_span().set_attribute("tasksnipper.project.id", scope.project_id)
            if confirmed is not None:
                await self.sessions.stage(claim, Stage.saving_issue)
                data = IssueCreate(
                    project_id=confirmed.project_id,
                    title=confirmed.title,
                    description=confirmed.description,
                )

                async def save(session: AsyncSession) -> TurnResult:
                    issue = await self.issues.create_issue(
                        data, workspace=claim.scope, session=session
                    )
                    ref = api_issue_reference(issue_reference(issue, self.prefix))
                    return TurnResult(f"Created issue {issue.short_id}.", [ref])

                with tracer.start_as_current_span(
                    "issue.create",
                    attributes={
                        **turn_attributes(),
                        "tasksnipper.assistant.draft.id": str(confirmed.draft_id),
                        "tasksnipper.project.id": confirmed.project_id,
                    },
                    record_exception=False,
                ) as span:
                    result = await self.sessions.complete(claim, save)
                    span.set_attribute("tasksnipper.issue.id", result.issues[0].id)
                return

            async def stage(value: Stage) -> None:
                get_current_span().add_event("assistant.turn.stage", {"stage": value.value})
                await self.sessions.stage(claim, value)

            async def delta(value: str) -> None:
                await self.sessions.delta(claim, value)

            history = await self.sessions.history(claim)
            result = await self.graph.run(
                claim, history.messages, stage, delta, pending_draft=history.pending_draft
            )

            async def finish(_: AsyncSession) -> TurnResult:
                return result

            await self.sessions.complete(claim, finish)

    async def _fail(self, claim: Claim, reason: str) -> None:
        try:
            await self.sessions.fail(claim, reason)
        except ClaimLost:
            logger.info("Assistant turn %s was reclaimed before failing", claim.turn_id)


async def run() -> None:
    settings = Settings.load()
    config = settings.assistant
    engine = create_database_engine(settings.get_db_url(), settings.tagging_db)
    try:
        pool: AsyncConnectionPool[AsyncConnection[DictRow]] = AsyncConnectionPool(
            connection_string(settings),
            kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
            min_size=1,
            max_size=3,
            open=False,
        )
        async with (
            pool,
            httpx.AsyncClient(base_url=config.ollama_url, timeout=config.request_timeout) as ollama,
        ):
            projects = ProjectService.from_engine(engine)
            issues = IssueService.from_engine(
                engine,
                embedding_model=config.embedding_model,
                projects=projects,
            )
            access = AssistantAccess(UserService.from_engine(engine), projects)
            search = IssueSearch(engine, OllamaEmbeddings(ollama, config.embedding_model))
            prefix = "/v1"
            tools = AssistantTools(projects, issues, search, prefix)
            graph = AssistantGraph(
                AssistantChat(ollama, config.chat_model), tools, AsyncPostgresSaver(pool)
            )
            worker = AssistantWorker(
                AssistantSessions(engine), graph, access, issues, config.request_timeout, prefix
            )
            stopping = asyncio.Event()
            for signum in (SIGINT, SIGTERM):
                asyncio.get_running_loop().add_signal_handler(signum, stopping.set)
            await worker.run(stopping)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    configure_logging()
    asyncio.run(run())
