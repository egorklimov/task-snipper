from collections.abc import AsyncIterator, Awaitable, Callable, Sequence

from temporalio import activity
from temporalio.exceptions import ApplicationError

from tasksnipper_api.features.ingestion.providers import Providers
from tasksnipper_api.features.ingestion.repository import (
    ImportRepository,
    InvalidProjectMapping,
    Phase,
)
from tasksnipper_api.features.ingestion.source import Page, Tracker
from tasksnipper_api.features.ingestion.writer import ImportWriter
from tasksnipper_api.generated import models as api


class ImportActivities:
    def __init__(
        self,
        repository: ImportRepository,
        writer: ImportWriter,
        providers: Providers,
        size: int,
    ) -> None:
        self.repository = repository
        self.writer = writer
        self.providers = providers
        self.size = size

    @activity.defn(name="ingestion.prepare")
    async def prepare(self, import_id: int) -> None:
        await self._check_workflow(import_id)
        await self.repository.progress(import_id, Phase.organization)
        job, tracker = await self._source(import_id)
        async for organizations in _pages(lambda token: tracker.organizations(self.size, token)):
            for organization in organizations:
                if organization.id == job.source.organization_id:
                    destination = job.destination.root
                    if (
                        isinstance(destination, api.IngestionExistingOrganization)
                        and destination.project_mappings
                    ):
                        await self._bind_projects(job, tracker, destination.project_mappings)
                    await self.repository.prepare(import_id, organization.name)
                    return
        raise ApplicationError(
            "Source organization not found", type="MissingSource", non_retryable=True
        )

    @activity.defn(name="ingestion.users")
    async def users(self, import_id: int) -> None:
        await self._check_workflow(import_id)
        await self.repository.progress(import_id, Phase.users)
        job, tracker = await self._source(import_id)
        count = 0
        async for page in _pages(
            lambda token: tracker.users(
                job.source.organization_id,
                self.size,
                token,
            )
        ):
            await self._ensure_actor_active(import_id)
            await self.writer.users(job, page)
            count += len(page)
            await self.repository.progress(import_id, Phase.users, {"users": count})

    @activity.defn(name="ingestion.projects")
    async def projects(self, import_id: int) -> None:
        await self._check_workflow(import_id)
        await self.repository.progress(import_id, Phase.projects)
        job, tracker = await self._source(import_id)
        count = 0
        async for page in _pages(
            lambda token: tracker.projects(
                job.source.organization_id,
                self.size,
                token,
            )
        ):
            try:
                await self._ensure_actor_active(import_id)
                await self.writer.projects(job, page)
            except InvalidProjectMapping as error:
                raise _project_mapping_error(error) from error
            count += len(page)
            await self.repository.progress(import_id, Phase.projects, {"projects": count})

    @activity.defn(name="ingestion.issues")
    async def issues(self, import_id: int) -> None:
        await self._check_workflow(import_id)
        await self.repository.progress(import_id, Phase.issues)
        job, tracker = await self._source(import_id)
        source_org = job.source.organization_id
        count = 0
        completed_projects = 0
        async for projects in _pages(lambda token: tracker.projects(source_org, self.size, token)):
            for project in projects:
                async for page_size in self._project_issues(job, tracker, project.id):
                    count += page_size
                    await self.repository.progress(import_id, Phase.issues, {"issues": count})
                completed_projects += 1
                await self.repository.progress(
                    import_id, Phase.issues, {"issueProjectsCompleted": completed_projects}
                )

    @activity.defn(name="ingestion.finish")
    async def finish(self, import_id: int) -> None:
        await self._check_workflow(import_id)
        await self.repository.progress(import_id, Phase.finished)

    @activity.defn(name="ingestion.fail")
    async def fail(self, import_id: int, reason: str) -> None:
        if await self._owns_workflow(import_id):
            await self.repository.fail(import_id, reason)

    async def _owns_workflow(self, import_id: int) -> bool:
        if not activity.in_activity():
            return True
        workflow_id = activity.info().workflow_id
        return workflow_id is not None and await self.repository.owns_workflow(
            import_id, workflow_id
        )

    async def _check_workflow(self, import_id: int) -> None:
        if not await self._owns_workflow(import_id):
            raise ApplicationError("Import workflow no longer owns this job", non_retryable=True)

    async def _bind_projects(
        self,
        job: api.IngestionImport,
        tracker: Tracker,
        mappings: Sequence[api.IngestionProjectMapping],
    ) -> None:
        remaining = {item.source_project_id for item in mappings}
        async for projects in _pages(
            lambda token: tracker.projects(job.source.organization_id, self.size, token)
        ):
            remaining.difference_update(project.id for project in projects)
            if not remaining:
                break
        if remaining:
            raise _project_mapping_error(
                InvalidProjectMapping("A selected source project is not in the source organization")
            )
        try:
            await self._ensure_actor_active(job.import_id)
            await self.writer.bind_projects(job, mappings)
        except InvalidProjectMapping as error:
            raise _project_mapping_error(error) from error

    async def _ensure_actor_active(self, import_id: int) -> None:
        try:
            await self.repository.ensure_actor_active(import_id)
        except PermissionError as error:
            raise ApplicationError(str(error), non_retryable=True) from error

    async def _source(self, import_id: int) -> tuple[api.IngestionImport, Tracker]:
        await self._ensure_actor_active(import_id)
        job = await self.repository.get(import_id)
        return job, self.providers.get(job.source.provider)

    async def _project_issues(
        self,
        job: api.IngestionImport,
        tracker: Tracker,
        project_id: str,
    ) -> AsyncIterator[int]:
        async for page in _pages(
            lambda token: tracker.issues(
                job.source.organization_id,
                project_id,
                self.size,
                token,
            )
        ):
            try:
                await self._ensure_actor_active(job.import_id)
                await self.writer.issues(job, project_id, page)
            except InvalidProjectMapping as error:
                raise _project_mapping_error(error) from error
            yield len(page)


def _project_mapping_error(error: InvalidProjectMapping) -> ApplicationError:
    return ApplicationError(str(error), type="InvalidProjectMapping", non_retryable=True)


async def _pages[T](read: Callable[[str | None], Awaitable[Page[T]]]) -> AsyncIterator[Sequence[T]]:
    token = None
    seen: set[str] = set()
    while True:
        page = await read(token)
        yield page.items
        token = page.next_token
        if token is None:
            return
        if token in seen:
            raise ApplicationError("Source pagination token repeated", non_retryable=True)
        seen.add(token)
