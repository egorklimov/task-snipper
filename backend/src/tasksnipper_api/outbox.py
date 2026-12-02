from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_RECORD_EVENT = text("""
    WITH recorded AS (
        INSERT INTO outbox_events (event_id, event_type, occurred_at, payload)
        VALUES (:event_id, :event_type, :occurred_at, CAST(:payload AS jsonb))
        RETURNING event_id
    )
    SELECT pg_notify(:channel, CAST(event_id AS text)) FROM recorded
""")


async def record_event(
    session: AsyncSession,
    *,
    event_id: UUID,
    event_type: str,
    occurred_at: datetime,
    payload: str,
    channel: str,
) -> None:
    await session.execute(
        _RECORD_EVENT,
        {
            "event_id": event_id,
            "event_type": event_type,
            "occurred_at": occurred_at,
            "payload": payload,
            "channel": channel,
        },
    )
