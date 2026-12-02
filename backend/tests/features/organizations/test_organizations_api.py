from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient


def test_create_organization_returns_persisted_organization(client: TestClient) -> None:
    # Given a valid organization payload
    payload = {"title": "Design team"}

    # When the client submits the create request
    response = client.post("/v1/organizations", json=payload)

    # Then the returned organization has a stable ID and can be listed
    assert response.status_code == 201
    organization = response.json()
    assert isinstance(organization["id"], int)
    assert organization["id"] > 0
    assert organization["title"] == payload["title"]

    # The organization is available from a separate request.
    listing = client.get("/v1/organizations")
    assert listing.status_code == 200
    assert listing.json()["items"] == [organization]


def test_create_organization_replays_same_result_for_a_key(client: TestClient) -> None:
    # Given an organization creation request with an idempotency key
    headers = {"Idempotency-Key": str(uuid4())}
    payload = {"title": "Design team"}
    start = Barrier(2)

    def create():
        start.wait(timeout=5)
        return client.post("/v1/organizations", json=payload, headers=headers)

    # When the client retries concurrently and then once more
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(create)
        second = executor.submit(create)
        responses = [first.result(), second.result()]

    replay = client.post("/v1/organizations", json=payload, headers=headers)
    # Then all requests return the same organization
    assert all(response.status_code == 201 for response in (*responses, replay))
    assert responses[0].json() == responses[1].json() == replay.json()
    assert client.get("/v1/organizations").json()["items"] == [replay.json()]


def test_create_organization_rejects_key_reused_with_a_different_title(client: TestClient) -> None:
    # Given an organization created with an idempotency key
    headers = {"Idempotency-Key": str(uuid4())}
    original = client.post("/v1/organizations", json={"title": "Design team"}, headers=headers)
    # When the client reuses the key with another title
    conflict = client.post("/v1/organizations", json={"title": "Engineering"}, headers=headers)

    # Then the changed request conflicts and the original organization remains
    assert original.status_code == 201
    assert conflict.status_code == 409
    assert client.get("/v1/organizations").json()["items"] == [original.json()]


def test_list_organizations_returns_organizations(client: TestClient) -> None:
    # Given an empty organizations collection
    # When the client requests the organizations
    response = client.get("/v1/organizations")

    # Then the API returns a collection
    assert response.status_code == 200
    page = response.json()
    assert page["items"] == []
    assert page["page"] == 1
    assert page["pageSize"] == 20
    assert isinstance(page["hasNext"], bool)


def test_get_unknown_organization_returns_not_found(client: TestClient) -> None:
    # Given an organization ID that does not exist
    organization_id = 999_999_999

    # When the client requests that organization
    response = client.get(f"/v1/organizations/{organization_id}")

    # Then the API reports that it is not found
    assert response.status_code == 404


def test_update_organization_changes_title(client: TestClient) -> None:
    # Given an existing organization and a valid title update
    created = client.post("/v1/organizations", json={"title": "Original team"})
    assert created.status_code == 201
    organization_id = created.json()["id"]

    # When the client submits the update
    response = client.patch(
        f"/v1/organizations/{organization_id}",
        json={"title": "Updated team"},
    )

    # Then the updated organization is returned
    assert response.status_code == 200
    assert response.json()["id"] == organization_id
    assert response.json()["title"] == "Updated team"


def test_delete_organization_returns_no_content(client: TestClient) -> None:
    # Given an existing organization
    created = client.post("/v1/organizations", json={"title": "Design team"})
    assert created.status_code == 201
    organization_id = created.json()["id"]

    # When the client requests deletion
    response = client.delete(f"/v1/organizations/{organization_id}")

    # Then deletion succeeds with an empty response
    assert response.status_code == 204
    assert response.content == b""
