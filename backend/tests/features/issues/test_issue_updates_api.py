import json
import socket
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

import httpx
import pytest
from fastapi.testclient import TestClient
from testcontainers.community.postgres import PostgresContainer

PREFIX = "/v1"


@contextmanager
def run_replica(socket_path: Path) -> Iterator[httpx.Client]:
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "tasksnipper_api.app:create_app",
            "--factory",
            "--uds",
            str(socket_path),
            "--log-level",
            "warning",
        ]
    )
    try:
        deadline = monotonic() + 10
        while monotonic() < deadline:
            if process.poll() is not None:
                pytest.fail(f"API replica exited with status {process.returncode}")
            if socket_path.exists():
                with socket.socket(socket.AF_UNIX) as listener:
                    try:
                        listener.connect(str(socket_path))
                    except ConnectionRefusedError:
                        pass
                    else:
                        break
            sleep(0.025)
        else:
            pytest.fail("API replica did not start")

        transport = httpx.HTTPTransport(uds=str(socket_path))
        with httpx.Client(
            base_url="http://tasksnipper",
            transport=transport,
            timeout=3.0,
            headers={"X-CSRF-Protection": "1"},
        ) as client:
            yield client
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            pytest.fail("API replica did not shut down")


@pytest.fixture
def replicas(
    postgres: PostgresContainer,
    monkeypatch: pytest.MonkeyPatch,
    client: TestClient,
    bootstrap_invitation: Callable[[int, str, int | None], str],
) -> Iterator[tuple[httpx.Client, httpx.Client]]:
    monkeypatch.setenv("DATABASE_URL", postgres.get_connection_url())
    monkeypatch.setenv("AUTH_SECURE_COOKIE", "false")
    seed = client.post(f"{PREFIX}/organizations", json={"title": "Replica test bootstrap"})
    org = seed.raise_for_status().json()["id"]
    invite = bootstrap_invitation(org, f"replicas-{org}@example.com", None)
    with TemporaryDirectory(prefix="tasksnipper-replicas-") as directory:
        root = Path(directory)
        with run_replica(root / "first.sock") as first, run_replica(root / "second.sock") as second:
            first.post(
                f"{PREFIX}/auth/invitations/accept",
                json={
                    "token": invite,
                    "name": "Replica test",
                    "password": "a replica test password",
                },
            ).raise_for_status()
            cookie = first.cookies["tasksnipper_session"]
            second.cookies.set("tasksnipper_session", cookie)
            assert second.get(f"{PREFIX}/auth/me").status_code == 200
            yield first, second


def create_project(api: httpx.Client, title: str) -> tuple[int, int]:
    organization = api.post(f"{PREFIX}/organizations", json={"title": title})
    assert organization.status_code == 201, organization.text
    organization_id = organization.json()["id"]
    project = api.post(
        f"{PREFIX}/projects", json={"organizationId": organization_id, "title": title}
    )
    assert project.status_code == 201, project.text
    return organization_id, project.json()["id"]


def create_issue(api: httpx.Client, project_id: int, title: str) -> dict[str, str | int]:
    issue = api.post(
        f"{PREFIX}/issues",
        json={"projectId": project_id, "title": title, "description": "Details"},
    )
    assert issue.status_code == 201, issue.text
    return issue.json()


def next_event(lines: Iterator[str]) -> tuple[str, dict[str, str | int]]:
    event_type = ""
    data = ""
    for line in lines:
        if line.startswith("event: "):
            event_type = line.removeprefix("event: ")
        elif line.startswith("data: "):
            data = line.removeprefix("data: ")
        elif not line and event_type and data:
            return event_type, json.loads(data)
    pytest.fail("SSE connection closed before the expected event")


def test_issue_changes_are_streamed_to_another_replica(
    replicas: tuple[httpx.Client, httpx.Client],
) -> None:
    # Given two API replicas and a subscription to one organization on the second replica
    writer, reader = replicas
    organization_id, project_id = create_project(writer, "Design")
    _, other_project_id = create_project(writer, "Operations")
    path = f"{PREFIX}/organizations/{organization_id}/issues/events"
    with reader.stream("GET", path) as stream:
        assert stream.status_code == 200
        assert stream.headers["content-type"].startswith("text/event-stream")
        lines = stream.iter_lines()
        assert next_event(lines) == ("ready", {})

        # When the first replica writes changes in both organizations
        create_issue(writer, other_project_id, "Private to another organization")
        issue = create_issue(writer, project_id, "Homepage")
        issue_path = f"{PREFIX}/issues/{issue['id']}"
        assert writer.patch(issue_path, json={"title": "Landing page"}).status_code == 200
        assert (
            writer.patch(f"{issue_path}/status", json={"status": "in_progress"}).status_code == 200
        )
        assert writer.delete(issue_path).status_code == 204

        # Then the second replica forwards the committed changes for the subscribed organization
        event_ids: set[str] = set()
        for expected in ("issue.created", "issue.updated", "issue.updated", "issue.deleted"):
            event_type, event = next_event(lines)
            assert event_type == event["eventType"] == expected
            assert event["organizationId"] == organization_id
            assert event["projectId"] == project_id
            assert event["issueId"] == issue["id"]
            assert event["occurredAt"]
            assert "audience" not in event
            event_id = event["eventId"]
            assert isinstance(event_id, str)
            event_ids.add(event_id)
        assert len(event_ids) == 4


def test_issue_change_remains_in_outbox_without_an_sse_subscriber(
    replicas: tuple[httpx.Client, httpx.Client], postgres: PostgresContainer
) -> None:
    # Given an organization with no active SSE subscribers
    writer, reader = replicas
    organization_id, project_id = create_project(writer, "Support")

    # When a task is created while its subscribers are offline
    issue = create_issue(writer, project_id, "Investigate")

    # Then another consumer can still find the event in PostgreSQL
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
            "SELECT event_type, payload->>'issueId' FROM outbox_events",
        ]
    )
    assert exit_code == 0, output.decode()
    assert f"issue.created|{issue['id']}" in output.decode().splitlines()

    # And a reconnecting browser can read the current state from either replica
    with reader.stream("GET", f"{PREFIX}/organizations/{organization_id}/issues/events") as stream:
        lines = stream.iter_lines()
        assert next_event(lines) == ("ready", {})

        # When the listener is given only the ID of a recorded event
        issue_id = int(issue["id"])
        exit_code, output = postgres.exec(
            [
                "psql",
                "--username",
                postgres.username,
                "--dbname",
                postgres.dbname,
                "--command",
                "SELECT pg_notify('issue_updates', event_id::text) FROM outbox_events "
                f"WHERE payload->>'issueId' = '{issue_id}'",
            ]
        )
        assert exit_code == 0, output.decode()

        # Then the SSE consumer loads and forwards the stored event
        event_type, event = next_event(lines)
        assert event_type == "issue.created"
        assert event["issueId"] == issue["id"]

    snapshot = reader.get(f"{PREFIX}/issues", params={"projectId": project_id})
    assert snapshot.status_code == 200
    assert snapshot.json()["items"] == [issue]


def test_issue_and_event_roll_back_together(
    replicas: tuple[httpx.Client, httpx.Client], postgres: PostgresContainer
) -> None:
    # Given a database that temporarily rejects new issue events
    writer, reader = replicas
    _, project_id = create_project(writer, "Quality")
    command = [
        "psql",
        "--username",
        postgres.username,
        "--dbname",
        postgres.dbname,
        "--set",
        "ON_ERROR_STOP=1",
        "--command",
    ]
    exit_code, output = postgres.exec(
        [
            *command,
            "ALTER TABLE outbox_events ADD CONSTRAINT reject_issue_creation_for_test "
            "CHECK (event_type <> 'issue.created') NOT VALID",
        ]
    )
    assert exit_code == 0, output.decode()

    try:
        # When the API tries to create an issue and record its event
        response = writer.post(
            f"{PREFIX}/issues",
            json={"projectId": project_id, "title": "Roll back", "description": "Details"},
        )
        assert response.status_code == 500

        # Then neither the issue nor an event for its project was committed
        snapshot = reader.get(f"{PREFIX}/issues", params={"projectId": project_id})
        assert snapshot.status_code == 200
        assert snapshot.json()["items"] == []
        exit_code, output = postgres.exec(
            [
                *command,
                "SELECT payload->>'projectId' FROM outbox_events",
            ]
        )
        assert exit_code == 0, output.decode()
        assert str(project_id) not in output.decode().splitlines()
    finally:
        exit_code, output = postgres.exec(
            [
                *command,
                "ALTER TABLE outbox_events DROP CONSTRAINT reject_issue_creation_for_test",
            ]
        )
        assert exit_code == 0, output.decode()
