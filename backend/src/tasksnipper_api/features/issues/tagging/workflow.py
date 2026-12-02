from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

WORKFLOW_NAME = "issue-auto-tagging"


@workflow.defn(name=WORKFLOW_NAME)
class TagIssue:
    @workflow.run
    async def run(self, job_id: int) -> None:
        await workflow.execute_activity(
            "issue-tagging.classify",
            job_id,
            start_to_close_timeout=timedelta(minutes=3),
            retry_policy=RetryPolicy(maximum_attempts=3),
        )
