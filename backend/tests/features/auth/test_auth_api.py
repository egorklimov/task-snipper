from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from testcontainers.community.postgres import PostgresContainer

from tasksnipper_api.app import create_app

PASSWORD = "a local test password"
COOKIE = "tasksnipper_session"


@pytest.fixture
def browser(
    client: TestClient, postgres: PostgresContainer, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv("DATABASE_URL", postgres.get_connection_url())
    with TestClient(create_app(), base_url="https://testserver") as secured:
        secured.headers["Origin"] = "https://testserver"
        yield secured


def organization_seed(
    client: TestClient, bootstrap_invitation: Callable[[int, str, int | None], str], title: str
) -> tuple[int, str]:
    org = client.post("/v1/organizations", json={"title": title}).raise_for_status().json()["id"]
    email = f"admin-{org}@example.com"
    user = (
        client.post(
            "/v1/users",
            json={
                "organizationId": org,
                "name": "Existing admin",
                "email": email,
                "accountType": "person",
                "roles": ["admin"],
            },
        )
        .raise_for_status()
        .json()["id"]
    )
    return user, bootstrap_invitation(org, email, user)


def accept(browser: TestClient, token: str, *, register: bool = True):
    payload = {"token": token}
    if register:
        payload |= {"name": "User", "password": PASSWORD}
    return browser.post("/v1/auth/invitations/accept", json=payload)


def session(browser: TestClient, token: str | None) -> None:
    browser.cookies.clear()
    if token is not None:
        browser.cookies.set(COOKIE, token)


def test_api_first_session_registration_and_single_use(
    client: TestClient,
    browser: TestClient,
    bootstrap_invitation: Callable[[int, str, int | None], str],
) -> None:
    # Given an existing profile and its first administrator invitation.
    admin_user, token = organization_seed(client, bootstrap_invitation, "First workspace")
    assert browser.get("/v1/organizations").status_code == 401
    assert browser.get("/v1/organizations/1/issues/events").status_code == 401
    spec = browser.get("/openapi.json").raise_for_status().json()
    assert spec["security"] == [{"SessionCookie": []}]
    assert spec["components"]["securitySchemes"]["SessionCookie"] == {
        "type": "apiKey",
        "in": "cookie",
        "name": COOKIE,
    }
    assert spec["paths"]["/auth/sessions"]["post"]["security"] == []
    assert spec["paths"]["/organizations/{organizationId}/issues/events"]["get"]["responses"][
        "200"
    ]["content"]

    # When accepting the invite concurrently, only one registration may consume it.
    def redeem() -> int:
        return browser.post(
            "/v1/auth/invitations/accept",
            headers={"Cookie": ""},
            json={"token": token, "name": "Admin", "password": PASSWORD},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as requests:
        statuses = list(requests.map(lambda _: redeem(), range(2)))
    assert sorted(statuses) == [200, 404]
    membership = browser.get("/v1/auth/me").raise_for_status().json()["memberships"][0]
    assert membership["userId"] == admin_user
    previous = browser.cookies[COOKIE]
    assert browser.delete("/v1/auth/sessions/current").status_code == 204
    session(browser, previous)
    assert browser.get("/v1/auth/me").status_code == 401
    browser.cookies.clear()

    # Then only a new login restores access and the cookie is protected.
    reset = {"email": f"admin-{membership['organizationId']}@example.com", "password": PASSWORD}
    assert browser.post("/v1/auth/sessions", json={**reset, "password": "wrong"}).status_code == 401
    login = browser.post("/v1/auth/sessions", json=reset)
    assert login.status_code == 204
    cookie = login.headers["set-cookie"]
    assert all(
        attribute in cookie for attribute in ("HttpOnly", "Secure", "SameSite=lax", "Path=/")
    )
    assert browser.cookies[COOKIE] != previous
    assert (
        browser.post(
            "/v1/organizations",
            json={"title": "Blocked"},
            headers={"Origin": "https://other.invalid"},
        ).status_code
        == 403
    )
    assert (
        browser.get("/v1/organizations").raise_for_status().json()["items"][0]["id"]
        == membership["organizationId"]
    )


def test_membership_revocation_keeps_other_workspaces_and_issue_history(
    client: TestClient,
    postgres: PostgresContainer,
    browser: TestClient,
    bootstrap_invitation: Callable[[int, str, int | None], str],
) -> None:
    # Given a member with access to two workspaces and an attributed comment
    _, token = organization_seed(client, bootstrap_invitation, "Primary workspace")
    org = accept(browser, token).raise_for_status().json()["organizationId"]
    owner = browser.cookies[COOKIE]
    project = browser.post("/v1/projects", json={"organizationId": org, "title": "Internal"})
    project_id = project.raise_for_status().json()["id"]
    issue = browser.post(
        "/v1/issues", json={"projectId": project_id, "title": "Test issue", "description": ""}
    )
    issue_id = issue.raise_for_status().json()["id"]
    second = (
        browser.post(
            "/v1/organizations",
            json={"title": "Other workspace"},
            headers={"Idempotency-Key": str(uuid4())},
        )
        .raise_for_status()
        .json()["id"]
    )
    email = "member@example.com"
    invitations = f"/v1/organizations/{org}/invitations"
    unusable = (
        browser.post(invitations, json={"email": "unused@example.com"}).raise_for_status().json()
    )
    assert browser.delete(f"{invitations}/{unusable['invitation']['id']}").status_code == 204
    first = browser.post(invitations, json={"email": email}).raise_for_status().json()
    second_invite = (
        browser.post(f"/v1/organizations/{second}/invitations", json={"email": email})
        .raise_for_status()
        .json()["token"]
    )
    assert all("token" not in item for item in browser.get(invitations).raise_for_status().json())
    session(browser, None)
    assert accept(browser, unusable["token"]).status_code == 404
    user = accept(browser, first["token"]).raise_for_status().json()["userId"]
    member = browser.cookies[COOKIE]
    assert browser.get(f"/v1/organizations/{second}").status_code == 403
    assert browser.get(f"/v1/projects/{project_id}").status_code == 404
    assert browser.get(f"/v1/issues/{issue_id}").status_code == 404
    assert (
        browser.get(f"/v1/projects?organizationId={org}").raise_for_status().json()["items"] == []
    )
    assert browser.post(invitations, json={"email": "no@example.com"}).status_code == 403

    status, output = postgres.exec(
        [
            "psql",
            "-XAt",
            "-U",
            postgres.username,
            "-d",
            postgres.dbname,
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            (
                "INSERT INTO project_members (project_id, user_id, organization_id) "
                f"VALUES ({project_id}, {user}, {org})"
            ),
        ]
    )
    assert status == 0, output
    assert (
        browser.get(f"/v1/issues?projectId={project_id}")
        .raise_for_status()
        .json()["items"][0]["id"]
        == issue_id
    )
    comments = f"/v1/issues/{issue_id}/comments"
    comment = browser.post(comments, json={"body": "My comment"}).raise_for_status().json()
    assert comment["authorId"] == user
    assert (
        accept(browser, second_invite, register=False).raise_for_status().json()["organizationId"]
        == second
    )

    # When the owner revokes the first workspace membership
    session(browser, owner)
    assert browser.delete(f"/v1/organizations/{org}/members/{user}").status_code == 204
    # Then the comment keeps its author and the member loses only that workspace
    assert browser.get(comments).raise_for_status().json()[0]["authorId"] == user
    session(browser, member)
    assert browser.get(f"/v1/organizations/{org}").status_code == 403
    assert browser.get(f"/v1/issues/{issue_id}").status_code == 404
    assert browser.get(f"/v1/organizations/{org}/issues/events").status_code == 403
    assert browser.get(f"/v1/organizations/{second}").status_code == 200
    assert [
        row["organizationId"]
        for row in browser.get("/v1/auth/me").raise_for_status().json()["memberships"]
    ] == [second]
