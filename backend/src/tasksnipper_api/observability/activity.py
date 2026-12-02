import asyncio
import logging

from opentelemetry.metrics import get_meter_provider
from opentelemetry.sdk.metrics import MeterProvider
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from tasksnipper_api.observability.telemetry import EVENT_LOOP_LAG, meter

logger = logging.getLogger(__name__)

_ACTIVE_USERS = text("""
    SELECT count(DISTINCT t.user_id) FILTER (WHERE t.created_at >= now() - interval '24 hours'),
           count(DISTINCT t.user_id) FILTER (WHERE t.created_at >= now() - interval '168 hours'),
           count(DISTINCT t.user_id)
    FROM assistant_turns t
    JOIN users u ON u.id = t.user_id AND u.organization_id = t.organization_id
    WHERE t.created_at >= now() - interval '720 hours' AND u.account_type = 'person'
""")
_active_users = meter.create_gauge(
    "tasksnipper.assistant.active_users",
    unit="{user}",
    description="Distinct people with an accepted assistant turn in the rolling window",
)


def enabled() -> bool:
    return isinstance(get_meter_provider(), MeterProvider)


async def active_users(engine: AsyncEngine) -> None:
    while True:
        try:
            async with engine.connect() as connection:
                counts = (await connection.execute(_ACTIVE_USERS)).one()
            for window, count in zip(("1d", "7d", "30d"), counts, strict=True):
                _active_users.set(count, {"window": window})
        except SQLAlchemyError as error:
            logger.warning(
                "Could not collect assistant active users",
                extra={"event": "assistant.active_users.error", "error.type": type(error).__name__},
            )
        await asyncio.sleep(60)


async def event_loop_lag() -> None:
    loop = asyncio.get_running_loop()
    while True:
        due = loop.time() + 1
        await asyncio.sleep(1)
        EVENT_LOOP_LAG.record(max(0, loop.time() - due))
