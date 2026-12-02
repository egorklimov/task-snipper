from uuid import uuid4

from fastapi.testclient import TestClient


def create_organization(client: TestClient, title: str = "Design team") -> int:
    return client.post("/v1/organizations", json={"title": title}).raise_for_status().json()["id"]


def create_project(client: TestClient, organization_id: int, title: str) -> int:
    data = {"organizationId": organization_id, "title": title, "description": ""}
    return client.post("/v1/projects", json=data).raise_for_status().json()["id"]


def test_import_rejects_projects_from_another_organization(client: TestClient) -> None:
    # Given an existing destination and a project belonging to another organization
    destination = create_organization(client)
    other = create_organization(client, "Other team")
    project = create_project(client, other, "Roadmap")

    # When the import selects the other organization's project
    response = client.post(
        "/v1/ingestion/imports",
        json={
            "source": {"provider": "jira", "organizationId": "jira-alpha"},
            "destination": {
                "type": "existing",
                "organizationId": destination,
                "projectMappings": [
                    {"sourceProjectId": "jira-alpha-data", "targetProjectId": project}
                ],
            },
        },
    )

    # Then the import is rejected before it can be dispatched
    assert response.status_code == 422
    assert (
        response.json()["detail"]
        == "Every target project must belong to the destination organization"
    )


def test_reordering_project_mappings_preserves_import_idempotency(client: TestClient) -> None:
    # Given two local projects and a client-generated idempotency key
    organization = create_organization(client)
    data = create_project(client, organization, "Data")
    ops = create_project(client, organization, "Operations")
    first = {"sourceProjectId": "jira-alpha-data", "targetProjectId": data}
    second = {"sourceProjectId": "jira-alpha-ops", "targetProjectId": ops}
    destination = {"type": "existing", "organizationId": organization}
    request = {
        "source": {"provider": "jira", "organizationId": "jira-alpha"},
        "destination": destination | {"projectMappings": [first, second]},
    }
    headers = {"Idempotency-Key": str(uuid4())}

    # When the request is retried with the same mappings in a different order
    initial = client.post("/v1/ingestion/imports", headers=headers, json=request)
    replay = client.post(
        "/v1/ingestion/imports",
        headers=headers,
        json=request | {"destination": destination | {"projectMappings": [second, first]}},
    )

    # Then the same import can still be monitored
    assert initial.status_code == replay.status_code == 202
    assert initial.json() == replay.json()
    saved = client.get(initial.headers["Location"]).raise_for_status().json()
    assert saved["destination"]["projectMappings"] == [first, second]
