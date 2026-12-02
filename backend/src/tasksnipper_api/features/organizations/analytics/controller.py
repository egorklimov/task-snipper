"""HTTP handlers for organization analytics."""

from __future__ import annotations

from typing import override
from uuid import UUID

from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from tasksnipper_api.event_stream import EventStream
from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.organizations.analytics.events import ReportReadyEvent
from tasksnipper_api.features.organizations.analytics.repository import ReportKeyConflict
from tasksnipper_api.features.organizations.analytics.service import AnalyticsService
from tasksnipper_api.generated import models as api_models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import OrganizationAnalyticsService


class OrganizationAnalyticsController(OrganizationAnalyticsService[AuthenticatedSession | None]):
    def __init__(
        self,
        service: AnalyticsService,
        updates: EventStream[ReportReadyEvent],
        prefix: str,
        authorization: Authorization,
    ) -> None:
        self.authorization = authorization
        self.updates = updates
        self.service = service
        self.prefix = prefix

    @override
    async def list_organization_analytics_reports(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        page: int,
        page_size: int,
    ) -> api_models.OrganizationAnalyticsReportPage:
        await self.authorization.organization(principal, organization_id, admin=True)
        try:
            return await self.service.list(organization_id, page=page, page_size=page_size)
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

    @override
    async def create_organization_analytics_report(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        idempotency_key: UUID | None,
        body: api_models.OrganizationAnalyticsReportCreate,
    ) -> HTTPResult[api_models.OrganizationAnalyticsReportAccepted]:
        await self.authorization.organization(principal, organization_id, admin=True)
        try:
            accepted = await self.service.create(
                organization_id,
                body,
                idempotency_key,
                account_id=principal.account_id if principal else None,
            )
        except ReportKeyConflict as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        location = (
            f"{self.prefix}/organizations/{organization_id}/analytics/reports/{accepted.report_id}"
        )
        return HTTPResult(status_code=202, body=accepted, headers={"Location": location})

    @override
    async def get_organization_analytics_report(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        report_id: int,
    ) -> api_models.OrganizationAnalyticsReport:
        await self.authorization.organization(principal, organization_id, admin=True)
        try:
            return await self.service.get(organization_id, report_id)
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

    @override
    async def subscribe_to_analytics_events(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
    ) -> StreamingResponse:
        async def check() -> object:
            return await self.authorization.organization(principal, organization_id, admin=True)

        await check()
        try:
            await self.service.require_organization(organization_id)
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        return StreamingResponse(
            self.authorization.stream(self.updates.subscribe(organization_id), principal, check),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
