from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


def create_organization(client: TestClient, title: str = "Design team") -> dict:
    # Given a valid organization title
    # When the organization is created
    response = client.post("/v1/organizations", json={"title": title})
    # Then the persisted organization can be used by project scenarios
    assert response.status_code == 201
    return response.json()


def create_project(
    client: TestClient, organization_id: int, title: str, description: str = ""
) -> dict:
    # Given a valid project payload within an organization
    payload = {"organizationId": organization_id, "title": title, "description": description}
    # When the project is created
    response = client.post("/v1/projects", json=payload)
    # Then the created project is available to the calling scenario
    assert response.status_code == 201
    return response.json()


def test_create_project_replays_same_result_for_a_key(client: TestClient) -> None:
    # Given an organization and a project creation request with an idempotency key
    organization = create_organization(client)
    headers = {"Idempotency-Key": str(uuid4())}
    payload = {"organizationId": organization["id"], "title": "Roadmap", "description": "Q4"}

    # When the client submits the same request twice
    first = client.post("/v1/projects", json=payload, headers=headers)
    replay = client.post("/v1/projects", json=payload, headers=headers)

    # Then both responses describe the same persisted project
    assert first.status_code == replay.status_code == 201
    assert first.json() == replay.json()
    listing = client.get("/v1/projects", params={"organizationId": organization["id"]})
    assert listing.json()["items"] == [first.json()]


def test_create_project_replays_original_response_after_delete(client: TestClient) -> None:
    # Given a project that was created with an idempotency key and then deleted
    organization = create_organization(client)
    headers = {"Idempotency-Key": str(uuid4())}
    payload = {"organizationId": organization["id"], "title": "Roadmap", "description": "Q4"}
    original = client.post("/v1/projects", json=payload, headers=headers)
    assert original.status_code == 201
    project_url = f"/v1/projects/{original.json()['id']}"
    assert client.delete(project_url).status_code == 204

    # When the original creation request is retried
    replay = client.post("/v1/projects", json=payload, headers=headers)
    # Then the original response is replayed without recreating the project
    assert replay.status_code == 201
    assert replay.json() == original.json()
    assert client.get(project_url).status_code == 404
    listing = client.get("/v1/projects", params={"organizationId": organization["id"]})
    assert listing.json()["items"] == []


def test_create_project_rejects_key_reused_with_a_different_payload(client: TestClient) -> None:
    # Given a project created with an idempotency key
    organization = create_organization(client)
    headers = {"Idempotency-Key": str(uuid4())}
    original = client.post(
        "/v1/projects",
        json={
            "organizationId": organization["id"],
            "title": "Roadmap",
            "description": "Q4",
        },
        headers=headers,
    )
    # When the client reuses the key with a different description
    conflict = client.post(
        "/v1/projects",
        json={
            "organizationId": organization["id"],
            "title": "Roadmap",
            "description": "Q1",
        },
        headers=headers,
    )

    # Then the changed request conflicts and only the original project exists
    assert original.status_code == 201
    assert conflict.status_code == 409
    listing = client.get("/v1/projects", params={"organizationId": organization["id"]})
    assert listing.json()["items"] == [original.json()]


def test_list_projects_is_scoped_and_sorted_by_title(client: TestClient) -> None:
    # Given projects in two organizations, created out of title order
    first_org = create_organization(client)
    second_org = create_organization(client, "Engineering")
    b = create_project(client, first_org["id"], "Beta", "second")
    a = create_project(client, first_org["id"], "Alpha", "first")
    create_project(client, second_org["id"], "Hidden")

    # When projects are listed for the first organization
    response = client.get("/v1/projects", params={"organizationId": first_org["id"]})

    # Then only its projects are returned in title order
    assert response.status_code == 200
    assert response.json() == {"items": [a, b], "page": 1, "pageSize": 20, "hasNext": False}


def test_list_projects_paginates(client: TestClient) -> None:
    # Given three projects in title order
    organization = create_organization(client)
    projects = [
        create_project(client, organization["id"], title) for title in ["Alpha", "Beta", "Gamma"]
    ]

    # When the client requests the second page
    page = client.get(
        "/v1/projects", params={"organizationId": organization["id"], "page": 2, "pageSize": 2}
    )

    # Then the page metadata and remaining project are returned
    assert page.status_code == 200
    assert page.json() == {"items": projects[2:], "page": 2, "pageSize": 2, "hasNext": False}
    first = client.get("/v1/projects", params={"organizationId": organization["id"], "pageSize": 2})
    assert first.json()["items"] == projects[:2]
    assert first.json()["hasNext"] is True


def test_project_crud_and_missing_project_behavior(client: TestClient) -> None:
    # Given an existing project
    organization = create_organization(client)
    project = create_project(client, organization["id"], "Original", "Details")
    project_url = f"/v1/projects/{project['id']}"

    # When the client retrieves and updates the project
    assert client.get(project_url).json() == project
    patched = client.patch(project_url, json={"title": "Renamed"})
    assert patched.status_code == 200
    assert patched.json()["title"] == "Renamed"
    assert patched.json()["description"] == "Details"
    replaced = client.put(project_url, json={"title": "Replacement", "description": "New details"})
    assert replaced.status_code == 200
    assert replaced.json()["title"] == "Replacement"
    assert replaced.json()["description"] == "New details"

    # When the client deletes the project
    deleted = client.delete(project_url)
    # Then deletion succeeds and subsequent operations report not found
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.get(project_url).status_code == 404
    assert client.patch(project_url, json={"title": "Again"}).status_code == 404
    assert client.put(project_url, json={"title": "Again", "description": ""}).status_code == 404
    assert client.delete(project_url).status_code == 404


def test_create_project_returns_not_found_for_unknown_organization(client: TestClient) -> None:
    # Given an organization ID absent from the database
    # When the client creates a project with that organization ID
    response = client.post(
        "/v1/projects",
        json={"organizationId": 999_999_999, "title": "Roadmap"},
        headers={"Idempotency-Key": str(uuid4())},
    )
    # Then the API reports the missing organization
    assert response.status_code == 404
    assert response.json() == {"detail": "Organization not found"}


def test_project_requests_reject_invalid_identifiers(client: TestClient) -> None:
    # Given a nonnumeric identifier
    # When a project request uses that identifier
    response = client.post("/v1/projects", json={"organizationId": "bad-id", "title": "Roadmap"})
    # Then body and path parameters both fail validation
    assert response.status_code == 422
    assert client.get("/v1/projects/bad-id").status_code == 422


def test_project_requests_validate_payload_and_pagination(client: TestClient) -> None:
    # Given an existing organization
    organization = create_organization(client)
    # When required fields or valid pagination parameters are missing or invalid
    assert (
        client.post("/v1/projects", json={"organizationId": organization["id"]}).status_code == 422
    )
    assert (
        client.get(
            "/v1/projects", params={"organizationId": organization["id"], "page": 0}
        ).status_code
        == 422
    )
    assert client.get("/v1/projects", params={"organizationId": "bad-id"}).status_code == 422
    project = create_project(client, organization["id"], "Valid")
    # Then invalid requests are rejected with unprocessable entity
    project_url = f"/v1/projects/{project['id']}"
    assert client.patch(project_url, json={}).status_code == 422
    assert client.put(project_url, json={"title": "Replacement"}).status_code == 422


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title", "Road\x00map"),
        ("description", "Road\x00map"),
        ("allowedTags", ["Road\x00map"]),
    ],
)
def test_create_project_rejects_null_characters(
    client: TestClient, field: str, value: str | list[str]
) -> None:
    # Given an existing organization and project data containing a null character
    organization = create_organization(client)
    payload = {"organizationId": organization["id"], "title": "Roadmap", field: value}

    # When the client tries to create the project
    response = client.post("/v1/projects", json=payload)

    # Then validation identifies the field and the organization remains empty
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][:2] == ["body", field]
    listing = client.get("/v1/projects", params={"organizationId": organization["id"]})
    assert listing.json()["items"] == []
