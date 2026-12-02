import asyncio
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.community.postgres import PostgresContainer
from testcontainers.core.container import DockerContainer
from testcontainers.core.image import DockerImage
from testcontainers.core.network import Network

from tasksnipper_api.app import create_app
from tasksnipper_api.features.auth.service import AuthService
from tasksnipper_api.settings import AuthSettings


@pytest.fixture(scope="session")
def postgres() -> Iterator[PostgresContainer]:
    project_root = Path(__file__).resolve().parents[1]
    with (
        DockerImage(project_root / "postgres", tag="tasksnipper-postgres-vector:pytest") as image,
        Network() as network,
        (
            PostgresContainer(
                str(image),
                username="test",
                password="test",
                dbname="tasksnipper",
                driver="asyncpg",
            )
            .with_network(network)
            .with_network_aliases("postgres")
        ) as database,
    ):
        flyway = (
            DockerContainer("flyway/flyway:11.17.2-alpine")
            .with_network(network)
            .with_volume_mapping(project_root / "flyway.toml", "/flyway/project/flyway.toml")
            .with_volume_mapping(project_root / "migrations", "/flyway/project/migrations")
            .with_env("FLYWAY_URL", f"jdbc:postgresql://postgres:{database.port}/{database.dbname}")
            .with_env("FLYWAY_USER", database.username)
            .with_env("FLYWAY_PASSWORD", database.password)
            .with_command("-workingDirectory=/flyway/project migrate")
        )
        with flyway:
            if flyway.wait() != 0:
                stdout, stderr = flyway.get_logs()
                pytest.fail(
                    f"Flyway migration failed:\n{(stdout + stderr).decode(errors='replace')}"
                )

        yield database


@pytest.fixture(scope="session")
def integration_client(postgres: PostgresContainer) -> Iterator[TestClient]:
    with pytest.MonkeyPatch.context() as env:
        env.setenv("DATABASE_URL", postgres.get_connection_url())
        env.setenv("RUNTIME_RUN_DISPATCHERS", "false")
        app = create_app(authentication_required=False)

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def client(postgres: PostgresContainer, integration_client: TestClient) -> TestClient:
    exit_code, output = postgres.exec(
        [
            "psql",
            "--username",
            postgres.username,
            "--dbname",
            postgres.dbname,
            "--set",
            "ON_ERROR_STOP=1",
            "--command",
            "TRUNCATE outbox_events, organization_create_requests, "
            "project_create_requests, user_create_requests, organizations, auth_accounts CASCADE",
        ]
    )
    if exit_code != 0:
        pytest.fail(f"Test database reset failed:\n{output.decode(errors='replace')}")
    return integration_client


@pytest.fixture
def bootstrap_invitation(postgres: PostgresContainer) -> Callable[[int, str, int | None], str]:
    def issue(organization_id: int, email: str, user_id: int | None) -> str:
        async def create() -> str:
            engine = create_async_engine(postgres.get_connection_url())
            try:
                service = AuthService.from_engine(engine, AuthSettings())
                _, token = await service.invite(
                    organization_id,
                    email,
                    "admin",
                    invited_by=None,
                    target=user_id,
                )
                return token
            finally:
                await engine.dispose()

        return asyncio.run(create())

    return issue
