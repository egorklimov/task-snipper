from collections.abc import Sequence
from dataclasses import replace

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from tasksnipper_api.access import Workspace
from tasksnipper_api.features.issues.models import (
    ImportedIssue,
    Issue,
    IssueCreate,
    IssueUpdate,
    ProjectIssueProgress,
)
from tasksnipper_api.features.issues.repository import IssueRepository
from tasksnipper_api.features.projects.service import ProjectService


class IssueService:
    def __init__(self, repository: IssueRepository, *, projects: ProjectService) -> None:
        self.repository = repository
        self._projects = projects

    @classmethod
    def from_engine(
        cls, engine: AsyncEngine, *, projects: ProjectService, embedding_model: str | None
    ) -> IssueService:
        return cls(IssueRepository(engine, embedding_model=embedding_model), projects=projects)

    async def list_issues(
        self,
        *,
        project_id: int,
        title: str | None,
        page: int,
        page_size: int,
        workspace: Workspace | None = None,
    ) -> tuple[list[Issue], bool]:
        return await self.repository.list(
            project_id=project_id, title=title, page=page, page_size=page_size, workspace=workspace
        )

    async def get_issue(self, issue_id: int, *, workspace: Workspace | None = None) -> Issue:
        issue = await self.repository.get(issue_id, workspace=workspace)
        if issue is None:
            raise LookupError(f"Issue {issue_id} was not found")
        return issue

    async def project_progress(self, workspace: Workspace) -> ProjectIssueProgress:
        if workspace.project_id is None:
            raise ValueError("Select a project to summarize")
        return await self.repository.project_progress(workspace)

    async def create_issue(
        self,
        data: IssueCreate,
        *,
        workspace: Workspace | None = None,
        session: AsyncSession | None = None,
    ) -> Issue:
        if workspace is None:
            project = await self._projects.get_project(data.project_id)
        else:
            title = data.title.strip()
            if not title:
                raise ValueError("Issue title is required")
            if workspace.project_id is not None and workspace.project_id != data.project_id:
                raise PermissionError("Project is outside the current workspace selection")
            projects = await self._projects.list_visible_projects(
                replace(workspace, project_id=data.project_id), session=session
            )
            if not projects:
                raise PermissionError("Project is not visible in this workspace")
            project = projects[0]
            data = replace(data, creator_id=workspace.user_id, title=title)

        if session is None:
            return await self.repository.create(data, organization_id=project.organization_id)
        return await self.repository.create_in_session(
            session, data, organization_id=project.organization_id
        )

    async def import_issues(
        self,
        issues: Sequence[ImportedIssue],
        *,
        organization_id: int,
        project_id: int,
        session: AsyncSession,
    ) -> list[int]:
        return await self.repository.import_in_session(
            session, issues, organization_id=organization_id, project_id=project_id
        )

    async def update_issue(self, issue_id: int, data: IssueUpdate) -> Issue:
        issue = await self.repository.update(issue_id, data)
        if issue is None:
            raise LookupError(f"Issue {issue_id} was not found")
        return issue

    async def change_status(self, issue_id: int, status: str) -> Issue:
        issue = await self.repository.change_status(issue_id, status)
        if issue is None:
            raise LookupError(f"Issue {issue_id} was not found")
        return issue

    async def delete_issue(self, issue_id: int) -> None:
        if not await self.repository.delete(issue_id):
            raise LookupError(f"Issue {issue_id} was not found")
