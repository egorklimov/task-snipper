from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from tasksnipper_api.event_stream import OrganizationEvent

ISSUE_EVENTS_CHANNEL = "issue_updates"

type IssueEventType = Literal["issue.created", "issue.updated", "issue.deleted"]


class IssueEvent(OrganizationEvent):
    event_id: UUID
    event_type: IssueEventType  # pyright: ignore[reportIncompatibleVariableOverride]
    occurred_at: datetime
    project_id: int
    issue_id: int
    audience: list[int] | None = Field(default=None, exclude=True)
