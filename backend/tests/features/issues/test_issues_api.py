"""Behavioral API scenarios for the core issue workflow."""
import pytest
from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from tasksnipper_api.features.projects.models import Project
from tasksnipper_api.features.projects.repository import ProjectRepository


def create_project(client: TestClient) -> dict:
    # Given an organization that owns the project
    organization = client.post("/v1/organizations", json={"title": "Design team"})
    assert organization.status_code == 201
    # When a project is created in that organization
    project = client.post(
        "/v1/projects",
        json={
            "organizationId": organization.json()["id"],
            "title": "Website",
            "description": "Product site",
        },
    )
    assert project.status_code == 201
    return project.json()


def create_issue(client: TestClient, project_id: str, title: str = "Build homepage") -> dict:
    # Given a project and issue details
    payload = {"projectId": project_id, "title": title, "description": "Create the landing page"}
    # When the issue is created
    response = client.post("/v1/issues", json=payload)
    # Then the saved issue is returned
    assert response.status_code == 201
    return response.json()


def test_create_issue_then_find_it_in_project(client: TestClient) -> None:
    # Given an existing project
    project = create_project(client)
    # When a user creates an issue
    issue = create_issue(client, project["id"])
    # Then it has a stable short ID, initial status, timestamps, and project link
    assert issue["id"]
    assert issue["shortId"]
    assert issue["projectId"] == project["id"]
    assert issue["title"] == "Build homepage"
    assert issue["description"] == "Create the landing page"
    assert issue["status"]
    assert issue["createdAt"]
    assert issue["updatedAt"]
    # And the issue can be opened and found by title within its project
    assert client.get(f"/v1/issues/{issue['id']}").json() == issue
    result = client.get("/v1/issues", params={"projectId": project["id"], "title": "HOME"})
    assert result.status_code == 200
    assert issue in result.json()["items"]


def test_create_issue_returns_not_found_for_missing_project(client: TestClient) -> None:
    # Given a project ID absent from the database
    # When the client creates an issue in that project
    response = client.post(
        "/v1/issues",
        json={"projectId": 999_999_999, "title": "Build homepage", "description": "Details"},
    )
    # Then the API reports the missing project
    assert response.status_code == 404
    assert response.json() == {"detail": "Project not found"}


def test_create_issue_returns_not_found_if_project_is_deleted_after_lookup(
    client: TestClient, monkeypatch: MonkeyPatch
) -> None:
    # Given a project that is deleted immediately after lookup
    project = create_project(client)
    get_project = ProjectRepository.get

    async def get_then_delete(repository: ProjectRepository, project_id: int) -> Project | None:
        result = await get_project(repository, project_id)
        assert result is not None
        assert await repository.delete(project_id)
        return result

    monkeypatch.setattr(ProjectRepository, "get", get_then_delete)
    # When the client creates an issue while the project is deleted
    response = client.post(
        "/v1/issues",
        json={"projectId": project["id"], "title": "Build homepage", "description": "Details"},
    )
    # Then the API reports the missing project
    assert response.status_code == 404
    assert response.json() == {"detail": "Project not found"}


def test_edit_issue_and_move_its_status(client: TestClient) -> None:
    # Given an existing issue
    project = create_project(client)
    issue = create_issue(client, project["id"])
    # When a user edits its description and tags
    edited = client.patch(
        f"/v1/issues/{issue['id']}",
        json={"description": "Build the responsive landing page", "tags": ["frontend"]},
    )
    # Then the updated issue is returned
    assert edited.status_code == 200
    assert edited.json()["description"] == "Build the responsive landing page"
    # When the user moves the issue to another status
    moved = client.patch(f"/v1/issues/{issue['id']}/status", json={"status": "in_progress"})
    # Then only the workflow status changes
    assert moved.status_code == 200
    assert moved.json()["status"] == "in_progress"
    assert moved.json()["title"] == issue["title"]


def test_comment_on_issue_and_manage_comment(client: TestClient) -> None:
    # Given an existing issue
    project = create_project(client)
    issue = create_issue(client, project["id"])
    # When a user writes a comment
    created = client.post(f"/v1/issues/{issue['id']}/comments", json={"body": "I will take this."})
    # Then the comment is saved on that issue
    assert created.status_code == 201
    comment = created.json()
    assert comment["id"]
    assert comment["issueId"] == issue["id"]
    assert comment["body"] == "I will take this."
    assert comment["authorId"] is None
    assert comment["createdAt"]
    assert comment["updatedAt"]
    assert comment in client.get(f"/v1/issues/{issue['id']}/comments").json()
    # When a user edits and then deletes their comment
    url = f"/v1/issues/{issue['id']}/comments/{comment['id']}"
    assert client.get(url).json() == comment
    updated = client.patch(url, json={"body": "Work has started."})
    assert updated.status_code == 200
    assert updated.json()["body"] == "Work has started."
    deleted = client.delete(url)
    # Then it is removed
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.get(url).status_code == 404
    assert client.get(f"/v1/issues/{issue['id']}/comments").json() == []


def test_delete_issue_removes_it_from_project_search(client: TestClient) -> None:
    # Given an issue in a project
    project = create_project(client)
    issue = create_issue(client, project["id"])
    # When a user deletes the issue
    response = client.delete(f"/v1/issues/{issue['id']}")
    # Then it is deleted and can no longer be retrieved or found
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/v1/issues/{issue['id']}").status_code == 404
    listed = client.get("/v1/issues", params={"projectId": project["id"]})
    assert listed.status_code == 200
    assert issue not in listed.json()["items"]


@pytest.mark.parametrize(
    ("method", "suffix", "field"),
    [
        ("PATCH", "", "title"),
        ("PATCH", "/status", "status"),
        ("POST", "/comments", "body"),
        ("POST", "/links", "comment"),
    ],
)
def test_issue_writes_reject_null_characters(
    client: TestClient, method: str, suffix: str, field: str
) -> None:
    # Given an existing issue and a request that would save a null character
    project = create_project(client)
    issue = create_issue(client, project["id"])
    payload: dict[str, str | int] = {field: "Text\x00with a null character"}
    if suffix == "/links":
        other = create_issue(client, project["id"], title="Another issue")
        payload.update(targetIssueId=other["id"], linkType="relates_to")

    # When the client submits the write request
    url = f"/v1/issues/{issue['id']}"
    response = client.request(method, url + suffix, json=payload)

    # Then the request is rejected during validation and the issue stays unchanged
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]
    assert client.get(url).json() == issue
