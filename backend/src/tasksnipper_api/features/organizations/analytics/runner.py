from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from tasksnipper_api.features.organizations.analytics.repository import AnalyticsRepository
from tasksnipper_api.generated import models as api
from tasksnipper_api.observability.telemetry import REPORT_QUEUE_DELAY

type CalculateReport = Callable[
    [AsyncSession, int, api.OrganizationAnalyticsReportCreate],
    Awaitable[
        api.OrganizationAnalyticsProjectSummaryResult
        | api.OrganizationAnalyticsEmployeeActivityResult
    ],
]


async def execute_report(
    repository: AnalyticsRepository,
    report_id: int,
    report_type: api.OrganizationAnalyticsReportType,
    calculate: CalculateReport,
) -> None:
    async with repository.running_report(report_id, report_type) as claimed:
        if claimed is None:
            return
        session, report = claimed
        if not await repository.requester_can_run(session, report):
            report.status = "failed"
            report.failure_reason = "The requester no longer has administrator access."
            return

        delay = (datetime.now(UTC) - report.created_at).total_seconds()
        REPORT_QUEUE_DELAY.record(max(delay, 0), {"report.type": report_type.value})
        filters = api.OrganizationAnalyticsReportCreate.model_validate(report.filters)
        result = await calculate(session, report.organization_id, filters)
        await repository.save_result(
            session, report, result.model_dump(mode="json", by_alias=True, exclude_none=True)
        )
