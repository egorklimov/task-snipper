import asyncio
from collections.abc import Awaitable, Callable
from hashlib import sha256
from math import ceil
from time import monotonic
from typing import cast

from opentelemetry.trace import SpanKind
from redis.asyncio import Redis

from tasksnipper_api.features.ingestion.source import SourceUnavailable
from tasksnipper_api.observability.telemetry import (
    PROVIDER_DURATION,
    RATE_LIMIT_DECISIONS,
    RATE_LIMIT_WAIT,
    observe,
)

# Check and set the TTL atomically to space requests across replicas.
_ACQUIRE_OR_WAIT = """
local ttl = redis.call('PTTL', KEYS[1])
if ttl >= 0 then return math.max(ttl, 1) end
redis.call('SET', KEYS[1], '1', 'PX', ARGV[1])
return 0
"""
_COOLDOWN = """
local ttl = redis.call('PTTL', KEYS[1])
if tonumber(ARGV[1]) > ttl then
    redis.call('SET', KEYS[1], '1', 'PX', ARGV[1])
end
return 0
"""


class ProviderQuotaExceeded(RuntimeError):
    def __init__(self, delay_ms: int) -> None:
        super().__init__("Tracker rate limit exceeded")
        self.delay_ms = delay_ms


class ProviderLimiter:
    def __init__(self, redis: Redis, provider: str, account: str, rate: int) -> None:
        self.redis = redis
        self.labels = {"provider": provider}
        digest = sha256(account.encode()).hexdigest()
        self.key = f"ingestion:limit:{provider}:{digest}"
        self.interval_ms = ceil(1000 / rate)

    async def request[T](self, send: Callable[[], Awaitable[T]]) -> T:
        await self._acquire()
        try:
            return await self._send(send)
        except ProviderQuotaExceeded as error:
            await self._cooldown(error.delay_ms)

        await self._acquire()
        try:
            return await self._send(send)
        except ProviderQuotaExceeded as error:
            await self._cooldown(error.delay_ms)
            raise SourceUnavailable("Tracker rate limit exceeded") from error

    async def _acquire(self) -> None:
        started = monotonic()
        waited = False
        decision = "allowed"
        try:
            while delay := await self._eval(_ACQUIRE_OR_WAIT, self.interval_ms):
                waited = True
                await asyncio.sleep(delay / 1000)
        except asyncio.CancelledError:
            decision = "cancelled"
            raise
        except Exception:
            decision = "error"
            raise
        finally:
            RATE_LIMIT_DECISIONS.add(1, {**self.labels, "decision": decision})
            if waited:
                RATE_LIMIT_WAIT.record(monotonic() - started, self.labels)

    async def _send[T](self, send: Callable[[], Awaitable[T]]) -> T:
        with observe(
            "tracker.request",
            PROVIDER_DURATION,
            dimensions=self.labels,
            kind=SpanKind.CLIENT,
            attributes=self.labels,
        ):
            return await send()

    async def _cooldown(self, delay_ms: int) -> None:
        RATE_LIMIT_DECISIONS.add(1, {**self.labels, "decision": "upstream_throttled"})
        await self._eval(_COOLDOWN, max(self.interval_ms, delay_ms))

    async def _eval(self, script: str, duration: int) -> int:
        # Redis types EVAL for both synchronous and asynchronous clients.
        return cast("int", await self.redis.eval(script, 1, self.key, duration))  # pyright: ignore[reportGeneralTypeIssues]
