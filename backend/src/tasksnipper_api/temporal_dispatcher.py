import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import timedelta

from temporalio.client import Client
from temporalio.common import WorkflowIDReusePolicy
from temporalio.exceptions import WorkflowAlreadyStartedError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TemporalJob:
    id: int
    workflow_id: str


class TemporalDispatcher:
    def __init__(
        self,
        *,
        dispatch_next: Callable[[Callable[[int | TemporalJob], Awaitable[None]]], Awaitable[bool]],
        address: str,
        namespace: str,
        task_queue: str,
        workflow_name: str,
        id_prefix: str,
    ) -> None:
        self.dispatch_next = dispatch_next
        self.address = address
        self.namespace = namespace
        self.task_queue = task_queue
        self.workflow_name = workflow_name
        self.id_prefix = id_prefix
        self.client: Client | None = None

    async def run(self) -> None:
        while True:
            try:
                if await self.dispatch_next(self.publish):
                    continue
            except Exception:
                logger.exception("Could not start %s workflow. Retrying.", self.workflow_name)
            await asyncio.sleep(0.5)

    async def publish(self, job: int | TemporalJob) -> None:
        job_id = job.id if isinstance(job, TemporalJob) else job
        workflow_id = (
            job.workflow_id if isinstance(job, TemporalJob) else f"{self.id_prefix}-{job_id}"
        )
        if self.client is None:
            async with asyncio.timeout(3):
                self.client = await Client.connect(
                    self.address,
                    namespace=self.namespace,
                )
        with suppress(WorkflowAlreadyStartedError):
            await self.client.start_workflow(
                self.workflow_name,
                job_id,
                id=workflow_id,
                task_queue=self.task_queue,
                id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE,
                rpc_timeout=timedelta(seconds=3),
            )
