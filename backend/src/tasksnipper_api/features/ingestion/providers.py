from contextlib import AsyncExitStack
from dataclasses import dataclass

import httpx
from redis.asyncio import Redis

from tasksnipper_api.features.ingestion.jira.client import JiraClient
from tasksnipper_api.features.ingestion.limiter import ProviderLimiter
from tasksnipper_api.features.ingestion.source import Tracker
from tasksnipper_api.features.ingestion.youtrack.circuit import PrimaryCircuit
from tasksnipper_api.features.ingestion.youtrack.client import YouTrackClient
from tasksnipper_api.features.ingestion.youtrack.failover import YouTrackRouting
from tasksnipper_api.generated.models import IngestionProvider
from tasksnipper_api.settings import IngestionSettings


@dataclass
class Providers:
    jira: JiraClient
    youtrack: YouTrackClient

    @classmethod
    def create(cls, redis: Redis, settings: IngestionSettings) -> Providers:
        http = httpx.AsyncClient(base_url=settings.jira_url, timeout=settings.request_timeout)
        circuit = (
            PrimaryCircuit(
                redis,
                settings.youtrack_address,
                settings.youtrack_failure_threshold,
                settings.youtrack_circuit_cooldown,
                settings.request_timeout,
            )
            if settings.youtrack_fallback_address is not None
            else None
        )
        return cls(
            JiraClient(
                http,
                ProviderLimiter(redis, "jira", settings.account, settings.requests_per_second),
                settings.account,
            ),
            YouTrackClient(
                YouTrackRouting(
                    settings,
                    ProviderLimiter(
                        redis, "youtrack", settings.account, settings.requests_per_second
                    ),
                    circuit,
                ),
                settings.account,
                settings.request_timeout,
            ),
        )

    def get(self, provider: IngestionProvider) -> Tracker:
        return self.jira if provider == IngestionProvider.jira else self.youtrack

    async def close(self) -> None:
        async with AsyncExitStack() as stack:
            stack.push_async_callback(self.jira.client.aclose)
            stack.push_async_callback(self.youtrack.close)
