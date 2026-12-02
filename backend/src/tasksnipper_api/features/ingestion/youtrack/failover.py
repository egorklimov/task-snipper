import asyncio
from collections.abc import Awaitable, Callable
from random import uniform

from tasksnipper_api.features.ingestion.limiter import ProviderLimiter, ProviderQuotaExceeded
from tasksnipper_api.features.ingestion.source import (
    InvalidPageToken,
    SourceMissing,
    SourceUnavailable,
)
from tasksnipper_api.features.ingestion.youtrack.circuit import PrimaryCircuit
from tasksnipper_api.settings import IngestionSettings


class YouTrackUnavailable(SourceUnavailable):
    """The endpoint failed to complete an RPC due to a transient outage."""


class PrimaryUnavailable(YouTrackUnavailable):
    def __init__(self, *, circuit_open: bool) -> None:
        super().__init__("YouTrack primary is temporarily unavailable")
        self.circuit_open = circuit_open


class YouTrackRouting:
    def __init__(
        self, settings: IngestionSettings, limiter: ProviderLimiter, circuit: PrimaryCircuit | None
    ) -> None:
        self.settings = settings
        self.limiter = limiter
        self.circuit = circuit

    async def request[T](self, send: Callable[[str], Awaitable[T]]) -> T:
        async def route() -> T:
            if self.circuit is None:
                return await send(self.settings.youtrack_address)
            permit = await self.circuit.acquire()
            if permit is None:
                return await fallback()
            try:
                result = await send(self.settings.youtrack_address)
            except YouTrackUnavailable as error:
                opened = await self.circuit.complete(permit, healthy=False)
                raise PrimaryUnavailable(circuit_open=opened) from error
            except InvalidPageToken, SourceMissing, ProviderQuotaExceeded, SourceUnavailable:
                await self.circuit.complete(permit, healthy=True)
                raise
            await self.circuit.complete(permit, healthy=True)
            return result

        async def fallback() -> T:
            address = self.settings.youtrack_fallback_address
            if address is None:
                raise SourceUnavailable("YouTrack has no fallback")
            try:
                return await send(address)
            except YouTrackUnavailable as error:
                raise SourceUnavailable("YouTrack fallback is temporarily unavailable") from error

        delay = min(self.settings.youtrack_retry_base_delay, self.settings.youtrack_retry_max_delay)
        for attempt in range(self.settings.youtrack_max_attempts):
            try:
                return await self.limiter.request(route)
            except YouTrackUnavailable as error:
                if isinstance(error, PrimaryUnavailable) and error.circuit_open:
                    # Failover also uses the shared quota.
                    return await self.limiter.request(fallback)
                if attempt + 1 == self.settings.youtrack_max_attempts:
                    raise
                await asyncio.sleep(uniform(delay / 2, delay))
                delay = min(delay * 2, self.settings.youtrack_retry_max_delay)
        raise AssertionError("YouTrack attempts must be positive")
