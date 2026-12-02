from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from tasksnipper_api.access import Workspace
from tasksnipper_api.features.projects.models import Project, ProjectCreate, ProjectUpdate
from tasksnipper_api.features.projects.repository import ProjectRepository


class ProjectService:
    def __init__(self, repository: ProjectRepository) -> None:
        self.repository = repository

    @classmethod
    def from_engine(cls, engine: AsyncEngine) -> ProjectService:
        return cls(ProjectRepository(engine))

    async def list_projects(
        self,
        *,
        organization_id: int,
        page: int,
        page_size: int,
        workspace: Workspace | None = None,
    ) -> tuple[list[Project], bool]:
        return await self.repository.list_for_organization(
            organization_id=organization_id, page=page, page_size=page_size, workspace=workspace
        )

    async def list_visible_projects(
        self, workspace: Workspace, *, title: str | None = None, session: AsyncSession | None = None
    ) -> list[Project]:
        return await self.repository.list_visible(workspace, title=title, session=session)

    async def get_project(self, project_id: int) -> Project:
        project = await self.repository.get(project_id)
        if project is None:
            raise LookupError(f"Project {project_id} was not found")
        return project

    async def find_ids_in_organization(
        self,
        organization_id: int,
        project_ids: set[int],
        *,
        session: AsyncSession,
        lock: bool = False,
    ) -> set[int]:
        return await self.repository.find_ids_in_organization(
            organization_id, project_ids, session=session, lock=lock
        )

    async def add_members(
        self,
        organization_id: int,
        project_id: int,
        member_ids: set[int],
        *,
        session: AsyncSession,
    ) -> None:
        await self.repository.add_members(organization_id, project_id, member_ids, session=session)

    async def create_project(
        self,
        data: ProjectCreate,
        *,
        idempotency_key: UUID | None = None,
        session: AsyncSession | None = None,
    ) -> Project:
        return await self.repository.create(data, idempotency_key=idempotency_key, session=session)

    async def update_project(self, project_id: int, data: ProjectUpdate) -> Project:
        project = await self.repository.update(project_id, data)
        if project is None:
            raise LookupError(f"Project {project_id} was not found")
        return project

    async def delete_project(self, project_id: int) -> None:
        if not await self.repository.delete(project_id):
            raise LookupError(f"Project {project_id} was not found")
