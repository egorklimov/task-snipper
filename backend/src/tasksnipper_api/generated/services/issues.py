"""Implement IssuesService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Issues from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssuesService


class Issues(IssuesService):
    """Implement the issues operations."""

    async def list_issues(
        self,
        *,
        project_id: int,
        title: str | None,
        page: int,
        page_size: int,
    ) -> models.IssuePage | HTTPResult[models.IssuePage] | Response:
        """
        Handle GET /issues.
        """
        raise NotImplementedError

    async def create_issue(
        self,
        *,
        body: models.IssueCreate,
    ) -> models.Issue | HTTPResult[models.Issue] | Response:
        """
        Handle POST /issues.
        """
        raise NotImplementedError

    async def get_issue(
        self,
        *,
        issue_id: int,
    ) -> models.Issue | HTTPResult[models.Issue] | Response:
        """
        Handle GET /issues/{issueId}.
        """
        raise NotImplementedError

    async def update_issue(
        self,
        *,
        issue_id: int,
        body: models.IssueUpdate,
    ) -> models.Issue | HTTPResult[models.Issue] | Response:
        """
        Handle PATCH /issues/{issueId}.
        """
        raise NotImplementedError

    async def delete_issue(
        self,
        *,
        issue_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /issues/{issueId}.
        """
        raise NotImplementedError

    async def change_issue_status(
        self,
        *,
        issue_id: int,
        body: models.IssuesIssueIdStatusPatchRequest,
    ) -> models.Issue | HTTPResult[models.Issue] | Response:
        """
        Handle PATCH /issues/{issueId}/status.
        """
        raise NotImplementedError
