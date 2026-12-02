import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer

from tasksnipper_api.app import create_app

MODEL = "qwen3-embedding:0.6b"

_STORE_EMBEDDINGS = text("""
    INSERT INTO issue_embeddings (issue_id, model, text_revision, embedding)
    SELECT id, :model, text_revision + :revision_offset, '[1,0,0]'::vector
    FROM issues WHERE id = ANY(:issue_ids)
    ON CONFLICT (issue_id, model) DO UPDATE SET text_revision = EXCLUDED.text_revision
""")


def _create(client: TestClient, resource: str, **payload: object) -> int:
    return client.post(f"/v1/{resource}", json=payload).raise_for_status().json()["id"]


def _user(client: TestClient, organization_id: int, role: str) -> int:
    return _create(
        client,
        "users",
        organizationId=organization_id,
        name="Index viewer",
        email=f"index-{organization_id}-{role}@example.com",
        accountType="person",
        roles=[role],
    )


def test_issue_index_status_counts_current_revisions_and_active_model(
    client: TestClient, postgres: PostgresContainer, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Given an administrator and an empty organization.
    organization = _create(client, "organizations", title="Search")
    other = _create(client, "organizations", title="Other")
    admin = _user(client, organization, "admin")
    project = _create(client, "projects", organizationId=organization, title="Search")
    other_project = _create(client, "projects", organizationId=other, title="Other")

    monkeypatch.setenv("DATABASE_URL", postgres.get_connection_url())
    monkeypatch.setenv("ASSISTANT_ENABLED", "true")
    monkeypatch.setenv("ASSISTANT_USER_ID", str(admin))
    monkeypatch.setenv("ASSISTANT_EMBEDDING_MODEL", MODEL)
    monkeypatch.setenv("ASSISTANT_TEMPORAL_ADDRESS", "127.0.0.1:1")

    with TestClient(create_app(authentication_required=False)) as api:
        path = f"/v1/organizations/{organization}/search/indexing-status"

        def assert_status(state: str, *, indexed: int, pending: int, failed: int) -> None:
            result = api.get(path).raise_for_status()
            assert result.headers["cache-control"] == "no-store"
            assert result.json() == {
                "model": MODEL,
                "state": state,
                "totalIssues": indexed + pending + failed,
                "indexedIssues": indexed,
                "pendingIssues": pending,
                "failedIssues": failed,
            }

        assert_status("empty", indexed=0, pending=0, failed=0)

        # When issues have different revisions, models and job states.
        def issue(title: str, project_id: int = project) -> int:
            return _create(client, "issues", projectId=project_id, title=title, description="")

        indexed = issue("Indexed")
        outdated = issue("Edited")
        different_model = issue("Previous model")
        queued = issue("Already dispatched")
        failed = issue("Retries exhausted")
        foreign = issue("Another organization", other_project)
        client.patch(f"/v1/issues/{outdated}", json={"title": "New title"}).raise_for_status()

        async def verify_coverage() -> None:
            engine = create_async_engine(postgres.get_connection_url())
            try:
                async with engine.begin() as conn:
                    await conn.execute(
                        _STORE_EMBEDDINGS,
                        {"issue_ids": [indexed, foreign], "model": MODEL, "revision_offset": 0},
                    )
                    await conn.execute(
                        _STORE_EMBEDDINGS,
                        {"issue_ids": [outdated], "model": MODEL, "revision_offset": -1},
                    )
                    await conn.execute(
                        _STORE_EMBEDDINGS,
                        {
                            "issue_ids": [different_model],
                            "model": "previous-model",
                            "revision_offset": 0,
                        },
                    )
                    await conn.execute(
                        text("""
                            INSERT INTO issue_embedding_jobs
                                (issue_id, text_revision, model, dispatched_at, failed_at)
                            SELECT id,
                                   text_revision - CASE WHEN id = :outdated THEN 1 ELSE 0 END,
                                   :model, now(),
                                   CASE WHEN id = :queued THEN NULL ELSE now() END
                            FROM issues WHERE id IN (:outdated, :queued, :failed)
                        """),
                        {"outdated": outdated, "queued": queued, "failed": failed, "model": MODEL},
                    )

                # Then only current revisions for the active model count as indexed or failed.
                assert_status("indexing", indexed=1, pending=3, failed=1)
                other_path = f"/v1/organizations/{other}/search/indexing-status"
                assert api.get(other_path).status_code == 403

                async with engine.begin() as conn:
                    await conn.execute(
                        _STORE_EMBEDDINGS,
                        {
                            "issue_ids": [outdated, different_model, queued],
                            "model": MODEL,
                            "revision_offset": 0,
                        },
                    )
                assert_status("needs_attention", indexed=4, pending=0, failed=1)

                async with engine.begin() as conn:
                    await conn.execute(
                        _STORE_EMBEDDINGS,
                        {"issue_ids": [failed], "model": MODEL, "revision_offset": 0},
                    )
                assert_status("ready", indexed=5, pending=0, failed=0)

                client.delete(f"/v1/issues/{indexed}").raise_for_status()
                assert_status("ready", indexed=4, pending=0, failed=0)
            finally:
                await engine.dispose()

        asyncio.run(verify_coverage())


def test_issue_index_status_requires_an_organization_admin(
    client: TestClient, postgres: PostgresContainer, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Given a local deployment where indexing is disabled.
    organization = _create(client, "organizations", title="Search")
    admin = _user(client, organization, "admin")
    member = _user(client, organization, "member")
    path = f"/v1/organizations/{organization}/search/indexing-status"
    monkeypatch.setenv("DATABASE_URL", postgres.get_connection_url())
    monkeypatch.setenv("ASSISTANT_ENABLED", "false")

    # When the local actor is absent or authenticated as a regular member.
    monkeypatch.delenv("ASSISTANT_USER_ID", raising=False)
    monkeypatch.setenv("ASSISTANT", '{"user_id": null}')
    with TestClient(create_app(authentication_required=False)) as api:
        assert api.get(path).status_code == 503
    monkeypatch.setenv("ASSISTANT_USER_ID", str(member))
    with TestClient(create_app(authentication_required=False)) as api:
        assert api.get(path).status_code == 403

    # Then only the organization admin can see the disabled state.
    monkeypatch.setenv("ASSISTANT_USER_ID", str(admin))
    with TestClient(create_app(authentication_required=False)) as api:
        assert api.get(path).raise_for_status().json()["state"] == "disabled"


def test_demo_assistant_actor_is_selected_for_each_organization(
    client: TestClient, postgres: PostgresContainer, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Given workspaces with valid, foreign, or missing assistant actors
    first = _create(client, "organizations", title="First")
    second = _create(client, "organizations", title="Second")
    wrong_actor = _create(client, "organizations", title="Wrong actor")
    no_actor = _create(client, "organizations", title="No actor")
    first_admin = _user(client, first, "admin")
    second_admin = _user(client, second, "admin")
    monkeypatch.setenv("DATABASE_URL", postgres.get_connection_url())
    monkeypatch.setenv("ASSISTANT_ENABLED", "true")
    monkeypatch.setenv("ASSISTANT_TEMPORAL_ADDRESS", "127.0.0.1:1")
    monkeypatch.delenv("ASSISTANT_USER_ID", raising=False)
    monkeypatch.setenv("ASSISTANT", '{"user_id": null}')
    monkeypatch.setenv(
        "ASSISTANT_USER_IDS",
        json.dumps(
            {
                first: first_admin,
                second: second_admin,
                wrong_actor: first_admin,
            }
        ),
    )

    # When each workspace is opened through the API
    with TestClient(create_app(authentication_required=False)) as api:
        for organization, status_code in (
            (first, 200),
            (second, 200),
            (wrong_actor, 403),
            (no_actor, 503),
        ):
            # Then chat and indexing status enforce the configured actor's access
            assert (
                api.get(f"/v1/organizations/{organization}/assistant/sessions").status_code
                == status_code
            )
            assert (
                api.get(f"/v1/organizations/{organization}/search/indexing-status").status_code
                == status_code
            )
