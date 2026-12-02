# <img src="frontend/public/brand/wombat-notebook.png" width="20" height="20" alt="" /> TaskSnipper

TaskSnipper is a full-stack development kata. It starts with an issue tracker and uses it to explore durable background work, tenant authorization, semantic search, and an AI assistant.

## Demo

![TaskSnipper demo showing sign-in, issues, analytics, YouTrack failover, auto-tagging, search indexing, assistant chat, and reader permissions](docs/assets/demo.gif)

## Features

- **Issue tracking** with organizations, projects, issues, comments, and links. Server-side sessions and RBAC scope access to organization data.
  - **Backend.** A modular monolith organized by feature. FastAPI serves the HTTP API, Pydantic validates data, and pydantic-settings loads typed configuration.
  - **Frontend.** TypeScript, React, and Tailwind CSS.
  - **API first.** OpenAPI defines the HTTP contract. The backend generates Pydantic transport models, FastAPI routes, and service protocols. The frontend generates a typed SDK. Both can work against the same contract in parallel, and generation checks catch drift. [API contracts](docs/spec/README.md)
  - **Database.** PostgreSQL with SQLAlchemy’s async connection pools and the asyncpg driver. Flyway applies versioned SQL migrations before the API starts.
- **Background analytics** with Dramatiq and Redis. Organization reports publish status updates over SSE.
- **Durable imports** with Temporal, using HTTP and gRPC tracker simulators. Redis shares each provider’s rate limit across workers. YouTrack retries transient errors with capped exponential backoff and jitter. A shared circuit breaker sends requests to a fallback replica when the primary is unhealthy. [YouTrack failover](docs/008_organization_ingestion.md#youtrack-failover)
- **Auto-tagging.** A Temporal activity runs Ollama’s `qwen3:1.7b` for multi-label classification. A JSON Schema restricts the model’s output to the project’s allowed tags. [Auto-tagging](docs/006_issue_auto_tagging.md)
- **AI assistant.** LangGraph runs the chat loop with `qwen3:1.7b` via Ollama.
  - **ReAct loop.** Qwen uses each tool result to decide whether to call another tool or reply. LangGraph checkpoints the conversation in PostgreSQL.
  - **Tools.** MCP tools let the assistant find issues, summarize project progress, and draft new issues.
  - **Guardrails.** Each turn has a tool-call limit. Tools enforce workspace permissions, and issue creation requires explicit user confirmation. [Assistant architecture](docs/007_issue_assistant.md#transport-and-execution)
- **RAG.** The assistant retrieves relevant issues from pgvector using Ollama’s `qwen3-embedding:0.6b`. PostgreSQL stores indexing jobs alongside issue changes. Temporal builds embeddings in the background, retries failures, and catches up on missing vectors.
- **Observability** with OpenTelemetry traces, metrics, and structured OTLP logs. Selected browser actions carry trace context into FastAPI.

## Development and testing

Write the user scenario and its invariants in Markdown. Define the HTTP contract
in OpenAPI and generate the FastAPI routes and TypeScript SDK. Write the
Given–When–Then behavioral tests, then implement the feature.

- **Backend.** Pytest exercises the API against disposable PostgreSQL with
  pgvector and Flyway migrations through Testcontainers. [Backend tests](backend/README.md#testing)
- **Frontend.** Playwright covers desktop and mobile user flows, with an
  optional sign-in check against the local API. [Frontend checks](frontend/README.md#checks)
- **Contracts.** Redocly validates OpenAPI and checks bundle drift. For an
  optional focused run, use `make test-contract` from `backend/`. Schemathesis
  generates requests from the bundle to catch edge cases such as unexpected
  status codes and server errors. [API contracts](docs/spec/README.md)

## Repository layout

| Directory | Contents |
| --- | --- |
| [backend](backend/) | FastAPI vertical slices, Python workers, Flyway migrations, and behavioral tests. |
| [frontend](frontend/) | React, TypeScript, Tailwind, and the generated Fetch SDK. |
| [docs/spec](docs/spec/) | Grouped OpenAPI and AsyncAPI contracts, Redocly validation, and the OpenAPI bundle. |
| [docs](docs/) | Feature designs and development notes. |
| [local](local/) | Docker Compose, synthetic data, mock trackers, and the OTLP collector configuration. |


## Run locally

From the repository root, start the stack and load the synthetic data. Compose builds the frontend and backend images, runs Flyway, and starts two FastAPI replicas.

```sh
docker compose -f local/compose.yaml up --build -d
docker compose -f local/compose.yaml exec -T db psql -X -v ON_ERROR_STOP=1 -U tasksnipper -d tasksnipper < local/demo-seed.sql
docker compose -f local/compose.yaml exec -T api python - < local/demo-rbac-seed.py
```

Open [the app](http://127.0.0.1:8080) or [the API docs](http://127.0.0.1:8080/docs). The role-based demo accounts use `pass`. Lord Overlord uses `tasksnipper-demo`.

| Demo login | Example |
| --- | --- |
| `lordoverlord@deepstate.com` | Administer every organization on the local stand. Rerun the RBAC seed after adding or importing organizations. |
| `admin@org-1.com` | Browse Demo Workspace Alpha and open both RBAC Lab projects. |
| `editor@org-1.com` | Edit **Restricted review** in **RBAC Lab / Shared**. |
| `reader@org-1.com` | Read **Restricted review** with read-only access. |
| `admin@org-2.com` | Browse Demo Workspace Beta with a separate membership. |
| `reader@org-2.com` | Browse the shared project in Demo Workspace Beta. This account's Alpha membership was revoked. |
| `admin@org-3.com` | Administer Demo Workspace Gamma. |

### Optional profiles

**AI features.** Compose starts Ollama and pulls the chat and tagging model (`qwen3:1.7b`) and the embeddings model (`qwen3-embedding:0.6b`). The first run downloads the model weights to a persistent local volume. Use `ASSISTANT_CHAT_MODEL`, `TAGGING_MODEL`, and `ASSISTANT_EMBEDDING_MODEL` to override the defaults.

```sh
ASSISTANT_ENABLED=true TAGGING_ENABLED=true docker compose -f local/compose.yaml --profile assistant --profile tagging up --build -d
```

**Imports.** Start Temporal and the mock trackers. Select **Import Sandbox** as a source to try importing an organization with no corresponding seeded tasks.

```sh
docker compose -f local/compose.yaml --profile ingestion up --build -d
```

**Telemetry.** Start the OTLP collector and enable export. See the [observability guide](docs/004_observability.md).

```sh
TASKSNIPPER_BROWSER_OTEL_ENABLED=true OTEL_SDK_DISABLED=false docker compose -f local/compose.yaml --profile observability up --build -d
```
