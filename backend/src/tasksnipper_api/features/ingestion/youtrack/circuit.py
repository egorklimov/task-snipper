import logging
from hashlib import sha256
from math import ceil
from typing import cast
from uuid import uuid4

from redis.asyncio import Redis

logger = logging.getLogger(__name__)

# A new generation fences off responses from RPCs issued before a state transition.
_ACQUIRE = """
local state = redis.call('HMGET', KEYS[1], 'mode', 'generation', 'until')
if not state[1] then
    redis.call('HSET', KEYS[1], 'mode', 'closed', 'generation', ARGV[1])
    return {'closed', ARGV[1]}
end
if state[1] == 'closed' then return {'closed', state[2]} end
local now = redis.call('TIME')
local ms = now[1] * 1000 + math.floor(now[2] / 1000)
if tonumber(state[3]) > ms then return {} end

redis.call('HSET', KEYS[1], 'mode', 'probe', 'generation', ARGV[1], 'until', ms + ARGV[2])
return {'probe', ARGV[1]}
"""

_COMPLETE = """
local state = redis.call('HMGET', KEYS[1], 'mode', 'generation')
if state[1] ~= ARGV[1] or state[2] ~= ARGV[2] then
    return state[1] == 'closed' and 0 or 1
end
if ARGV[3] == 'ok' then
    redis.call('HDEL', KEYS[1], 'failures', 'until')
    redis.call('HSET', KEYS[1], 'mode', 'closed')
    return state[1] == 'probe' and 3 or 0
end
if state[1] == 'closed' and redis.call('HINCRBY', KEYS[1], 'failures', 1) < tonumber(ARGV[4]) then
    return 0
end

local now = redis.call('TIME')
local ms = now[1] * 1000 + math.floor(now[2] / 1000)
redis.call('HSET', KEYS[1], 'mode', 'open', 'until', ms + ARGV[5])
return 2
"""

type Permit = tuple[str, str]


class PrimaryCircuit:
    def __init__(
        self, redis: Redis, address: str, threshold: int, cooldown: float, rpc_timeout: float
    ) -> None:
        self.redis = redis
        digest = sha256(address.encode()).hexdigest()
        self.key = f"ingestion:circuit:youtrack:{digest}"
        self.threshold = threshold
        self.cooldown_ms = ceil(cooldown * 1_000)
        self.probe_lease_ms = ceil((rpc_timeout + 1) * 1_000)

    async def acquire(self) -> Permit | None:
        result = cast(
            "list[str | bytes]",
            await self.redis.eval(_ACQUIRE, 1, self.key, uuid4().hex, self.probe_lease_ms),  # pyright: ignore[reportGeneralTypeIssues]
        )
        if not result:
            return None
        mode, generation = result
        return (
            mode.decode() if isinstance(mode, bytes) else mode,
            generation.decode() if isinstance(generation, bytes) else generation,
        )

    async def complete(self, permit: Permit, *, healthy: bool) -> bool:
        result = await self.redis.eval(  # pyright: ignore[reportGeneralTypeIssues]
            _COMPLETE,
            1,
            self.key,
            *permit,
            "ok" if healthy else "fail",
            self.threshold,
            self.cooldown_ms,
        )
        if result == 2:
            logger.warning("YouTrack primary circuit opened. Routing requests to fallback.")
        elif result == 3:
            logger.info("YouTrack primary passed its probe. Routing requests to primary.")
        return result in (1, 2)
