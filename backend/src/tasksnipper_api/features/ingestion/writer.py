from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tasksnipper_api.features.ingestion.repository import (
    InvalidProjectMapping,
    validate_project_targets,
)
from tasksnipper_api.features.ingestion.source import SourceIssue, SourceProject, SourceUser
from tasksnipper_api.features.issues.models import ImportedIssue
from tasksnipper_api.features.issues.service import IssueService
from tasksnipper_api.features.organizations.service import OrganizationService
from tasksnipper_api.features.projects.models import ProjectCreate
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.features.users.service import UserService
from tasksnipper_api.generated import models as api
from tasksnipper_api.tables.ingestion import SourceLink


class ImportWriter:
    def __init__(
        self,
        engine: AsyncEngine,
        issue_service: IssueService,
        *,
        organizations: OrganizationService,
        projects: ProjectService,
        users: UserService,
    ) -> None:
        self.sessions = async_sessionmaker(engine)
        self.issue_service = issue_service
        self.organizations = organizations
        self.project_service = projects
        self.user_service = users

    async def _lock_target(self, session: AsyncSession, target: int) -> None:
        # Serialize ingestion within a destination organization.
        if not await self.organizations.lock(target, session=session, for_write=True):
            raise LookupError("Destination organization was deleted")

    async def users(self, job: api.IngestionImport, users: Sequence[SourceUser]) -> None:
        target = _destination(job)
        async with self.sessions.begin() as session:
            await self._lock_target(session, target)
            for source in users:
                link = await _link(session, job, "user", source.id)
                linked_id = link.local_id if link is not None else None
                user_id = await self.user_service.import_person(
                    target,
                    name=source.name,
                    email=source.email,
                    linked_id=linked_id,
                    session=session,
                )
                if user_id != linked_id:
                    _record(session, job, "user", source.id, user_id, link)

    async def bind_projects(
        self, job: api.IngestionImport, mappings: Sequence[api.IngestionProjectMapping]
    ) -> None:
        target = _destination(job)
        async with self.sessions.begin() as session:
            await self._lock_target(session, target)
            await validate_project_targets(self.project_service, session, target, mappings)
            for mapping in mappings:
                link = await _link(session, job, "project", mapping.source_project_id)
                if (
                    link is not None
                    and link.local_id != mapping.target_project_id
                    and await self.project_service.find_ids_in_organization(
                        target, {link.local_id}, session=session
                    )
                ):
                    raise InvalidProjectMapping(
                        "A source project is already linked to a different destination project"
                    )
                _record(
                    session,
                    job,
                    "project",
                    mapping.source_project_id,
                    mapping.target_project_id,
                    link,
                )

    async def projects(self, job: api.IngestionImport, projects: Sequence[SourceProject]) -> None:
        target = _destination(job)
        explicit_targets = _explicit_project_targets(job)
        async with self.sessions.begin() as session:
            await self._lock_target(session, target)
            for source in projects:
                link = await _link(session, job, "project", source.id)
                project_id = None
                if link is not None and await self.project_service.find_ids_in_organization(
                    target, {link.local_id}, session=session
                ):
                    project_id = link.local_id
                selected = explicit_targets.get(source.id)
                if selected is not None and project_id != selected:
                    raise InvalidProjectMapping(
                        "A selected destination project is no longer available"
                    )
                if project_id is None:
                    project = await self.project_service.create_project(
                        ProjectCreate(organization_id=target, title=source.name, description=""),
                        session=session,
                    )
                    project_id = project.id
                    _record(session, job, "project", source.id, project_id, link)
                member_ids = {
                    await _reference(session, job, "user", source_id)
                    for source_id in source.member_ids
                }
                await self.project_service.add_members(
                    target, project_id, member_ids, session=session
                )

    async def issues(
        self,
        job: api.IngestionImport,
        project_source_id: str,
        issues: Sequence[SourceIssue],
    ) -> None:
        target = _destination(job)
        async with self.sessions.begin() as session:
            await self._lock_target(session, target)
            project_id = await _reference(session, job, "project", project_source_id)
            selected = _explicit_project_targets(job).get(project_source_id)
            if selected is not None and project_id != selected:
                raise InvalidProjectMapping("A selected destination project is no longer available")
            source_users = {
                source_user
                for item in issues
                for source_user in (item.reporter_id, item.assignee_id)
                if source_user is not None
            }
            mapped_users = {
                source_user: await _reference(session, job, "user", source_user)
                for source_user in sorted(source_users)
            }
            links = [await _link(session, job, "issue", source.id) for source in issues]
            entries = [
                ImportedIssue(
                    title=source.title,
                    description=source.description,
                    status=source.status,
                    creator_id=mapped_users[source.reporter_id],
                    assignee_id=mapped_users[source.assignee_id] if source.assignee_id else None,
                    created_at=source.created_at,
                    updated_at=source.updated_at,
                    linked_id=link.local_id if link is not None else None,
                )
                for source, link in zip(issues, links, strict=True)
            ]
            try:
                issue_ids = await self.issue_service.import_issues(
                    entries,
                    organization_id=target,
                    project_id=project_id,
                    session=session,
                )
            except LookupError as error:
                if selected is not None:
                    raise InvalidProjectMapping(
                        "A selected destination project is no longer available"
                    ) from error
                raise
            for source, issue_id, link in zip(issues, issue_ids, links, strict=True):
                if link is None or link.local_id != issue_id:
                    _record(session, job, "issue", source.id, issue_id, link)


def _explicit_project_targets(job: api.IngestionImport) -> dict[str, int]:
    destination = job.destination.root
    if isinstance(destination, api.IngestionExistingOrganization):
        return {
            item.source_project_id: item.target_project_id
            for item in destination.project_mappings or []
        }
    return {}


def _destination(job: api.IngestionImport) -> int:
    if job.organization_id is None:
        raise LookupError("Destination organization is not available")
    return job.organization_id


async def _link(
    session: AsyncSession,
    job: api.IngestionImport,
    kind: str,
    source_id: str,
) -> SourceLink | None:
    return await session.get(
        SourceLink,
        (_destination(job), job.source.provider.value, job.source.organization_id, kind, source_id),
    )


async def _reference(
    session: AsyncSession,
    job: api.IngestionImport,
    kind: str,
    source_id: str,
) -> int:
    link = await _link(session, job, kind, source_id)
    if link is None:
        raise LookupError(f"Unknown source {kind} reference")
    return link.local_id


def _record(
    session: AsyncSession,
    job: api.IngestionImport,
    kind: str,
    source_id: str,
    local_id: int,
    link: SourceLink | None,
) -> None:
    if link is None:
        session.add(
            SourceLink(
                organization_id=_destination(job),
                provider=job.source.provider.value,
                source_organization_id=job.source.organization_id,
                kind=kind,
                source_id=source_id,
                local_id=local_id,
            )
        )
    else:
        link.local_id = local_id
