import asyncio
from collections.abc import Iterator

import pytest
from redis.asyncio import Redis
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import LogMessageWaitStrategy

from tasksnipper_api.features.ingestion.youtrack.circuit import PrimaryCircuit


@pytest.fixture(scope="module")
def circuit_redis_url() -> Iterator[str]:
    with (
        DockerContainer("redis:8-alpine")
        .with_exposed_ports(6379)
        .waiting_for(LogMessageWaitStrategy("Ready to accept connections"))
    ) as container:
        yield f"redis://{container.get_container_host_ip()}:{container.get_exposed_port(6379)}/0"


def test_replicas_share_threshold_and_allow_one_recovery_probe(circuit_redis_url: str) -> None:
    async def verify() -> None:
        async with (
            Redis.from_url(circuit_redis_url) as first_client,
            Redis.from_url(circuit_redis_url, decode_responses=True) as second_client,
        ):
            # Given two callers using the same circuit in Redis
            first = PrimaryCircuit(first_client, "primary:50051", 2, 0.1, 0.1)
            second = PrimaryCircuit(second_client, "primary:50051", 2, 0.1, 0.1)
            older, other = await asyncio.gather(first.acquire(), second.acquire())
            assert older is not None and other is not None

            # When each caller reports a failure
            assert not await first.complete(older, healthy=False)
            assert await second.complete(other, healthy=False)
            await first.complete(older, healthy=True)  # A late success cannot reopen traffic.
            # Then the circuit rejects calls from both replicas
            assert await first.acquire() is None
            assert await second.acquire() is None

            # When both callers try again after the circuit cooldown
            await asyncio.sleep(0.12)
            permits = await asyncio.gather(first.acquire(), second.acquire())
            probes = [permit for permit in permits if permit is not None]
            # Then only one caller receives a recovery probe
            assert len(probes) == 1
            assert probes[0][0] == "probe"
            assert await first.complete(probes[0], healthy=False)
            assert await second.acquire() is None

            # When the next recovery probe succeeds
            await asyncio.sleep(0.12)
            probe = await second.acquire()
            assert probe is not None and probe[0] == "probe"
            assert not await second.complete(probe, healthy=True)
            # Then both callers can use the primary again
            assert await first.acquire() == await second.acquire() == ("closed", probe[1])
            assert not await first.complete(older, healthy=False)

    asyncio.run(verify())
