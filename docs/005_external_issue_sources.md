# 005 External issue sources

## Compare issues across two trackers

As an organization admin, I want a report that includes issues from two connected trackers, so I can compare the workload across sources in one place.

- Use [mock-jira and mock-youtrack](../local/tracker-mocks/README.md) as the source trackers. Jira uses HTTP offset pagination and responds with `429 Retry-After` when its quota is exhausted. YouTrack uses gRPC cursor pagination and responds with `RESOURCE_EXHAUSTED` plus a retry delay in trailing metadata. Both have controls for latency and temporary failures.
- Fetch the two sources concurrently. Reuse pooled async HTTP clients within each worker, set request timeouts, and give retries an overall deadline. Show the counts per source. If retries for either source are exhausted, report which source failed and mark the operation as failed. [HTTPX async clients](https://www.python-httpx.org/async/#opening-and-closing-clients) · [HTTPX timeouts](https://www.python-httpx.org/advanced/timeouts/)
- Given two worker replicas using the same provider quota, concurrent reports stay within one shared limit for that provider account. For the exercise, try an atomic Redis limiter keyed by provider and account, with a permit for each outbound attempt. On quota exhaustion, wait for the delay supplied by the source within the operation deadline. The other provider can continue independently.
- Given Temporal has recorded the first fetch as complete, restarting a worker during the second fetch allows the report to complete without fetching the finished source again or publishing a duplicate report.

## Import an organization

As an organization admin, I want to choose an organization from a source tracker and import its users, projects, and issues into TaskSnipper.

- Read the organization's users first, then its projects and each project's issue pages. Use the source user IDs to resolve memberships, reporters, and assignees within that organization.
- Record the mapping from source IDs to TaskSnipper IDs so a retry can continue without creating duplicate records. The same people have matching demo email addresses across the two sources.
- Keep a shared outbound budget across Temporal worker replicas. Scope provider quotas by provider and account. Use a separate shared budget if the exercise also caps combined calls across both sources.

## Run the report in Temporal

Start the workflow from the API and return after durable acceptance. Keep external I/O in Activities and inspect how their retries and results appear in workflow history. [Temporal Python client](https://docs.temporal.io/develop/python/client/temporal-client) · [Temporal Tasks](https://docs.temporal.io/tasks)

### Optional Dramatiq handoff

The Dramatiq actor starts Temporal using a stable workflow ID derived from the operation ID. Retrying an ambiguous start must resolve to the same execution, including if it has already finished. Temporal owns the workflow and Activity retries after it has accepted the start.
