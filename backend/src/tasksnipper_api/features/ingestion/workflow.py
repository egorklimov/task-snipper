from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError

WORKFLOW_NAME = "organization-ingestion"


@workflow.defn(name=WORKFLOW_NAME)
class OrganizationIngestion:
    @workflow.run
    async def run(self, import_id: int) -> None:
        try:
            for step in ("prepare", "users", "projects", "issues", "finish"):
                await workflow.execute_activity(
                    f"ingestion.{step}",
                    import_id,
                    start_to_close_timeout=timedelta(minutes=3),
                    retry_policy=RetryPolicy(
                        maximum_attempts=4,
                        maximum_interval=timedelta(seconds=30),
                    ),
                )
        except ActivityError as error:
            reason = "The import failed while reading or writing data."
            if isinstance(error.cause, ApplicationError):
                if error.cause.type == "MissingSource":
                    reason = "Source organization not found."
                if error.cause.type == "InvalidProjectMapping":
                    reason = error.cause.message
            await workflow.execute_activity(
                "ingestion.fail",
                args=[import_id, reason],
                start_to_close_timeout=timedelta(seconds=20),
            )
            raise
