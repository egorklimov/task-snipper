# 002 Issue analytics

Organization admins want to understand how work moves through their projects. Start with an on-demand report, then add scheduled runs.

## 1. Run an on-demand report

As an organization admin, I want to see how many issues were opened and how many are currently closed across my organization for a creation date range, with optional project filters, so I can review the team's workload.

- Submit a date range and optional project filters for the selected organization. The API validates the input and scope, durably accepts the work, and returns `202 Accepted` with a report ID and a `Location` header before report generation finishes. [HTTP 202](https://www.rfc-editor.org/rfc/rfc9110.html#name-202-accepted)
- The status endpoint reports `queued`, `running`, `succeeded`, or `failed`. A successful response includes the report result. A failed operation exposes a short reason suitable for the UI. The status and result can be read through either API replica.
- Retrying the submission with the same `Idempotency-Key` and input returns the same operation. Reusing the key for different input in the same scope returns `409 Conflict`.
- Given a stopped worker, the API still accepts work if it can record it durably. When the worker starts, the accepted report completes. Repeated delivery produces one result per operation.

### Report types

| Type | What the report shows |
| --- | --- |
| `project_summary` | One row per selected project, with issues created in the period and how many of those issues are currently `done` or `closed`. Omitting the project filter covers the organization. |
| `employee_activity` | One row per person in the organization, with issues they created and distinct issues they commented on during the period. Tasks use `issues.created_at` and comments use `issue_comments.created_at`. |

For the demo, the employee activity index can sum the two counts and display both inputs. The current schema records issue creators and comment authors. Measuring who closed an issue requires tracking the actor on status changes.

Use `reportType` in the request, report list, and report details. Each result has its own schema and a `reportType` discriminator so the UI can pick the table to render. Both reports use the same operation lifecycle and SSE readiness event.

### Process both types with Dramatiq

Give each report type a package under `features/organizations/analytics`: `project_summary` and `employee_activity`. Keep the actor and its calculation together in each package. The worker imports `analytics.jobs` to register both actors on the same Redis-backed queue. Each actor receives a report ID. The parent package owns the shared API, report status, persistence, and SSE publication.

Check how an accepted operation survives a crash between recording it in PostgreSQL and publishing to Redis, and how redelivery behaves if a worker exits after saving the result. [Dramatiq Redis broker](https://dramatiq.io/guide.html#redis-broker) · [Dramatiq best practices](https://dramatiq.io/best_practices.html#retriable-actors)

The worker pool defaults to two PostgreSQL connections per process with zero overflow in the service configuration. Set the limit with ANALYTICS_DB_POOL_SIZE and the per-statement timeout with ANALYTICS_STATEMENT_TIMEOUT_MS (default 15000). Filter pg_stat_activity by application_name = 'tasksnipper-analytics-worker' to inspect those sessions. The worker still writes to the primary to commit the report and its event together. API and analytics share the primary database's compute and I/O. [SQLAlchemy connection pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html) · [PostgreSQL activity view](https://www.postgresql.org/docs/16/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW)

See [how analytics reports run](analytics-runtime.md) for the process and deployment layout.
The development guide explains [why reports query shared mappings](development.md#cross-feature-reports).

### Cache completed reports with Redis

Use cache-aside on the report detail endpoint. PostgreSQL stores the report and its status. For a breaking change to cached JSON, increment the key version and let older entries expire. [Redis cache-aside](https://redis.io/docs/latest/develop/use-cases/cache-aside/)

- After checking the organization scope, look for the report under `cache:analytics:report:v1:{organizationId}:{reportId}`. On a cache miss, read from PostgreSQL and cache the response with a TTL if the report succeeded.
- Keep report lists and pending or failed statuses on PostgreSQL. Each new run gets its own report ID and a fresh snapshot. If the cache is unavailable, serve the saved report from PostgreSQL.
- Redis owns two kinds of keys here. Dramatiq manages its broker keys under the configured namespace. TaskSnipper manages the report cache keys, with a configurable TTL of 300 seconds by default and JSON matching the current report detail contract.
- To exercise the shared cache, open a finished report through one API replica and confirm a cache hit when opening it through the other. After the key expires, the next read reloads the saved report.

## UI story

As an organization admin, I want to request a report, keep working, and open it when it is ready.

1. Open **Analytics** for the selected organization. The page lists reports from newest to oldest with their date range, project filter, and status. Opening a ready report shows the issue counts and when they were calculated.
2. Select a creation date range and any project filters, then click **Generate report**. The UI adds the accepted report to the list and checks its status while it is visible and pending. Retrying the same submission reuses its idempotency key. If generation fails, show the returned reason.
3. Subscribe to analytics events for the selected organization while its workspace is open. When `organization.analytics.report.ready` arrives, refresh the matching report through REST. If its detail view is open, show the result there. Otherwise, show a notification with an **Open report** action if this browser has yet to display the result. Repeated events for the same report leave a single notification.
4. Mark a report as viewed in browser storage after its result is displayed. On reconnect, refresh the report list or any open report from REST. A report that finished while the browser was disconnected is available when the user returns to Analytics.

[REST contract](spec/openapi.yaml) · [SSE contract](spec/asyncapi.yaml)

## 2. Schedule a recurring report

As an organization admin, I want to configure a weekly report for selected projects, so the latest summary is ready before our review.

- Configure the project scope, report time zone, and weekly run time. Each run covers the previous calendar week in that time zone and appears alongside manual runs.
- Allow the admin to pause future runs. If a previous run of that schedule is still active, skip the next occurrence. Start with the on-demand report before adding a schedule. [Temporal Python Schedules](https://docs.temporal.io/develop/python/workflows)

## Follow-up exercises

- [External issue sources](005_external_issue_sources.md) covers HTTP clients, shared rate limits, and Temporal workflows.
- [Security](003_security.md) covers OIDC, OAuth, and tenant-scoped RBAC.
- [Observability](004_observability.md) covers trace context, logs, and metrics for asynchronous operations.
