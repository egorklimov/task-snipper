import logging

from dramatiq import actor
from dramatiq.middleware import AsyncIO, CurrentMessage
from opentelemetry.trace import SpanKind

from tasksnipper_api.database import create_database_engine
from tasksnipper_api.features.organizations.analytics.broker import (
    REPORT_FAILED_ACTOR,
    REPORT_QUEUE,
    open_broker,
)
from tasksnipper_api.features.organizations.analytics.repository import AnalyticsRepository
from tasksnipper_api.features.organizations.analytics.runner import CalculateReport, execute_report
from tasksnipper_api.generated.models import OrganizationAnalyticsReportType
from tasksnipper_api.observability.logging import configure_logging
from tasksnipper_api.observability.telemetry import REPORT_DURATION, observe, trace_context
from tasksnipper_api.settings import Settings

logger = logging.getLogger(__name__)
configure_logging()
settings = Settings.load()
broker, _ = open_broker(settings)
broker.add_middleware(AsyncIO())
broker.add_middleware(CurrentMessage())
engine = create_database_engine(
    settings.get_db_url(),
    settings.analytics_db,
    statement_timeout_ms=settings.analytics_statement_timeout_ms,
)
repository = AnalyticsRepository(engine)


async def run_report(
    report_id: int,
    report_type: OrganizationAnalyticsReportType,
    calculate: CalculateReport,
    carrier: dict[str, str] | None,
) -> None:
    message = CurrentMessage.get_current_message()
    retries = message.options.get("retries", 0) if message is not None else 0
    fields = {
        "tasksnipper.analytics.report.id": report_id,
        "messaging.destination.name": REPORT_QUEUE,
        "messaging.operation.type": "process",
        "tasksnipper.messaging.retry": retries,
    }
    with observe(
        "analytics process",
        REPORT_DURATION,
        dimensions={"report.type": report_type.value, "attempt": "retry" if retries else "initial"},
        context=trace_context(carrier or {}),
        attributes=fields,
        kind=SpanKind.CONSUMER,
    ):
        await execute_report(repository, report_id, report_type, calculate)
        logger.info(
            "Analytics report delivery processed", extra={**fields, "event": "analytics.process"}
        )


@actor(broker=broker, queue_name=REPORT_QUEUE, actor_name=REPORT_FAILED_ACTOR)
async def record_report_failure(message: dict[str, list[int]], _retries: object) -> None:
    await repository.fail(message["args"][0])
