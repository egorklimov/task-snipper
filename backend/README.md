# TaskSnipper backend

The FastAPI application is organized by feature. Flyway manages the PostgreSQL schema. The [HTTP contract](../docs/spec/openapi.yaml) generates models, routes, and service protocols. The [event contract](../docs/spec/asyncapi.yaml) describes the SSE payloads.

## Testing

Run these commands from this directory with Python 3.15 and a C compiler and
headers for building dependencies. The API tests use Testcontainers and require Docker.

```sh
uv sync --locked
make lint
uv run --locked pytest
make test-contract
```

For HTTP contract changes, install the tooling in [docs/spec](../docs/spec/),
then run `make generate-openapi` and `make check-openapi`. Schemathesis covers
organization list, get, and create, plus project and issue operations, including
comments and links. The tests use the OpenAPI bundle and report generated case
counts. Behavioral tests use Given–When–Then scenarios for API workflows,
including sign-in, authorization, and background processing.

Run `make generate-ingestion-proto` after changing the [YouTrack mock protocol](../local/tracker-mocks/mock_youtrack.proto).

See the [local setup](../README.md) to start the full stack and the [development guide](../docs/development.md) for backend workflows.
