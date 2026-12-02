import asyncio
import logging

from dramatiq import Message
from dramatiq.brokers.redis import RedisBroker
from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from tasksnipper_api.features.organizations.analytics.repository import AnalyticsRepository
from tasksnipper_api.settings import Settings

logger = logging.getLogger(__name__)
REPORT_QUEUE = "analytics"
REPORT_FAILED_ACTOR = "analytics.report_failed"


def open_broker(settings: Settings) -> tuple[RedisBroker, Redis]:
    config = settings.redis_broker
    client = Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        settings.redis_url.get_secret_value(),
        max_connections=config.max_connections,
        socket_connect_timeout=config.socket_connect_timeout,
        socket_timeout=config.socket_timeout,
        retry=Retry(NoBackoff(), config.retry_attempts),
    )
    return RedisBroker(client=client, namespace=config.namespace), client


def actor_name(report_type: str) -> str:
    return f"analytics.{report_type}"


class ReportDispatcher:
    def __init__(self, repository: AnalyticsRepository, settings: Settings) -> None:
        self._repository = repository
        self._broker, self._redis = open_broker(settings)

    async def run(self) -> None:
        while True:
            try:
                if await self._repository.dispatch_next(self._publish):
                    continue
            except Exception:
                logger.exception("Analytics report dispatch failed. Retrying.")
            await asyncio.sleep(0.5)

    async def close(self) -> None:
        await asyncio.to_thread(self._redis.close)

    async def _publish(self, report_type: str, report_id: int, carrier: dict[str, str]) -> None:
        message = Message[None](
            queue_name=REPORT_QUEUE,
            actor_name=actor_name(report_type),
            args=(report_id,),
            kwargs={"carrier": carrier},
            options={},
        )
        await asyncio.to_thread(self._enqueue, message)

    def _enqueue(self, message: Message[None]) -> None:
        self._broker.enqueue(message)  # pyright: ignore[reportUnknownMemberType]
