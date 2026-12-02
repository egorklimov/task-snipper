from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError

INDEX_WORKFLOW = "issue-embedding"
RECONCILE_WORKFLOW = "issue-embedding-reconcile"


@workflow.defn(name=INDEX_WORKFLOW)
class EmbedIssue:
    @workflow.run
    async def run(self, job_id: int) -> None:
        try:
            await workflow.execute_activity(
                "issue-embedding.index",
                job_id,
                start_to_close_timeout=timedelta(minutes=3),
                retry_policy=RetryPolicy(maximum_attempts=3),
            )
        except ActivityError:
            await workflow.execute_activity(
                "issue-embedding.fail", job_id, start_to_close_timeout=timedelta(seconds=30)
            )
            raise


@workflow.defn(name=RECONCILE_WORKFLOW)
class ReconcileEmbeddings:
    @workflow.run
    async def run(self) -> None:
        after = 0
        while True:
            next_id = await workflow.execute_activity(
                "issue-embedding.reconcile-batch",
                after,
                result_type=int,
                start_to_close_timeout=timedelta(seconds=30),
            )
            if next_id == 0:
                return
            after = next_id
