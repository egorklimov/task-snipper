# How analytics reports run

In an embedded Quartz setup, the Spring process hosts the scheduler and executes jobs. Quartz can keep its triggers in the application's database. In TaskSnipper, FastAPI accepts report requests, PostgreSQL records the work, Redis delivers messages, and a separate Dramatiq process executes the reports. The current flow starts on demand. [Recurring reports](002_issue_analytics.md#2-schedule-a-recurring-report) describe a future trigger for the same user-facing flow.

## From HTTP request to report

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as Uvicorn + FastAPI
    participant PG as PostgreSQL
    participant R as Redis
    participant W as Dramatiq worker
    UI->>API: POST a report request
    API->>PG: Commit queued report and filters
    API-->>UI: 202 Accepted with report ID and Location
    API->>PG: Dispatcher claims an unpublished report
    API->>R: Enqueue actor name and report ID
    API->>PG: Record successful publication
    R-->>W: Deliver message to the worker
    W->>PG: Mark running and execute the report query
    W->>PG: Commit result, outbox event, and NOTIFY
    PG-->>API: Notify every listening API replica
    API-->>UI: SSE report ready
    UI->>API: GET report details
    API-->>UI: Report JSON
```

1. The POST awaits the PostgreSQL commit, then returns `202`. The report row contains the ID, type, and filters. It stays eligible for dispatch while Redis is unavailable.
2. Each API process runs a dispatcher. It polls PostgreSQL and uses `FOR UPDATE SKIP LOCKED` so replicas can claim different rows. It sets `dispatched_at` after publishing to Redis. A crash between publication and the database commit can cause a second delivery.
3. The worker loads the report by ID, selects the appropriate SQL calculation, and saves the result and readiness event in one transaction. A row lock and terminal status check make duplicate deliveries safe. Dramatiq retries a failed calculation. A separate failure handler stores `failed` when retries are exhausted. [Dramatiq retries](https://dramatiq.io/guide.html#message-retries)
4. A PostgreSQL notification carries only the outbox event ID. Each API replica reads the committed event and forwards it to its local SSE subscribers. After a reconnect, the browser reads the latest state through REST. Completed report details use Redis cache-aside with a PostgreSQL fallback. [PostgreSQL NOTIFY](https://www.postgresql.org/docs/16/sql-notify.html) · [SSE contract](spec/asyncapi.yaml)

## ASGI, threads, and processes

- **HTTP process.** Uvicorn accepts network connections and calls FastAPI through ASGI. Request handlers and SSE streams are coroutines on the API event loop. While one coroutine awaits PostgreSQL or a stream update, the loop can serve other requests. FastAPI's lifespan starts the dispatcher and the PostgreSQL listeners once per API process. The dispatcher uses `asyncio.to_thread` for Dramatiq's synchronous Redis publish call. [ASGI specification](https://asgi.readthedocs.io/en/latest/specs/main.html) · [asyncio.to_thread](https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread)
- **Worker process.** Compose runs Dramatiq with one worker process and two worker threads. Its `AsyncIO` middleware adds a thread with an event loop for async actors. Each worker thread waits for its actor to finish before handling another message, so up to two reports are in flight per worker process. PostgreSQL does the aggregation. The actors await the database through asyncpg. [Dramatiq AsyncIO actors](https://dramatiq.io/cookbook.html#asyncio-actors)
- **Concurrency limits.** In GIL-enabled CPython, one thread per process executes Python bytecode at a time. Processes can run CPU-bound Python code on different cores. Here the main limit for calculations is how many concurrent queries PostgreSQL should handle. The worker has its own bounded pool and statement timeout. Its connections have a distinct `application_name` in `pg_stat_activity`. [Python threading](https://docs.python.org/3/library/threading.html#gil-and-performance-considerations) · [Service settings](../README.md#service-configuration)

The API and worker share a Python package and container image. Uvicorn starts `tasksnipper_api.app:create_app`. Dramatiq imports `analytics.jobs:broker`, which registers the actors. The worker imports report queries and persistence code directly and runs without an ASGI server. Both process types can therefore share the report model and be deployed or scaled independently.

## Kubernetes layout

| Component | Kubernetes shape |
| --- | --- |
| API and SSE | An API Deployment with a Service and an Ingress or Gateway. The proxy streams SSE responses to the browser. |
| Report worker | A separate Deployment using the API image with the Dramatiq command. Scale worker replicas against queue backlog and PostgreSQL capacity. |
| PostgreSQL and Redis | Shared endpoints for the API and worker. Redis queue state needs persistence. |
| Flyway | A Job that applies the schema before the API and worker roll out. |
| Settings | Pass pool sizes and timeouts through environment variables or a mounted TOML file. Use Secrets for connection credentials. |

Multiple API pods coordinate through PostgreSQL row locks and each keeps its own SSE listeners. Multiple worker pods consume the same Redis queue. Budget database connections across all API and worker processes, including the two long-lived PostgreSQL listener connections in each API process. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) · [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/)
