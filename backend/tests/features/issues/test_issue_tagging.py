import asyncio
import json

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer

from tasksnipper_api.features.issues.tagging.classifier import OllamaClassifier
from tasksnipper_api.features.issues.tagging.repository import TaggingRepository


def test_auto_tags_use_latest_text_and_preserve_manual_tags(
    client: TestClient, postgres: PostgresContainer
) -> None:
    # Given a project with allowed tags and an issue with a manual tag
    organization = client.post("/v1/organizations", json={"title": "Design"}).json()
    project = client.post(
        "/v1/projects", json={"organizationId": organization["id"], "title": "Website"}
    ).json()
    changed = client.patch(
        f"/v1/projects/{project['id']}", json={"allowedTags": ["bug", "search", "billing"]}
    )
    assert changed.raise_for_status().json()["allowedTags"] == ["bug", "search", "billing"]
    issue = (
        client.post(
            "/v1/issues",
            json={
                "projectId": project["id"],
                "title": "Billing fails",
                "description": "First revision",
                "tags": ["triage"],
            },
        )
        .raise_for_status()
        .json()
    )
    issue_id = issue["id"]
    url = f"/v1/issues/{issue_id}"
    assert issue["manualTags"] == ["triage"]
    assert issue["automaticTags"] == []

    def respond(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert request.url.path == "/api/chat"
        enum = payload["format"]["properties"]["tags"]["items"]["enum"]
        assert enum == ["bug", "search", "billing"]
        assert "Search fails" in payload["messages"][1]["content"]
        return httpx.Response(
            200, json={"message": {"content": '{"tags":["search","other","search","billing"]}'}}
        )

    async def verify_worker() -> None:
        engine = create_async_engine(postgres.get_connection_url())
        repository = TaggingRepository(engine)
        query = text(
            "SELECT id FROM issue_tagging_jobs WHERE issue_id = :id ORDER BY text_revision"
        )
        try:
            async with engine.connect() as connection:
                (first,) = (await connection.scalars(query, {"id": issue_id})).all()
            assert (await repository.load(first)).title == "Billing fails"

            # When the issue changes while the first classification is in flight
            assert client.patch(url, json={"title": "Search fails"}).status_code == 200
            assert await repository.load(first) is None
            await repository.apply(first, ["billing"])
            # Then the stale classification cannot set automatic tags
            assert client.get(url).json()["automaticTags"] == []

            async with engine.connect() as connection:
                _, latest = (await connection.scalars(query, {"id": issue_id})).all()
            snapshot = await repository.load(latest)
            assert snapshot is not None
            async with httpx.AsyncClient(
                base_url="http://ollama", transport=httpx.MockTransport(respond)
            ) as http:
                tags = await OllamaClassifier(http, "qwen3:1.7b").classify(snapshot)

            # When tags and the allowlist change while the new classification runs
            assert client.patch(url, json={"tags": ["triage", "urgent"]}).status_code == 200
            assert (
                client.patch(
                    f"/v1/projects/{project['id']}", json={"allowedTags": ["bug", "search"]}
                ).status_code
                == 200
            )
            await repository.apply(latest, tags)
            await repository.apply(latest, ["bug"])

            # Then only allowed automatic tags are saved and manual tags are preserved
            saved = client.get(url).raise_for_status().json()
            assert saved["manualTags"] == ["triage", "urgent"]
            assert saved["automaticTags"] == ["search"]
            assert saved["tags"] == ["triage", "urgent", "search"]
            assert await repository.load(latest) is None

            async with engine.connect() as connection:
                assert (await connection.scalars(query, {"id": issue_id})).all() == [first, latest]
        finally:
            await engine.dispose()

    asyncio.run(verify_worker())
