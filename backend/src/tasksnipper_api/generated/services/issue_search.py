"""Implement IssueSearchService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports IssueSearch from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueSearchService


class IssueSearch(IssueSearchService):
    """Implement the issue_search operations."""

    async def get_issue_index_status(
        self,
        *,
        organization_id: int,
    ) -> models.IssueIndexStatus | HTTPResult[models.IssueIndexStatus] | Response:
        """
        Handle GET /organizations/{organizationId}/search/indexing-status.
        """
        raise NotImplementedError
