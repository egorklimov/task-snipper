from collections.abc import Iterator
from os import environ
from pathlib import Path
from subprocess import Popen, TimeoutExpired
from sys import executable
from time import monotonic, sleep
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from testcontainers.community.postgres import PostgresContainer
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import LogMessageWaitStrategy

from tasksnipper_api.app import create_app


@pytest.fixture(scope="module")
def redis_url() -> Iterator[str]:
    with (
        DockerContainer("redis:8-alpine")
        .with_exposed_ports(6379)
        .waiting_for(LogMessageWaitStrategy("Ready to accept connections"))
    ) as redis:
        yield f"redis://{redis.get_container_host_ip()}:{redis.get_exposed_port(6379)}/0"


@pytest.fixture
def analytics_client(
    postgres: PostgresContainer,
    redis_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
    monkeypatch.setenv("DATABASE_URL", postgres.get_connection_url())
    monkeypatch.setenv("REDIS_URL", redis_url)
    with TestClient(create_app(authentication_required=False)) as client:
        yield client


@pytest.fixture
def start_worker() -> Iterator[Path]:
    yield Path(executable).with_name("dramatiq")


def test_analytics_dispatches_both_report_types_and_caches_only_success(
    analytics_client: TestClient,
    postgres: PostgresContainer,
    redis_url: str,
    start_worker: Path,
) -> None:
    # Given an organization with dated issues and repeated comments on the same issue.
    client = analytics_client
    organization = client.post("/v1/organizations", json={"title": "Analytics testing"})
    assert organization.status_code == 201
    org_id = organization.json()["id"]
    project = client.post("/v1/projects", json={"organizationId": org_id, "title": "Billing"})
    assert project.status_code == 201
    project_id = project.json()["id"]
    user = client.post(
        "/v1/users",
        json={
            "organizationId": org_id,
            "name": "Eden",
            "email": "eden@example.com",
            "accountType": "person",
        },
    )
    assert user.status_code == 201
    user_id = user.json()["id"]
    sql = f"""
        WITH added AS (
            INSERT INTO issues (project_id, organization_id, short_id, title, status, created_by,
                                created_at)
            VALUES ({project_id}, {org_id}, '1', 'First', 'done', {user_id}, '2026-11-01'),
                   ({project_id}, {org_id}, '2', 'Second', 'open', {user_id}, '2026-11-02'),
                   ({project_id}, {org_id}, '3', 'Late', 'closed', {user_id}, '2026-12-01')
            RETURNING id, short_id
        )
        INSERT INTO issue_comments (issue_id, author_id, body, created_at)
        SELECT added.id, {user_id}, 'Note ' || notes.id, '2026-11-03'
        FROM added CROSS JOIN generate_series(1, 2) AS notes(id)
        WHERE added.short_id = '1';
    """
    code, output = postgres.exec(
        [
            "psql",
            "-U",
            postgres.username,
            "-d",
            postgres.dbname,
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            sql,
        ]
    )
    assert code == 0, output

    # When the API accepts both reports while the queue has no running worker.
    reports_path = f"/v1/organizations/{org_id}/analytics/reports"
    period = {"createdFrom": "2026-11-01T00:00:00Z", "createdBefore": "2026-12-01T00:00:00Z"}
    headers = {"Idempotency-Key": str(uuid4())}
    summary = client.post(reports_path, json=period, headers=headers)
    employee = client.post(reports_path, json={**period, "reportType": "employee_activity"})
    assert summary.status_code == employee.status_code == 202, (summary.text, employee.text)
    assert client.post(reports_path, json=period, headers=headers).json() == summary.json()
    assert (
        client.post(
            reports_path,
            json={**period, "reportType": "employee_activity"},
            headers=headers,
        ).status_code
        == 409
    )
    assert (
        client.post(
            reports_path,
            json={**period, "reportType": "employee_activity", "projectIds": [project_id]},
        ).status_code
        == 422
    )
    summary_path, employee_path = summary.headers["Location"], employee.headers["Location"]
    assert client.get(summary_path).json()["status"] == "queued"
    summary_key = f"cache:analytics:report:v1:{org_id}:{summary.json()['reportId']}"

    # Then a real worker processes both actors and PostgreSQL stores each typed result.
    with Redis.from_url(redis_url) as cache:
        assert cache.get(summary_key) is None
        worker = Popen(
            [
                str(start_worker),
                "tasksnipper_api.features.organizations.analytics.jobs:broker",
                "--processes",
                "1",
                "--threads",
                "2",
            ],
            env=environ.copy(),
        )
        try:
            deadline = monotonic() + 15
            while monotonic() < deadline:
                assert worker.poll() is None
                summary_report = client.get(summary_path).json()
                employee_report = client.get(employee_path).json()
                statuses = {summary_report["status"], employee_report["status"]}
                assert "failed" not in statuses
                if statuses == {"succeeded"}:
                    break
                sleep(0.05)
            else:
                pytest.fail(f"Reports did not finish: {summary_report}, {employee_report}")

            project_result = summary_report["result"]
            assert project_result["reportType"] == "project_summary"
            assert project_result["projects"] == [
                {
                    "projectId": project_id,
                    "title": "Billing",
                    "issueCount": 2,
                    "closedIssueCount": 1,
                }
            ]
            employee_result = employee_report["result"]
            assert employee_result["reportType"] == "employee_activity"
            assert employee_result["employees"] == [
                {
                    "userId": user_id,
                    "name": "Eden",
                    "issuesCreated": 2,
                    "issuesCommentedOn": 1,
                    "activityIndex": 3,
                }
            ]
            assert 0 < cache.ttl(summary_key) <= 300
            cache.delete(summary_key)
            assert client.get(summary_path).json() == summary_report
            assert cache.get(summary_key) is not None
            response = client.get(f"{reports_path}?pageSize=1")
            assert response.status_code == 200
            assert response.json()["hasNext"]
            assert response.json()["items"][0]["reportType"] == "employee_activity"
        finally:
            worker.terminate()
            try:
                worker.wait(timeout=10)
            except TimeoutExpired:
                worker.kill()
                worker.wait()
