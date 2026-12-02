# 008 Organization ingestion with Temporal

As an organization admin, I want to import an organization from Jira or YouTrack
and choose where to put it in TaskSnipper.

## UI flow

1. Select a provider and browse its source organizations.
2. Choose **Create organization** or **Use existing organization**. For a new
   organization, the source name is the default. For an existing organization,
   select its TaskSnipper ID.
3. For an existing organization, show source projects from
   `GET /ingestion/sources/{provider}/organizations/{sourceOrganizationId}/projects`
   alongside TaskSnipper projects in the destination. Send selected pairs as
   `destination.projectMappings`, with `sourceProjectId` and `targetProjectId`.
4. Start the import. Keep the source and destination visible on the status page, along with its phase, counts, and outcome. Open the destination organization when the import succeeds.

REST lists source organizations, accepts a new import with `202` and `Location`,
and serves its status. The SSE channel is scoped to the import ID, which is
available before a new organization has been created. Use the event's phase and
counts to update the UI after pages are committed. During the issues phase,
show the issues processed and `issueProjectsCompleted` out of `projects`.
Read REST on each SSE `ready` event and after a terminal update to display the
destination or failure reason. [OpenAPI](spec/openapi.yaml) · [AsyncAPI](spec/asyncapi.yaml)

## Package and execution

`features/ingestion` owns the operation lifecycle and Temporal worker. Its
`jira` and `youtrack` packages handle source pagination, retries, and mapping
provider DTOs to shared ingestion types. Activities perform I/O. The workflow
orchestrates organization, users, projects, and issues in that order. [Temporal Workflow Definition](https://docs.temporal.io/workflow-definition)

An existing destination merges users by email within that organization.
Projects and issues reuse source ID mappings scoped to the target organization.
An explicit project pair links the source to the selected destination project,
retaining its TaskSnipper title and existing tasks. A source project with no
mapping creates a new project. The API validates target ownership before
accepting the import. The worker validates that the source projects exist and
checks for conflicting previously saved mappings before importing records.
Within a mapped project, an issue with the same reporter, title, and
description links to the existing task under the issue uniqueness rule. Each page commits independently.
If an import fails after writing data, retry into the same destination with a
new key to keep the data already imported. Retrying the POST with the same
key returns the original import.

Import Sandbox (`jira-sandbox` or `yt-sandbox`) is present only in the tracker fixtures. Choose
`create` to populate a new TaskSnipper organization from scratch.

API replicas and Temporal workers share one Redis request budget per provider
and account. An atomic Lua script spaces admissions evenly, with no burst.
For example, 15 requests per second gives one admission every 67 ms. A provider
quota response extends the cooldown for all callers using that budget. The
client retries that request once after the cooldown.
Compose persists Redis state in its AOF volume. The keys expire automatically.
Each import stores a workflow UUID with its numeric ID in PostgreSQL. Dispatch
retries reuse that identity, and activities check it before updating the job.
Provider payloads stay in Activities.

The local Temporal dev server is available through the Compose `ingestion`
profile. From the directory containing the Compose file, run

```sh
docker compose -f local/compose.yaml --profile ingestion up -d --build api ingestion-worker
```

The Temporal UI defaults to `http://localhost:8233`. Worker connections have
their own PostgreSQL pool, configured through `[ingestion_db]` and
`INGESTION_DB_*` environment variables.

## YouTrack failover

Each process keeps a gRPC channel per endpoint. In Compose, the primary is
`mock-youtrack` and the fallback is `mock-youtrack-fallback`.
A read that returns `UNAVAILABLE` or `DEADLINE_EXCEEDED` is retried up to three
total primary attempts with capped exponential backoff and jitter. Each
attempt draws from the same Redis quota. A quota response follows the
existing shared cooldown policy.

Three consecutive transient primary failures across the API and worker
replicas open the Redis circuit. Since this state is shared, further requests
immediately use the fallback. After the ten-second cooldown, Redis admits one
primary probe. A successful response restores traffic to the primary. A
failed probe restarts the cooldown. Redis uses a short lease for the probe
and ignores completions from older circuit generations.
[Circuit Breaker pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker)

Configure the endpoints and tuning under `[ingestion]` or through the
`INGESTION_YOUTRACK_*` environment variables. A fallback address enables the
shared circuit. Transition logs show when the circuit opens and recovers.


Newly inserted issues go through the issue service. The write records the
creation event, a tagging job when the project has allowed tags, and an
embedding job when semantic indexing is enabled. These records and the source mapping commit together. Existing
issues matched during import retain their data and their original effects.
