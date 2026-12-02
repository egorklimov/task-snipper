"""HTTP handlers for issues."""

from __future__ import annotations

from typing import override

from fastapi import HTTPException

from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.issues.models import Issue, IssueCreate, IssueUpdate
from tasksnipper_api.features.issues.service import IssueService
from tasksnipper_api.generated import models as api_models
from tasksnipper_api.generated.server.services import IssuesService


class IssuesController(IssuesService[AuthenticatedSession | None]):
    """Implement the issues operations."""

    def __init__(self, service: IssueService, authorization: Authorization) -> None:
        self.authorization = authorization
        self.service = service

    @override
    async def list_issues(
        self,
        *,
        principal: AuthenticatedSession | None,
        project_id: int,
        title: str | None,
        page: int,
        page_size: int,
    ) -> api_models.IssuePage:
        workspace = await self.authorization.project(principal, project_id)
        items, has_next = await self.service.list_issues(
            project_id=project_id, title=title, page=page, page_size=page_size, workspace=workspace
        )
        return api_models.IssuePage(
            items=[_to_api_issue(item) for item in items],
            page=page,
            pageSize=page_size,
            hasNext=has_next,
        )

    @override
    async def create_issue(
        self,
        *,
        principal: AuthenticatedSession | None,
        body: api_models.IssueCreate,
    ) -> api_models.Issue:
        workspace = await self.authorization.project(principal, body.project_id)
        try:
            issue = await self.service.create_issue(
                IssueCreate(
                    project_id=body.project_id,
                    title=body.title,
                    description=body.description,
                    tags=tuple(tag.root for tag in body.tags or ()),
                ),
                workspace=workspace,
            )
        except PermissionError as error:
            raise HTTPException(404, "Project not found") from error
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        except LookupError as error:
            raise HTTPException(status_code=404, detail="Project not found") from error
        return _to_api_issue(issue)

    @override
    async def get_issue(
        self,
        *,
        principal: AuthenticatedSession | None,
        issue_id: int,
    ) -> api_models.Issue:
        workspace = await self.authorization.issue(principal, issue_id)
        try:
            return _to_api_issue(await self.service.get_issue(issue_id, workspace=workspace))
        except LookupError as error:
            raise HTTPException(status_code=404, detail="Issue not found") from error

    @override
    async def update_issue(
        self,
        *,
        principal: AuthenticatedSession | None,
        issue_id: int,
        body: api_models.IssueUpdate,
    ) -> api_models.Issue:
        await self.authorization.issue(principal, issue_id, write=True)
        tags = body.tags
        if body.title is None and body.description is None and tags is None:
            raise HTTPException(status_code=422, detail="At least one field is required")
        try:
            return _to_api_issue(
                await self.service.update_issue(
                    issue_id,
                    IssueUpdate(
                        title=body.title,
                        description=body.description,
                        tags=tuple(tag.root for tag in tags) if tags is not None else None,
                    ),
                )
            )
        except LookupError as error:
            raise HTTPException(status_code=404, detail="Issue not found") from error

    @override
    async def delete_issue(
        self,
        *,
        principal: AuthenticatedSession | None,
        issue_id: int,
    ) -> None:
        await self.authorization.issue(principal, issue_id, write=True)
        try:
            await self.service.delete_issue(issue_id)
        except LookupError as error:
            raise HTTPException(status_code=404, detail="Issue not found") from error

    @override
    async def change_issue_status(
        self,
        *,
        principal: AuthenticatedSession | None,
        issue_id: int,
        body: api_models.IssuesIssueIdStatusPatchRequest,
    ) -> api_models.Issue:
        await self.authorization.issue(principal, issue_id, write=True)
        try:
            return _to_api_issue(await self.service.change_status(issue_id, body.status))
        except LookupError as error:
            raise HTTPException(status_code=404, detail="Issue not found") from error


def _to_api_issue(issue: Issue) -> api_models.Issue:
    return api_models.Issue(
        id=issue.id,
        shortId=issue.short_id,
        projectId=issue.project_id,
        title=issue.title,
        description=issue.description,
        status=issue.status,
        tags=list(dict.fromkeys((*issue.manual_tags, *issue.automatic_tags))),
        manualTags=list(issue.manual_tags),
        automaticTags=list(issue.automatic_tags),
        createdAt=issue.created_at,
        updatedAt=issue.updated_at,
    )
