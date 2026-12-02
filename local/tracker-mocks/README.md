# Tracker mocks for the Temporal import exercise

Run these commands from `kata`.

```sh
docker compose -f local/compose.yaml up -d --build mock-jira mock-youtrack mock-youtrack-fallback
```

| Service | From the host | From another Compose service |
| --- | --- | --- |
| `mock-jira` | `http://localhost:18101` | `http://mock-jira:8080` |
| `mock-youtrack` | `localhost:15051` | `mock-youtrack:50051` |
| `mock-youtrack-fallback` | `localhost:15052` | `mock-youtrack-fallback:50051` |

`MOCK_JIRA_PORT`, `MOCK_YOUTRACK_PORT`, and `MOCK_YOUTRACK_FALLBACK_PORT` override the host ports. The optional `tracker-mocks` profile starts both with the main stack.

## Import data

Each tracker has four synthetic organizations (Demo Workspace Alpha, Demo Workspace Beta, Demo Workspace Gamma, and Import Sandbox). Each organization has 36 users and eight projects with 80 issues per project. Import Sandbox is available as `jira-sandbox` and `yt-sandbox` and is absent from the local TaskSnipper seed. Data is stable across restarts. The trackers use different source IDs and status labels. Corresponding people share emails under `example.com` so the importer can exercise identity matching. Issues reference reporters and optional assignees by source user ID. Projects also contain member IDs.

Discover organizations, load the selected organization's users and projects, then walk each project's issues. Resolve membership, reporter, and assignee IDs within the selected source organization.

### Jira over HTTP

Open `/docs` for Swagger UI or read `/openapi.json`. Lists use `startAt` and `maxResults` and return `values` and `total`.

```sh
curl 'http://localhost:18101/organizations?startAt=0&maxResults=2'
curl 'http://localhost:18101/organizations/jira-alpha/users'
curl 'http://localhost:18101/organizations/jira-alpha/projects'
curl 'http://localhost:18101/organizations/jira-alpha/projects/jira-alpha-data/issues'
curl 'http://localhost:18101/organizations/jira-alpha/users/jira-alpha-u01'
```

### YouTrack over gRPC

[The protobuf contract](mock_youtrack.proto) defines `Tracker` and `MockControl`. Pass `next_page_token` from a response back to the same collection to continue. An empty token means the last page.

```sh
grpcurl -plaintext -import-path local/tracker-mocks -proto mock_youtrack.proto \
  -d '{"organizationId":"yt-alpha","projectId":"yt-alpha-data","pageSize":20}' \
  localhost:15051 mock_youtrack.v1.Tracker/ListIssues
```

## Control quota and failures

Each tracker enforces one quota across all its data endpoints for a given account. Send `X-Mock-Account` over HTTP or `x-mock-account` gRPC metadata. Omit it to share the default account. The quota defaults to 30 calls per sliding second. Jira signals exhaustion with HTTP `429` and `Retry-After` in seconds. YouTrack signals it with `RESOURCE_EXHAUSTED` and `retry-after-ms` in trailing metadata.

Set `latency_ms` to delay accepted calls. Set `fail_next` to fail a fixed number of calls with HTTP `503` or gRPC `UNAVAILABLE`. Optionally set `failure_operation` to `list_organizations`, `list_users`, `get_user`, `list_projects`, or `list_issues`. Set `requests_per_window` to zero for an unlimited quota. Control and health calls are outside the quota. Each config write replaces the settings and resets usage counters. Omitted settings revert to their defaults.

```sh
curl -X PUT 'http://localhost:18101/_mock/config' -H 'Content-Type: application/json' \
  -d '{"requests_per_window":5,"window_ms":1000,"latency_ms":100,"fail_next":2,"failure_operation":"list_issues"}'

grpcurl -plaintext -import-path local/tracker-mocks -proto mock_youtrack.proto \
  -d '{"requestsPerWindow":5,"windowMs":1000,"latencyMs":100,"failNext":2,"failureOperation":"list_issues"}' \
  localhost:15051 mock_youtrack.v1.MockControl/Configure
```

Read the current settings with HTTP `GET /_mock/config` or RPC `MockControl/GetConfig`. Send `{}` to either configuration endpoint to reset it.

For Temporal, exercise two workers using the same source account. Give both a shared limiter keyed by provider and account, and account for retries in the same budget. A quota error from one source can defer that source while the other continues. The mocks keep their quota counters independently in memory. The shared limiter belongs on the import side and can additionally enforce a combined limit across both sources.

## YouTrack failover exercise

Both replicas serve the same synthetic snapshot. Compose starts the primary
with a 20% failure probability. Set `MOCK_YOUTRACK_PRIMARY_FAILURE_PROBABILITY`
to change it at startup. The fallback starts healthy. Each replica has a
separate control endpoint. Its health check uses that endpoint and remains
healthy during injected data RPC failures.

To force three consecutive failures on the primary and run the failover case
deterministically, send the following request. Use the same command with
`-d '{}'` to clear the injection and make the next recovery probe succeed.

```sh
grpcurl -plaintext -import-path local/tracker-mocks -proto mock_youtrack.proto \
  -d '{"failNext":3}' localhost:15051 mock_youtrack.v1.MockControl/Configure
```

Set `failureProbability` through the same endpoint to inject random failures.
