# 004 Observability

TaskSnipper exports traces, metrics, and structured log records over OTLP.
Service names distinguish the API and worker roles. Instance IDs distinguish
replicas. Use the same OpenTelemetry launcher for both automatic and GenAI
instrumentation.
[OpenTelemetry Python agent](https://opentelemetry.io/docs/zero-code/python/)

## What to inspect

| Signal | Name or attributes | What it shows |
| --- | --- | --- |
| HTTP | `http.server.request.duration`, `http.server.active_requests` | Latency, request count by route and status, and requests in flight. |
| Python | `process.cpu.time`, `process.memory.usage`, `process.thread.count`, `cpython.gc.collections`, `tasksnipper.python.event_loop.lag` | CPU, RSS, threads and GC per process, plus scheduling delay on the API event loop. |
| Rate limit | `tasksnipper.ingestion.rate_limit.decisions`, `tasksnipper.ingestion.rate_limit.wait` | Decisions by provider, time waiting on the shared Redis quota, and upstream HTTP 429 or gRPC resource exhaustion. |
| Tracker | `tasksnipper.ingestion.provider.request.duration` | Time spent making an outbound Jira or YouTrack request after obtaining quota. |
| Ollama chat | `gen_ai.client.inference.duration`, `gen_ai.client.inference.time_to_first_chunk` | Time per model call and startup latency for a streaming model response. |
| Embeddings | `gen_ai.client.embeddings.duration` | Ollama latency for search and indexing. Individual spans identify the embedding purpose. |
| GenAI tokens | `gen_ai.client.inference.operation.input_tokens`, `gen_ai.client.inference.operation.output_tokens`, `gen_ai.client.embeddings.operation.input_tokens` | The token counts Ollama reports. |
| Assistant | `tasksnipper.assistant.queue.delay`, `gen_ai.invoke_agent.duration`, `gen_ai.execute_tool.duration`, `tasksnipper.assistant.confirmation.duration` | Queue wait, one agent invocation with its tools, individual tool timings, and saving an approved draft. |
| Analytics | `tasksnipper.analytics.queue.delay`, `tasksnipper.analytics.report.duration` | Time from report creation to a worker attempt and execution time, with initial and retry attempts identifiable. |

OpenTelemetry emits durations in seconds. Use histogram counts for volume and
plot p50, p95, and p99 separately for queue, agent, model, and embedding latency.
A streamed Ollama response's first chunk is measured at the model client.
[OpenTelemetry GenAI conventions](https://github.com/open-telemetry/semantic-conventions-genai/tree/main/docs/gen-ai)

### Active users

`tasksnipper.assistant.active_users` is a gauge with `window` values
`1d`, `7d`, and `30d`. It counts distinct people with at least one accepted
assistant turn over the last 24, 168, or 720 hours. An idempotent retry uses
the existing turn. Service accounts are excluded. This measures assistant
adoption. Product-wide activity can use authenticated usage events when
[sign-in](003_security.md) is available. The local demo measures the actors configured for the organizations used.

Both API replicas read the same underlying PostgreSQL data every minute.
Chart the latest value from one replica, or use the maximum per window
across current replicas. Summing them would count the same people twice.

## Traces across background work

- **Assistant.** The first accepted turn starts a conversation trace. Search for
  its `gen_ai.conversation.id` and expand all turns. Each running turn has its
  model calls, `execute_tool` spans, and progress events. Tool spans link to
  the model call that requested them. A confirmation links to the draft turn
  and records the committed issue ID on `issue.create`. Subsequent requests
  can reach either API replica. PostgreSQL stores the W3C context so workers
  still use the conversation trace after a restart. Spans close per operation,
  so idle chat time never requires a live span. Model spans include the Ollama
  endpoint, HTTP status, and model metadata. Tool spans show the matched record
  count, resolved record IDs, or whether the tool prepared a draft, depending
  on the operation. Session and turn IDs remain span attributes.
- **Analytics.** The POST stores its W3C context with the report. The API's
  dispatcher injects its publish span into the Dramatiq message. The worker
  continues the trace through the calculation and publication of the result.
  Retry attempts share the publish parent. Filter on
  `tasksnipper.analytics.report.id` to find the corresponding structured log.
- **Embeddings.** An issue write stores context in the indexing job. The
  Temporal activity restores it when calling Ollama and storing the vector.
  A scheduled backfill can start its own trace.
- **Tracker calls.** Jira and YouTrack requests produce provider spans and
  Redis quota metrics. When an upstream request signals rate limiting, the
  shared cooldown is visible separately from a local quota wait.

Prompts, replies, tool payloads and tool results stay in the application
where applicable. Telemetry uses IDs, tool names, model names, token counts,
and timings. Use the chat itself for the message transcript.
[OpenTelemetry messaging spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/)

## Structured logs

Standard Python loggers write one JSON object per line to stdout. The same
records go over OTLP with a message body, severity, and attributes such as
`event` and `gen_ai.conversation.id`. Active spans supply the trace and
span IDs. Filter the IDE's Logs tab by service and event when diagnosing a
specific operation.

## Local verification

From the Compose directory, start the optional collector to see all three
signals as debug output. Enable the `assistant` profile and configure a demo
actor to exercise chat and indexing, or the `ingestion` profile to exercise
tracker imports.

```sh
OTEL_SDK_DISABLED=false docker compose -f local/compose.yaml --profile observability up -d --build api analytics-worker otel-collector
docker compose -f local/compose.yaml logs -f otel-collector
```

For PyCharm, start the OpenTelemetry receiver and use the OTLP endpoint shown
in the OpenTelemetry tool window. A fresh PyCharm terminal can set the OTLP
environment variables automatically. From the API directory run the
instrumented command and make an API request.

```sh
OTEL_SERVICE_NAME=tasksnipper-api OTEL_SEMCONV_STABILITY_OPT_IN=http \
  uv run --locked opentelemetry-instrument tasksnipper-api
```

For services running in Compose, forward to the IDE's OTLP/gRPC port using
`host.docker.internal`. Substitute the port of the running receiver. The
PyCharm MCP server has its own port and provides tools for reading the emitted
logs and spans. Use the OpenTelemetry Metrics tab for charts.

```sh
OTEL_SDK_DISABLED=false \
OTEL_EXPORTER_OTLP_PROTOCOL=grpc \
OTEL_EXPORTER_OTLP_ENDPOINT="http://host.docker.internal:${PYCHARM_OTLP_PORT}" \
  docker compose -f local/compose.yaml --profile assistant up -d --build api analytics-worker assistant-worker embedding-worker
```

In that example `PYCHARM_OTLP_PORT` is the IDE receiver's port. For chat
also set `ASSISTANT_ENABLED=true` as described in
the [assistant guide](007_issue_assistant.md).
[JetBrains OpenTelemetry plugin](https://blog.jetbrains.com/platform/2026/08/opentelemetry-plugin-for-jetbrains-ides/)

## Browser to FastAPI

Set `TASKSNIPPER_BROWSER_OTEL_ENABLED=true` when building the Compose UI and
`OTEL_SDK_DISABLED=false` for the API, with the `observability` profile active.
The browser sends OTLP traces to Caddy on the app origin. Caddy forwards them
to the collector without session cookies or authorization headers.

Starting an import, requesting an analytics report, creating an issue, and
signing in create browser spans. Their same-origin SDK requests carry the
W3C `traceparent` header. Search for `ui.import.start` under `tasksnipper-ui`
and follow the same trace ID to `POST /v1/ingestion/imports` under
`tasksnipper-api`. Spans exclude form values and credentials.
