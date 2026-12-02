"""Implement IssueCommentsService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports IssueComments from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueCommentsService


class IssueComments(IssueCommentsService):
    """Implement the issue_comments operations."""

    async def list_issue_comments(
        self,
        *,
        issue_id: int,
    ) -> (
        models.IssuesIssueIdCommentsGetResponse
        | HTTPResult[models.IssuesIssueIdCommentsGetResponse]
        | Response
    ):
        """
        Handle GET /issues/{issueId}/comments.
        """
        raise NotImplementedError

    async def add_issue_comment(
        self,
        *,
        issue_id: int,
        body: models.CommentCreate,
    ) -> models.Comment | HTTPResult[models.Comment] | Response:
        """
        Handle POST /issues/{issueId}/comments.
        """
        raise NotImplementedError

    async def get_issue_comment(
        self,
        *,
        issue_id: int,
        comment_id: int,
    ) -> models.Comment | HTTPResult[models.Comment] | Response:
        """
        Handle GET /issues/{issueId}/comments/{commentId}.
        """
        raise NotImplementedError

    async def update_issue_comment(
        self,
        *,
        issue_id: int,
        comment_id: int,
        body: models.CommentUpdate,
    ) -> models.Comment | HTTPResult[models.Comment] | Response:
        """
        Handle PATCH /issues/{issueId}/comments/{commentId}.
        """
        raise NotImplementedError

    async def delete_issue_comment(
        self,
        *,
        issue_id: int,
        comment_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /issues/{issueId}/comments/{commentId}.
        """
        raise NotImplementedError
