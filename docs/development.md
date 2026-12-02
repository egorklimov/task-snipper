# Development practices

* API-First approach: first check docs with descriptions -> openapi/asyncapi -> bdd tests based on pytest and httpx. No unit tests for now.
* Readable code and separation of concerns
* Low contextual complexity of code, code should be understandable without any difficult comments and links to the chats
* Complete zero backward compatibility - no artifacts of previous version, migrations can be changed inplace, with database reset and so on.
* pydantic + fastapi
* Type hints, ruff and pyright
* Package by feature approach with SOA like implementation inside
* File size limit is around 200 lines, if more it should be justified and highighted during the review

## Persistence

Use SQLAlchemy 2 with `asyncpg`, declarative row mappings, and explicit
`select`, `insert`, `update`, and `delete` statements. Use `RETURNING`
to read database-generated IDs and values as part of the write. A use case
that spans features, such as ingestion, passes the same `AsyncSession` to
their services and commits at the transaction boundary.

Flyway applies versioned SQL from `migrations/` before the API starts.
The integration suite applies the same migrations to a fresh PostgreSQL
container.

Keep SQLAlchemy table mappings, including job and idempotency tables, in
domain modules under `tasksnipper_api.tables`. Put queries and transaction
logic in feature repositories or query modules. Tagging uses shared
mappings for joins and row locks within one transaction.

### Cross-feature reports

Analytics owns its report queries. The project summary joins projects and
issues, and employee activity joins users, issues, and comments. Each
calculation sends one SQL statement to PostgreSQL for filtering, joins,
and aggregation. Analytics receives aggregated rows. Fetching each dataset
through a separate service call would add database round trips and move
the joins into Python.

The shared mappings describe tables and columns. Use the owning feature's
service when a use case needs its business rules, such as creating an issue
or checking project access. Analytics applies its own report filters and
keeps the organization scope explicit in each query. Import Linter checks
Python imports. Review the joins and organization filters in cross-feature
queries when changing a shared table.

## Local checks

`make lint` runs Ruff and Import Linter using the existing
virtual environment. Set it up once with `uv sync --locked`. On Python 3.15,
a fresh install needs a C compiler to build the transitive `zstandard`
dependency. The checks run directly without Docker.

```sh
uv run --no-sync ruff check .
uv run --no-sync lint-imports --no-cache --no-logo
```

Features import public `models`, `service`, or `authorization` modules from
other features. Import Linter's `independence` contract applies this rule
to every feature under `tasksnipper_api.features`. The `acyclic_siblings`
contract checks dependencies between sibling modules and packages
throughout `tasksnipper_api`, including imports through public modules.
Ruff's `C901` limits cyclomatic complexity to 14 per function.

## API startup settings

`create_app(settings)` uses the supplied settings. The application factory loads
settings itself when called without them. The source order is constructor arguments,
environment, `.env`, file secrets, then TOML.

The API dispatches analytics, import, tagging, and embedding work by default.
Set `run_dispatchers = false` under `[runtime]` in TOML, or set `RUNTIME_RUN_DISPATCHERS=false` in the
environment, to stop dispatching from this process. Restart the API to apply
the setting. Requests still persist jobs. An enabled replica can dispatch them,
or dispatch can resume after restarting with the flag enabled. Each API process
still runs its own SSE listeners.

Tagging and embedding dispatch also respect their feature settings.
`TAGGING_ENABLED=false` stops publishing tagging jobs. Issue writes continue
recording them for later dispatch when the project has an allowlist. SSE listeners retain their existing
reconnection behavior. An unexpected exit from an API background loop is logged
with its task name. Shutdown cancels the loops and closes their resources.
