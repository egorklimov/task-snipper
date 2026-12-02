"""Implement OrganizationAnalyticsService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports OrganizationAnalytics from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import OrganizationAnalyticsService


class OrganizationAnalytics(OrganizationAnalyticsService):
    """Implement the organization_analytics operations."""

    async def list_organization_analytics_reports(
        self,
        *,
        organization_id: int,
        page: int,
        page_size: int,
    ) -> (
        models.OrganizationAnalyticsReportPage
        | HTTPResult[models.OrganizationAnalyticsReportPage]
        | Response
    ):
        """
        Handle GET /organizations/{organizationId}/analytics/reports.
        """
        raise NotImplementedError

    async def create_organization_analytics_report(
        self,
        *,
        organization_id: int,
        idempotency_key: UUID | None,
        body: models.OrganizationAnalyticsReportCreate,
    ) -> (
        models.OrganizationAnalyticsReportAccepted
        | HTTPResult[models.OrganizationAnalyticsReportAccepted]
        | Response
    ):
        """
        Handle POST /organizations/{organizationId}/analytics/reports.
        """
        raise NotImplementedError

    async def get_organization_analytics_report(
        self,
        *,
        organization_id: int,
        report_id: int,
    ) -> (
        models.OrganizationAnalyticsReport
        | HTTPResult[models.OrganizationAnalyticsReport]
        | Response
    ):
        """
        Handle GET /organizations/{organizationId}/analytics/reports/{reportId}.
        """
        raise NotImplementedError
