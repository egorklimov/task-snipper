import json
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tasksnipper_api.features.issues.updates.models import (
    ISSUE_EVENTS_CHANNEL,
    IssueEvent,
    IssueEventType,
)
from tasksnipper_api.outbox import record_event
from tasksnipper_api.tables.issues import IssueRow


async def issue_audience(session: AsyncSession, issue_id: int) -> list[int]:
    rows = await session.scalars(
        text("SELECT user_id FROM issue_access_policies WHERE issue_id = :issue"),
        {"issue": issue_id},
    )
    return [int(user_id) for user_id in rows]


async def record_issue_event(
    session: AsyncSession,
    row: IssueRow,
    event_type: IssueEventType,
    *,
    audience: list[int] | None = None,
) -> None:
    event = IssueEvent(
        event_id=uuid4(),
        event_type=event_type,
        occurred_at=datetime.now(UTC),
        organization_id=row.organization_id,
        project_id=row.project_id,
        issue_id=row.id,
    )
    payload = event.model_dump(mode="json", by_alias=True)
    payload["audience"] = (
        audience if audience is not None else await issue_audience(session, row.id)
    )
    await record_event(
        session,
        event_id=event.event_id,
        event_type=event.event_type,
        occurred_at=event.occurred_at,
        payload=json.dumps(payload),
        channel=ISSUE_EVENTS_CHANNEL,
    )
