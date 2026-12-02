"""Implement IssueLinksService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports IssueLinks from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueLinksService


class IssueLinks(IssueLinksService):
    """Implement the issue_links operations."""

    async def link_issues(
        self,
        *,
        issue_id: int,
        body: models.IssuesIssueIdLinksPostRequest,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle POST /issues/{issueId}/links.
        """
        raise NotImplementedError
