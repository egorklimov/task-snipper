import asyncio
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import UUID

from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic.alias_generators import to_camel
from sqlalchemy.ext.asyncio import AsyncEngine

logger = logging.getLogger(__name__)


class StreamEvent(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True, frozen=True)

    event_type: str


class OrganizationEvent(StreamEvent):
    organization_id: int


class EventStream[T: StreamEvent]:
    """Load announced outbox events for the SSE connections on this API process."""

    def __init__(
        self, engine: AsyncEngine, channel: str, event_model: type[T], scope: Callable[[T], int]
    ) -> None:
        self._engine = engine
        self._channel = channel
        self._event_model = event_model
        self._scope = scope
        self._connected = asyncio.Event()
        self._subscribers: dict[int, set[asyncio.Queue[T | None]]] = {}

    async def listen(self) -> None:
        while True:
            try:
                await self._listen_until_disconnected()
            except Exception:
                logger.exception("Event listener for %s failed. Reconnecting.", self._channel)
            await asyncio.sleep(1)

    async def _listen_until_disconnected(self) -> None:
        async with self._engine.connect() as connection:
            driver = (await connection.get_raw_connection()).driver_connection
            if driver is None:
                raise RuntimeError("Event listener needs a PostgreSQL driver connection")
            pending: asyncio.Queue[UUID | None] = asyncio.Queue(maxsize=256)

            def on_disconnect(_: object) -> None:
                _end_stream(pending)

            def on_notification(_: object, _pid: int, _channel: str, payload: str) -> None:
                try:
                    event_id = UUID(payload)
                except ValueError:
                    logger.warning("Ignoring an invalid event ID")
                    return
                if pending.full():
                    _end_stream(pending)
                else:
                    pending.put_nowait(event_id)

            driver.add_termination_listener(on_disconnect)
            try:
                await driver.add_listener(self._channel, on_notification)
                self._connected.set()
                while (event_id := await pending.get()) is not None:
                    payload = await driver.fetchval(
                        "SELECT payload::text FROM outbox_events WHERE event_id = $1",
                        event_id,
                    )
                    if payload is not None:
                        self._broadcast(payload)
            finally:
                self._connected.clear()
                self._close_subscribers()
                driver.remove_termination_listener(on_disconnect)
                if driver.is_closed():
                    await connection.invalidate()
                else:
                    await driver.remove_listener(self._channel, on_notification)

    @asynccontextmanager
    async def _subscribe(self, scope_id: int) -> AsyncGenerator[asyncio.Queue[T | None]]:
        await self._connected.wait()
        queue: asyncio.Queue[T | None] = asyncio.Queue(maxsize=64)
        subscribers = self._subscribers.setdefault(scope_id, set())
        subscribers.add(queue)
        try:
            yield queue
        finally:
            subscribers.discard(queue)
            if not subscribers and self._subscribers.get(scope_id) is subscribers:
                del self._subscribers[scope_id]

    async def subscribe(
        self,
        scope_id: int,
        *,
        allows: Callable[[T], Awaitable[bool]] | None = None,
    ) -> AsyncGenerator[str]:
        async with self._subscribe(scope_id) as queue:
            yield "event: ready\ndata: {}\n\n"
            while True:
                try:
                    async with asyncio.timeout(15):
                        event = await queue.get()
                except TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                if event is None:
                    return
                if allows is not None and not await allows(event):
                    continue
                yield f"event: {event.event_type}\ndata: {event.model_dump_json(by_alias=True)}\n\n"

    def _broadcast(self, payload: str) -> None:
        try:
            event = self._event_model.model_validate_json(payload)
        except ValidationError:
            logger.warning("Ignoring malformed event in the outbox")
            return

        subscribers = self._subscribers.get(self._scope(event))
        if subscribers is None:
            return
        for queue in tuple(subscribers):
            if queue.full():
                subscribers.discard(queue)
                _end_stream(queue)
            else:
                queue.put_nowait(event)

    def _close_subscribers(self) -> None:
        for subscribers in self._subscribers.values():
            for queue in subscribers:
                _end_stream(queue)
            subscribers.clear()


def _end_stream[T](queue: asyncio.Queue[T | None]) -> None:
    while not queue.empty():
        queue.get_nowait()
    queue.put_nowait(None)
