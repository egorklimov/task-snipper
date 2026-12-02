"""HTTP handlers for issue comments."""

from typing import override

from fastapi import HTTPException

from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.issues.comments.models import Comment, CommentCreate, CommentUpdate
from tasksnipper_api.features.issues.comments.service import CommentService
from tasksnipper_api.generated import models as api_models
from tasksnipper_api.generated.server.services import IssueCommentsService


class IssueCommentsController(IssueCommentsService[AuthenticatedSession | None]):
    def __init__(self, service: CommentService, authorization: Authorization) -> None:
        self.authorization = authorization
        self.service = service

    @override
    async def list_issue_comments(
        self, *, principal: AuthenticatedSession | None, issue_id: int
    ) -> api_models.IssuesIssueIdCommentsGetResponse:
        await self.authorization.issue(principal, issue_id)
        try:
            comments = await self.service.list_comments(issue_id)
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        return api_models.IssuesIssueIdCommentsGetResponse(
            root=[_to_api_comment(comment) for comment in comments]
        )

    @override
    async def add_issue_comment(
        self,
        *,
        principal: AuthenticatedSession | None,
        issue_id: int,
        body: api_models.CommentCreate,
    ) -> api_models.Comment:
        workspace = await self.authorization.issue(principal, issue_id, write=True)
        try:
            comment = await self.service.add_comment(
                CommentCreate(
                    issue_id=issue_id,
                    body=body.body,
                    author_id=workspace.user_id if workspace else None,
                )
            )
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        return _to_api_comment(comment)

    @override
    async def get_issue_comment(
        self, *, principal: AuthenticatedSession | None, issue_id: int, comment_id: int
    ) -> api_models.Comment:
        await self.authorization.issue(principal, issue_id)
        try:
            comment = await self.service.get_comment(issue_id, comment_id)
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        return _to_api_comment(comment)

    @override
    async def update_issue_comment(
        self,
        *,
        principal: AuthenticatedSession | None,
        issue_id: int,
        comment_id: int,
        body: api_models.CommentUpdate,
    ) -> api_models.Comment:
        await self._require_comment_editor(principal, issue_id, comment_id)
        try:
            comment = await self.service.update_comment(
                issue_id, comment_id, CommentUpdate(body=body.body)
            )
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        return _to_api_comment(comment)

    @override
    async def delete_issue_comment(
        self, *, principal: AuthenticatedSession | None, issue_id: int, comment_id: int
    ) -> None:
        await self._require_comment_editor(principal, issue_id, comment_id)
        try:
            await self.service.delete_comment(issue_id, comment_id)
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

    async def _require_comment_editor(
        self, principal: AuthenticatedSession | None, issue_id: int, comment_id: int
    ) -> None:
        workspace = await self.authorization.issue(principal, issue_id, write=True)
        if workspace is None:
            return
        try:
            comment = await self.service.get_comment(issue_id, comment_id)
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        if comment.author_id != workspace.user_id:
            await self.authorization.organization(principal, workspace.organization_id, admin=True)


def _to_api_comment(comment: Comment) -> api_models.Comment:
    return api_models.Comment(
        id=comment.id,
        issueId=comment.issue_id,
        authorId=comment.author_id,
        body=comment.body,
        createdAt=comment.created_at,
        updatedAt=comment.updated_at,
    )
