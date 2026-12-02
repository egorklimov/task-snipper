from uuid import uuid4

from fastapi.testclient import TestClient


def test_create_user_returns_persisted_user(client: TestClient) -> None:
    # Given an existing organization and a valid user payload
    organization = client.post("/v1/organizations", json={"title": "Design team"})
    assert organization.status_code == 201
    payload = {
        "organizationId": organization.json()["id"],
        "name": "Ada Lovelace",
        "email": "ada@example.com",
        "accountType": "person",
        "roles": ["member"],
    }

    # When the client submits the create request
    response = client.post("/v1/users", json=payload)

    # Then the API returns the created user and it can be found by email
    assert response.status_code == 201
    user = response.json()
    assert user["id"]
    assert user["organizationId"] == payload["organizationId"]
    assert user["name"] == payload["name"]
    assert user["email"] == payload["email"]
    assert user["accountType"] == payload["accountType"]
    assert user["roles"] == payload["roles"]

    found = client.get(
        "/v1/users:by-email",
        params={"email": payload["email"], "organizationId": payload["organizationId"]},
    )
    assert found.status_code == 200
    assert found.json() == user


def test_find_user_by_email_returns_not_found_for_unknown_email(client: TestClient) -> None:
    # Given an email address that is not associated with a user
    email = "missing@example.com"

    # When the client searches by email
    response = client.get(
        "/v1/users:by-email",
        params={"email": email, "organizationId": 999_999_999},
    )

    # Then the API reports that no matching user exists
    assert response.status_code == 404


def test_find_user_by_email_requires_organization_id(client: TestClient) -> None:
    # Given an email lookup without an organization ID
    # When the client submits the lookup
    response = client.get("/v1/users:by-email", params={"email": "missing@example.com"})

    # Then the API rejects the missing parameter
    assert response.status_code == 422


def test_create_user_rejects_invalid_email(client: TestClient) -> None:
    # Given an existing organization and a user payload with an invalid email
    organization = client.post("/v1/organizations", json={"title": "Design team"})
    assert organization.status_code == 201
    payload = {
        "organizationId": organization.json()["id"],
        "name": "Ada Lovelace",
        "email": "not-an-email",
        "accountType": "person",
    }

    # When the client submits the create request
    response = client.post("/v1/users", json=payload)

    # Then request validation rejects the payload
    assert response.status_code == 422


def test_find_user_by_email_rejects_invalid_email(client: TestClient) -> None:
    # Given an invalid email address
    email = "not-an-email"

    # When the client searches by email
    response = client.get(
        "/v1/users:by-email",
        params={"email": email, "organizationId": 999_999_999},
    )

    # Then request validation rejects the query
    assert response.status_code == 422


def test_create_user_replays_the_allocated_id(client: TestClient) -> None:
    # Given an organization and a client-generated idempotency key
    organization = client.post("/v1/organizations", json={"title": "Design"})
    assert organization.status_code == 201
    payload = {
        "organizationId": organization.json()["id"],
        "name": "Ada Lovelace",
        "email": "ada@example.com",
        "accountType": "person",
    }
    headers = {"Idempotency-Key": str(uuid4())}

    # When the client sends the same creation request twice
    created = client.post("/v1/users", json=payload, headers=headers)
    replayed = client.post("/v1/users", json=payload, headers=headers)

    # Then both responses identify the same persisted user
    assert created.status_code == replayed.status_code == 201
    assert isinstance(created.json()["id"], int)
    assert created.json() == replayed.json()
