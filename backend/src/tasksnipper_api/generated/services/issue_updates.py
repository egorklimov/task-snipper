"""Implement IssueUpdatesService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports IssueUpdates from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueUpdatesService


class IssueUpdates(IssueUpdatesService[object]):
    """Implement the issue_updates operations."""

    async def subscribe_to_issue_events(
        self,
        *,
        principal: object,
        organization_id: int,
    ) -> (
        models.OrganizationsOrganizationIdIssuesEventsGetResponse
        | HTTPResult[models.OrganizationsOrganizationIdIssuesEventsGetResponse]
        | Response
    ):
        """
        Handle GET /organizations/{organizationId}/issues/events.
        """
        raise NotImplementedError
