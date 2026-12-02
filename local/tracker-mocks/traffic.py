import asyncio
from collections import defaultdict, deque
from random import random
from time import monotonic
from typing import Literal

from pydantic import BaseModel, Field


class MockSettings(BaseModel):
    requests_per_window: int = Field(default=30, ge=0, le=10_000)
    window_ms: int = Field(default=1_000, ge=1, le=120_000)
    latency_ms: int = Field(default=0, ge=0, le=60_000)
    fail_next: int = Field(default=0, ge=0, le=1_000)
    failure_probability: float = Field(default=0, ge=0, le=1)
    failure_operation: Literal[
        "",
        "list_organizations",
        "list_users",
        "get_user",
        "list_projects",
        "list_issues",
    ] = ""


class QuotaExceeded(Exception):
    def __init__(self, retry_after: float) -> None:
        self.retry_after = retry_after


class TemporaryFailure(Exception):
    pass


class Traffic:
    def __init__(self) -> None:
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        self.configure(MockSettings())

    @property
    def config(self) -> MockSettings:
        return self._config.model_copy(update={"fail_next": self._failures_remaining})

    def configure(self, config: MockSettings) -> MockSettings:
        self._config = config
        self._failures_remaining = config.fail_next
        self._requests.clear()
        return self.config

    async def admit(self, account: str, operation: str) -> None:
        if limit := self._config.requests_per_window:
            window = self._config.window_ms / 1_000
            now = monotonic()
            requests = self._requests[account]
            while requests and requests[0] <= now - window:
                requests.popleft()
            if len(requests) >= limit:
                raise QuotaExceeded(requests[0] + window - now)
            requests.append(now)

        if self._config.failure_operation in ("", operation):
            if self._failures_remaining:
                self._failures_remaining -= 1
                raise TemporaryFailure("Injected temporary upstream failure")
            if self._config.failure_probability and random() < self._config.failure_probability:
                raise TemporaryFailure("Injected probabilistic upstream failure")

        if self._config.latency_ms:
            await asyncio.sleep(self._config.latency_ms / 1_000)
