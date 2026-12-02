from datetime import datetime
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import BaseModel, Field

from tasksnipper_api.access import Workspace
from tasksnipper_api.features.issues.models import Issue
from tasksnipper_api.features.issues.search.repository import IssueMatch, IssueSearch
from tasksnipper_api.features.issues.service import IssueService
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.generated import models as api


class IssueReference(BaseModel):
    id: int
    project_id: int
    short_id: str
    title: str
    url: str


class IssueState(IssueReference):
    status: str
    updated_at: datetime


class IssueDetails(IssueState):
    description: str


class ProjectProgress(BaseModel):
    project_id: int
    title: str
    total_issues: int
    counts_by_status: dict[str, int]
    recently_updated: list[IssueState]


class ProjectReference(BaseModel):
    id: int
    title: str


class IssueDraft(BaseModel):
    project_id: int
    title: str
    description: str


class ToolResult(BaseModel):
    projects: list[ProjectReference] = Field(default_factory=list[ProjectReference])
    issues: list[IssueReference] = Field(default_factory=list[IssueReference])
    pending_issue: IssueDraft | None = None
    issue_details: IssueDetails | None = None
    project_progress: ProjectProgress | None = None
    show_projects: bool = False
    project_selection_required: bool = False


class AssistantTools:
    def __init__(
        self, projects: ProjectService, issues: IssueService, search: IssueSearch, prefix: str
    ) -> None:
        self.projects = projects
        self.issues = issues
        self.search = search
        self.prefix = prefix

    async def find_projects(
        self, workspace: Workspace, *, title: str | None = None
    ) -> list[ProjectReference]:
        projects = await self.projects.list_visible_projects(workspace, title=title)
        return [ProjectReference(id=project.id, title=project.title) for project in projects]

    def server(self, scope: Workspace, *, focus_project: bool = False) -> FastMCP:
        server = FastMCP("TaskSnipper")
        project_scope = scope if focus_project else Workspace(scope.user_id, scope.organization_id)

        @server.tool(structured_output=False)
        async def list_projects(
            project_title: Annotated[str, Field(min_length=1, max_length=6000)] | None = None,
            show_to_user: bool = False,
        ) -> ToolResult:
            """List visible projects or find an exact title. Set show_to_user for a list request."""
            title = project_title.strip() if project_title is not None else None
            return ToolResult(
                projects=await self.find_projects(project_scope, title=title),
                show_projects=show_to_user,
            )

        @server.tool(structured_output=False)
        async def search_issues(
            query: Annotated[str, Field(min_length=1, max_length=4000)],
        ) -> ToolResult:
            """Find related issues in the current workspace. Pass a short problem description."""
            matches = await self.search.find(scope, query.strip())
            return ToolResult(issues=[issue_reference(match, self.prefix) for match in matches])

        @server.tool(structured_output=False)
        async def get_issue(issue_id: Annotated[int, Field(gt=0)]) -> ToolResult:
            """Read the description and status of a visible issue to assess it."""
            try:
                issue = await self.issues.get_issue(
                    issue_id, workspace=Workspace(scope.user_id, scope.organization_id)
                )
            except LookupError as error:
                raise ToolError("Issue is not visible in this organization") from error
            details = IssueDetails(
                **issue_reference(issue, self.prefix).model_dump(),
                status=issue.status,
                updated_at=issue.updated_at,
                description=issue.description,
            )
            return ToolResult(issues=[details], issue_details=details)

        @server.tool(structured_output=False)
        async def get_project_progress(
            project_id: Annotated[int, Field(gt=0)] | None = None,
            project_title: Annotated[str, Field(min_length=1, max_length=6000)] | None = None,
        ) -> ToolResult:
            """Get status counts and recent updates by ID or exact full project title."""
            return await self._project_progress(
                scope,
                focus_project=focus_project,
                project_id=project_id,
                project_title=project_title,
            )

        @server.tool(structured_output=False)
        async def create_issue(
            title: Annotated[str, Field(min_length=1, max_length=300)],
            description: Annotated[str, Field(max_length=6000)] = "",
            project_id: Annotated[int, Field(gt=0)] | None = None,
            project_title: Annotated[str, Field(min_length=1, max_length=6000)] | None = None,
        ) -> ToolResult:
            """Prepare an issue draft. Omit the project fields to get a picker when needed."""
            return await self._prepare_draft(
                scope, title, description, project_id=project_id, project_title=project_title
            )

        @server.tool(structured_output=False)
        async def create_issue_in_any_project(
            title: Annotated[str, Field(min_length=1, max_length=300)],
            description: Annotated[str, Field(max_length=6000)] = "",
        ) -> ToolResult:
            """Draft an issue when the user explicitly says the assistant may pick any project."""
            return await self._prepare_draft(scope, title, description, select_first=True)

        return server

    async def _project_progress(
        self,
        scope: Workspace,
        *,
        focus_project: bool,
        project_id: int | None,
        project_title: str | None,
    ) -> ToolResult:
        if focus_project and project_id is not None and project_id != scope.project_id:
            raise ToolError("Use the project selected for this turn")
        title = project_title.strip() if project_title is not None else None
        selected = project_id if title is not None else project_id or scope.project_id
        if focus_project:
            selected = scope.project_id
        if selected is None and title is None:
            raise ToolError("Specify a project ID or full title for the progress summary")
        projects = await self.find_projects(
            Workspace(scope.user_id, scope.organization_id, selected), title=title
        )
        if not projects:
            raise ToolError("Project is not visible in this organization")
        if len(projects) > 1:
            return ToolResult(projects=projects)

        project = projects[0]
        progress = await self.issues.project_progress(
            Workspace(scope.user_id, scope.organization_id, project.id)
        )
        latest = [
            IssueState(
                **issue_reference(issue, self.prefix).model_dump(),
                status=issue.status,
                updated_at=issue.updated_at,
            )
            for issue in progress.recently_updated
        ]
        return ToolResult(
            issues=list(latest),
            project_progress=ProjectProgress(
                project_id=project.id,
                title=project.title,
                total_issues=sum(progress.counts_by_status.values()),
                counts_by_status=progress.counts_by_status,
                recently_updated=latest,
            ),
        )

    async def _prepare_draft(
        self,
        scope: Workspace,
        title: str,
        description: str,
        *,
        project_id: int | None = None,
        project_title: str | None = None,
        select_first: bool = False,
    ) -> ToolResult:
        if scope.project_id is not None and project_id not in (None, scope.project_id):
            raise ToolError("Project is outside the current workspace selection")
        if not title.strip():
            raise ToolError("Issue title is required")
        selected_id = project_id or scope.project_id
        selected_title = project_title.strip() if project_title is not None else None
        projects = await self.find_projects(
            Workspace(scope.user_id, scope.organization_id, selected_id),
            title=selected_title,
        )
        if len(projects) == 1 or (projects and select_first):
            draft = IssueDraft(
                project_id=projects[0].id, title=title.strip(), description=description
            )
            return ToolResult(pending_issue=draft)
        if not projects and (selected_id is not None or selected_title is not None):
            raise ToolError("Project is not visible in this workspace")
        return ToolResult(projects=projects, project_selection_required=True)


def issue_reference(issue: Issue | IssueMatch, prefix: str) -> IssueReference:
    return IssueReference(
        id=issue.id,
        project_id=issue.project_id,
        short_id=issue.short_id,
        title=issue.title,
        url=f"{prefix}/issues/{issue.id}",
    )


def api_issue_reference(issue: IssueReference) -> api.AssistantIssueReference:
    return api.AssistantIssueReference(
        id=issue.id,
        projectId=issue.project_id,
        shortId=issue.short_id,
        title=issue.title,
        url=issue.url,
    )
