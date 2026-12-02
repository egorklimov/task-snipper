import pytest
from fastapi.testclient import TestClient
from testcontainers.community.postgres import PostgresContainer


@pytest.fixture
def organization(client: TestClient) -> int:
    response = client.post("/v1/organizations", json={"title": "Design"})
    assert response.status_code == 201
    return response.json()["id"]


def create_project(client: TestClient, organization_id: int, title: str) -> int:
    response = client.post("/v1/projects", json={"organizationId": organization_id, "title": title})
    assert response.status_code == 201
    return response.json()["id"]


def create_issue(client: TestClient, project_id: int, title: str) -> int:
    response = client.post(
        "/v1/issues",
        json={"projectId": project_id, "title": title, "description": "Details"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_comments_belong_to_the_issue_in_the_url(client: TestClient, organization: int) -> None:
    # Given two issues and a comment on the first
    project = create_project(client, organization, "Website")
    source = create_issue(client, project, "Homepage")
    other = create_issue(client, project, "Documentation")
    comments = f"/v1/issues/{source}/comments"
    created = client.post(comments, json={"body": "Please review."})
    assert created.status_code == 201
    comment = created.json()

    # When the same comment ID appears in the other issue's URL
    wrong_url = f"/v1/issues/{other}/comments/{comment['id']}"

    # Then reads and mutations through the wrong issue return 404
    assert client.get(f"/v1/issues/{other}/comments").json() == []
    assert client.get(wrong_url).status_code == 404
    assert client.patch(wrong_url, json={"body": "Changed"}).status_code == 404
    assert client.delete(wrong_url).status_code == 404
    assert client.get(comments).json() == [comment]


def test_comments_require_an_existing_issue(client: TestClient) -> None:
    # Given an issue ID that has never existed
    url = "/v1/issues/999999999/comments"

    # When a client lists and creates comments for that issue
    listed = client.get(url)
    created = client.post(url, json={"body": "Please review."})

    # Then both operations return 404
    assert listed.status_code == 404
    assert created.status_code == 404


def test_linking_issues_persists_project_link_type_and_comment(
    client: TestClient, organization: int, postgres: PostgresContainer
) -> None:
    # Given two issues in a newly created project
    project = create_project(client, organization, "Website")
    source = create_issue(client, project, "Homepage")
    target = create_issue(client, project, "Documentation")

    # When the first issue is linked to the second
    response = client.post(
        f"/v1/issues/{source}/links",
        json={"targetIssueId": target, "linkType": "relates_to", "comment": "Same release"},
    )

    # Then the API returns 201 and the directed link is persisted
    assert response.status_code == 201, response.text
    exit_code, output = postgres.exec(
        [
            "psql",
            "--username",
            postgres.username,
            "--dbname",
            postgres.dbname,
            "--tuples-only",
            "--no-align",
            "--command",
            "SELECT l.project_id, l.source_issue_id, l.target_issue_id, t.name, l.comment "
            "FROM issue_links l JOIN project_issue_link_types t ON t.id = l.link_type_id "
            f"WHERE l.source_issue_id = '{source}'",
        ]
    )
    assert exit_code == 0, output.decode()
    assert output.decode().strip() == f"{project}|{source}|{target}|relates_to|Same release"


def test_linking_rejects_invalid_relationships(client: TestClient, organization: int) -> None:
    # Given two issues in one project and another issue in a different project
    project = create_project(client, organization, "Website")
    source = create_issue(client, project, "Homepage")
    target = create_issue(client, project, "Documentation")
    other_project = create_project(client, organization, "Billing")
    other = create_issue(client, other_project, "Invoices")
    url = f"/v1/issues/{source}/links"
    body = {"linkType": "relates_to", "comment": "Same release"}

    # When a client attempts to create inconsistent links
    missing = client.post(url, json={**body, "targetIssueId": 999_999_999})
    self_link = client.post(url, json={**body, "targetIssueId": source})
    cross_project = client.post(url, json={**body, "targetIssueId": other})
    unknown_type = client.post(url, json={**body, "targetIssueId": target, "linkType": "unknown"})

    # Then the missing issue and invalid relationships are rejected explicitly
    assert missing.status_code == 404
    assert self_link.status_code == 422
    assert cross_project.status_code == 422
    assert unknown_type.status_code == 422
