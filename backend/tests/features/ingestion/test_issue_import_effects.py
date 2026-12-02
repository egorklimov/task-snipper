import asyncio
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer

from tasksnipper_api.features.ingestion.repository import ImportRepository
from tasksnipper_api.features.ingestion.source import SourceIssue, SourceProject, SourceUser
from tasksnipper_api.features.ingestion.writer import ImportWriter
from tasksnipper_api.features.issues.service import IssueService
from tasksnipper_api.features.organizations.service import OrganizationService
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.features.users.service import UserService
from tasksnipper_api.generated import models as api


def test_import_commits_issue_effects_once_and_rolls_them_back_on_failure(
    client: TestClient,
    postgres: PostgresContainer,
) -> None:
    # Given an import for a local organization
    organization = (
        client.post("/v1/organizations", json={"title": "Imported issues"})
        .raise_for_status()
        .json()["id"]
    )

    async def verify() -> None:
        engine = create_async_engine(postgres.get_connection_url())
        try:
            organizations = OrganizationService.from_engine(engine)
            projects = ProjectService.from_engine(engine)
            users = UserService.from_engine(engine)
            imports = ImportRepository(engine, organizations, projects)
            issues = IssueService.from_engine(
                engine, projects=projects, embedding_model="test-embedding"
            )
            writer = ImportWriter(
                engine, issues, organizations=organizations, projects=projects, users=users
            )
            job_id = await imports.create(
                api.IngestionImportCreate.model_validate(
                    {
                        "source": {"provider": "jira", "organizationId": "source-org"},
                        "destination": {"type": "existing", "organizationId": organization},
                    }
                ),
                None,
            )
            job = await imports.get(job_id)
            source_user = SourceUser(id="u1", name="Reporter", email="reporter@example.com")
            await writer.users(job, [source_user])

            # When the import references an unknown source user
            with pytest.raises(LookupError, match="Unknown source user reference"):
                await writer.projects(
                    job, [SourceProject(id="p1", name="Imported project", member_ids=["missing"])]
                )
            # Then the project write is rolled back
            async with engine.connect() as conn:
                assert (
                    await conn.scalar(
                        text("SELECT count(*) FROM projects WHERE organization_id = :org"),
                        {"org": organization},
                    )
                    == 0
                )

            await writer.projects(
                job, [SourceProject(id="p1", name="Imported project", member_ids=["u1"])]
            )
            async with engine.begin() as conn:
                await conn.execute(
                    text("""
                        UPDATE projects SET allowed_tags = ARRAY['follow-up']
                        WHERE organization_id = :org
                    """),
                    {"org": organization},
                )
            source_issue = SourceIssue(
                id="i1",
                title="Imported task",
                description="Description",
                status="in_progress",
                created_at=datetime(2026, 1, 1, tzinfo=UTC),
                updated_at=datetime(2026, 1, 2, tzinfo=UTC),
                reporter_id="u1",
                assignee_id="u1",
            )

            # When the import is retried with valid data and the same issue arrives twice
            await writer.issues(job, "p1", [source_issue])
            await writer.issues(job, "p1", [source_issue])
            async with engine.begin() as conn:
                # Then the issue, source mapping, jobs, and event are each stored once
                existing = (
                    await conn.execute(
                        text("""
                    SELECT i.id, i.status, i.assignee_id, i.created_at,
                        (SELECT count(*) FROM issue_tagging_jobs WHERE issue_id = i.id),
                        (SELECT count(*) FROM issue_embedding_jobs WHERE issue_id = i.id),
                        (SELECT count(*) FROM outbox_events WHERE event_type = 'issue.created'
                         AND payload->>'issueId' = i.id::text),
                        (SELECT count(*) FROM ingestion_source_links
                         WHERE kind = 'issue' AND local_id = i.id)
                    FROM issues i WHERE i.organization_id = :org
                """),
                        {"org": organization},
                    )
                ).one()
                assert existing[1] == "in_progress" and existing[2] is not None
                assert existing[3] == source_issue.created_at
                assert tuple(existing[4:]) == (1, 1, 1, 1)
                await conn.execute(
                    text("""
                    ALTER TABLE outbox_events ADD CONSTRAINT reject_import_fixture_event
                    CHECK (event_type <> 'issue.created') NOT VALID
                """)
                )

            # When the database rejects the event for a subsequent issue
            try:
                with pytest.raises(IntegrityError):
                    await writer.issues(
                        job,
                        "p1",
                        [source_issue.model_copy(update={"id": "i2", "title": "Rollback"})],
                    )
                async with engine.connect() as conn:
                    # Then the issue, its mapping, and its jobs are rolled back
                    assert await conn.scalar(text("SELECT count(*) FROM issues")) == 1
                    assert await conn.scalar(text("SELECT count(*) FROM issue_tagging_jobs")) == 1
                    assert await conn.scalar(text("SELECT count(*) FROM issue_embedding_jobs")) == 1
                    assert (
                        await conn.scalar(
                            text("""
                        SELECT count(*) FROM ingestion_source_links WHERE kind = 'issue'
                    """)
                        )
                        == 1
                    )
            finally:
                async with engine.begin() as conn:
                    await conn.execute(
                        text("""
                        ALTER TABLE outbox_events DROP CONSTRAINT reject_import_fixture_event
                    """)
                    )
        finally:
            await engine.dispose()

    asyncio.run(verify())
