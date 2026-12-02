from datetime import datetime
from typing import Literal
from uuid import UUID

from tasksnipper_api.event_stream import OrganizationEvent

REPORT_EVENTS_CHANNEL = "organization_analytics_updates"


class ReportReadyEvent(OrganizationEvent):
    event_id: UUID
    event_type: Literal["organization.analytics.report.ready"] = (  # pyright: ignore[reportIncompatibleVariableOverride]
        "organization.analytics.report.ready"
    )
    occurred_at: datetime
    report_id: int
