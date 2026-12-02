# 006 Automatic issue tagging

As a project member, I want TaskSnipper to suggest and apply relevant tags when I create an issue or edit its title or description.

- Start a Temporal workflow for the issue text revision. A Temporal Activity calls a local Ollama model, starting with `qwen3:1.7b`.
- Pass the project's allowed tags as a JSON schema. The model can return an empty list if none fit.
- Apply the tags only if the issue text still matches the classified revision. Preserve manual tags and make retrying the write idempotent.

[Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs) · [Temporal Activities](https://docs.temporal.io/activities)

## Configure and try it

Set `allowedTags` when creating a project or through `PATCH /v1/projects/{projectId}`.
Projects with an empty list skip classification. Changing an allowlist affects
subsequent classifications. Existing issues are classified the next time their
title or description changes.

Issue writes use `tags` for manual tags. Issue responses include `manualTags`,
`automaticTags`, and the combined `tags` list. Use `manualTags` in the edit form.
The existing issue SSE stream delivers `issue.updated` when the classifier
applies a change. Refresh the issue to read its combined tag list.

From the directory containing the Compose file, run

```sh
TAGGING_ENABLED=true docker compose -f local/compose.yaml --profile tagging up -d --build api tagging-worker
```

Compose downloads the model once into its own volume. For an API and worker
running on the host, start Ollama locally, run `ollama pull qwen3:1.7b`, and
enable dispatch with `TAGGING_ENABLED=true`. Start the worker with
`uv run python -m tasksnipper_api.features.issues.tagging.worker`. Both
processes use the configured PostgreSQL database and Temporal namespace.
Override the model or endpoint with `TAGGING_MODEL` and `TAGGING_OLLAMA_URL`.

## Execution

Issue writes and their classification jobs commit together in PostgreSQL.
Both API replicas can dispatch pending jobs. `SKIP LOCKED` prevents them from
claiming the same row, and Temporal deduplicates workflow starts by job ID.
The worker uses a separate task queue and sends the issue text and allowed
labels to Ollama from an Activity. Temporal workflow history carries the job
ID and the Activity outcome.

A title or description change advances the text revision and clears the old
automatic tags. The write checks the current revision and allowlist inside
its transaction, and records the job completion there too. A delayed or
retried Activity therefore cannot overwrite newer classifications or change
manually edited tags.
