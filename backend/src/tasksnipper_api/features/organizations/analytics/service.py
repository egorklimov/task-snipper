import contextlib
from datetime import UTC
from uuid import UUID

from pydantic import ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from tasksnipper_api.features.organizations.analytics.repository import AnalyticsRepository
from tasksnipper_api.generated import models as api


class AnalyticsService:
    def __init__(
        self, repository: AnalyticsRepository, redis: Redis, cache_ttl_seconds: int
    ) -> None:
        self._repository = repository
        self._redis = redis
        self._cache_ttl_seconds = cache_ttl_seconds

    async def create(
        self,
        organization_id: int,
        body: api.OrganizationAnalyticsReportCreate,
        idempotency_key: UUID | None,
        *,
        account_id: int | None = None,
    ) -> api.OrganizationAnalyticsReportAccepted:
        report_type = api.OrganizationAnalyticsReportType(
            body.report_type or api.OrganizationAnalyticsReportType.project_summary
        )
        if body.created_from >= body.created_before:
            raise ValueError("createdFrom must precede createdBefore")
        if (
            body.project_ids
            and report_type == api.OrganizationAnalyticsReportType.employee_activity
        ):
            raise ValueError("employee_activity covers the entire organization")
        project_ids = sorted(item.root for item in body.project_ids or ())
        if len(set(project_ids)) != len(project_ids):
            raise ValueError("projectIds must be unique")
        filters = api.OrganizationAnalyticsReportCreate.model_validate(
            {
                "reportType": report_type,
                "createdFrom": body.created_from.astimezone(UTC),
                "createdBefore": body.created_before.astimezone(UTC),
                "projectIds": project_ids or None,
            }
        )
        report_id = await self._repository.create(
            organization_id, report_type, filters, idempotency_key, account_id=account_id
        )
        return api.OrganizationAnalyticsReportAccepted(reportId=report_id)

    async def list(
        self,
        organization_id: int,
        *,
        page: int,
        page_size: int,
    ) -> api.OrganizationAnalyticsReportPage:
        await self.require_organization(organization_id)
        items, has_next = await self._repository.list(
            organization_id, page=page, page_size=page_size
        )
        return api.OrganizationAnalyticsReportPage(
            items=list(items),
            page=page,
            pageSize=page_size,
            hasNext=has_next,
        )

    async def get(self, organization_id: int, report_id: int) -> api.OrganizationAnalyticsReport:
        await self.require_organization(organization_id)
        key = f"cache:analytics:report:v1:{organization_id}:{report_id}"
        try:
            cached = await self._redis.get(key)
            if cached is not None:
                return api.OrganizationAnalyticsReport.model_validate_json(cached)
        except RedisError, ValidationError:
            pass

        report = await self._repository.get(organization_id, report_id)
        if report is None:
            raise LookupError("Report not found in this organization")
        if report.status == api.Status.succeeded:
            with contextlib.suppress(RedisError):
                await self._redis.set(
                    key,
                    report.model_dump_json(by_alias=True, exclude_none=True),
                    ex=self._cache_ttl_seconds,
                )
        return report

    async def require_organization(self, organization_id: int) -> None:
        if not await self._repository.organization_exists(organization_id):
            raise LookupError("Organization not found")
