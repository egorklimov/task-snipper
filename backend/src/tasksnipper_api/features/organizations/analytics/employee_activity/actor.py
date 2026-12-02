from dramatiq import actor

from tasksnipper_api.features.organizations.analytics.broker import (
    REPORT_FAILED_ACTOR,
    REPORT_QUEUE,
    actor_name,
)
from tasksnipper_api.features.organizations.analytics.employee_activity.query import calculate
from tasksnipper_api.features.organizations.analytics.worker import broker, run_report
from tasksnipper_api.generated.models import OrganizationAnalyticsReportType

REPORT_TYPE = OrganizationAnalyticsReportType.employee_activity


@actor(
    broker=broker,
    queue_name=REPORT_QUEUE,
    actor_name=actor_name(REPORT_TYPE),
    max_retries=3,
    min_backoff=1_000,
    on_retry_exhausted=REPORT_FAILED_ACTOR,
)
async def build_employee_activity(report_id: int, carrier: dict[str, str] | None = None) -> None:
    await run_report(report_id, REPORT_TYPE, calculate, carrier)
