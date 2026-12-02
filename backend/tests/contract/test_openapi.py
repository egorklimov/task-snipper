from pathlib import Path

import pytest
import schemathesis
from fastapi.testclient import TestClient
from hypothesis import settings
from schemathesis import Case
from schemathesis.checks import not_a_server_error
from schemathesis.specs.openapi.checks import (
    content_type_conformance,
    response_headers_conformance,
    response_schema_conformance,
    status_code_conformance,
)

contract = Path(__file__).resolve().parents[3] / "docs" / "spec" / "openapi.bundle.yaml"
schema = (
    schemathesis.openapi.from_path(contract)
    .include(operation_id_regex=r"^(listOrganizations|getOrganization|createOrganization)$")
    .include(tag_regex=r"^(Projects|Issues|Issue Links|Issue Comments)$")
)
response_checks = [
    not_a_server_error,
    status_code_conformance,
    content_type_conformance,
    response_headers_conformance,
    response_schema_conformance,
]


@schema.parametrize()
@settings(max_examples=15, deadline=None)
def test_response_matches_contract(case: Case, integration_client: TestClient) -> None:
    request = case.as_transport_kwargs(base_url="http://testserver/v1")
    # This fixture exercises response conformance with application auth disabled.
    request.pop("cookies", None)
    if "data" in request:
        request["content"] = request.pop("data")
    response = integration_client.request(**request)
    case.validate_response(response, checks=response_checks)


@pytest.mark.parametrize(
    "path", ["/projects", "/issues", "/issues/{issueId}/links", "/issues/{issueId}/comments"]
)
def test_unreadable_json_matches_bad_request_contract(
    integration_client: TestClient, path: str
) -> None:
    # Given a JSON request whose body is encoded incorrectly
    body = b'{"value":"\xff"}'

    # When the client submits it
    response = integration_client.post(
        "/v1" + path.format(issueId=1), content=body, headers={"Content-Type": "application/json"}
    )

    # Then the parse error is reported as a documented bad request
    assert response.status_code == 400
    parameters = {"issueId": 1} if "{issueId}" in path else None
    case = schema[path]["POST"].Case(path_parameters=parameters)
    case.validate_response(response, checks=response_checks)


@pytest.mark.parametrize(
    ("method", "path", "issue_id", "payload", "status"),
    [
        ("POST", "/issues", 1, {"projectId": 1, "title": "Missing description"}, 422),
        ("GET", "/issues/{issueId}", 9007199254740992, None, 422),
        ("PATCH", "/issues/{issueId}", 9007199254740991, {"title": "New title"}, 404),
        ("PATCH", "/issues/{issueId}/status", 9007199254740991, {"status": "closed"}, 404),
    ],
)
def test_invalid_or_missing_issue_matches_error_contract(
    integration_client: TestClient,
    method: str,
    path: str,
    issue_id: int,
    payload: dict[str, int | str] | None,
    status: int,
) -> None:
    # Given an issue request with invalid fields or a reference to a missing issue
    url = "/v1" + path.format(issueId=issue_id)

    # When the client submits the request
    response = integration_client.request(method, url, json=payload)

    # Then the documented validation or not-found error is returned
    assert response.status_code == status
    parameters = {"issueId": issue_id} if "{issueId}" in path else None
    case = schema[path][method].Case(path_parameters=parameters)
    case.validate_response(response, checks=response_checks)
