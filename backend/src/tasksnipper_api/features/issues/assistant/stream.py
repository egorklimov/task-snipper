import asyncio
import json
from collections.abc import AsyncGenerator
from time import monotonic

from tasksnipper_api.features.issues.assistant.sessions import (
    ACTIVE,
    SNAPSHOT_EVENT,
    AssistantSessions,
    event_ids,
)
from tasksnipper_api.tables.assistant import TurnRow


async def stream_turn(
    sessions: AssistantSessions, initial: TurnRow, after: int
) -> AsyncGenerator[str]:
    row = initial
    last_sent = monotonic()
    yield ": connected\n\n"
    while True:
        if after < row.replay_floor or after > row.last_event_id:
            yield _frame(SNAPSHOT_EVENT, event_ids(row))
            return
        events = await sessions.events(row, after)
        if events and events[0].sequence != after + 1:
            yield _frame(SNAPSHOT_EVENT, event_ids(row))
            return
        for event in events:
            yield _frame(event.name, event.data, event.sequence)
            after = event.sequence
            last_sent = monotonic()
            if event.name == SNAPSHOT_EVENT:
                return
        if row.status not in ACTIVE:
            return

        if monotonic() - last_sent >= 15:
            yield ": keep-alive\n\n"
            last_sent = monotonic()
        await asyncio.sleep(0.25)
        try:
            row = await sessions.turn(row.session_id, row.turn_id)
        except LookupError:
            return


def _frame(name: str, data: dict[str, object], event_id: int | None = None) -> str:
    sequence = f"id: {event_id}\n" if event_id is not None else ""
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"{sequence}event: {name}\ndata: {payload}\n\n"
