import asyncio

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer

from tasksnipper_api.features.ingestion.repository import ImportRepository
from tasksnipper_api.features.organizations.service import OrganizationService
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.temporal_dispatcher import TemporalJob


def test_new_import_rejects_an_old_workflow_for_the_same_numeric_id(
    client: TestClient,
    postgres: PostgresContainer,
) -> None:
    async def verify() -> None:
        engine = create_async_engine(postgres.get_connection_url())
        try:
            repository = ImportRepository(
                engine, OrganizationService.from_engine(engine), ProjectService.from_engine(engine)
            )
            # Given an import created in a database that shares Temporal history.
            accepted = client.post(
                "/v1/ingestion/imports",
                json={
                    "source": {"provider": "jira", "organizationId": "source"},
                    "sourceOrganizationName": "Source display name",
                    "destination": {"type": "create", "name": "Target display name"},
                },
            ).raise_for_status()
            import_id = accepted.json()["importId"]
            published: list[TemporalJob] = []

            async def publish(job: TemporalJob) -> None:
                published.append(job)

            # When the dispatcher publishes the job.
            assert await repository.dispatch_next(publish)

            # Then the new identity matches the row and its former numeric ID does not.
            (job,) = published
            assert job.id == import_id
            assert await repository.owns_workflow(import_id, job.workflow_id)
            assert not await repository.owns_workflow(import_id, f"ingestion-{import_id}")
            assert not await repository.owns_workflow(0, job.workflow_id)
            assert (
                client.get(f"/v1/ingestion/imports/{import_id}").json()["sourceOrganizationName"]
                == "Source display name"
            )
        finally:
            await engine.dispose()

    asyncio.run(verify())
