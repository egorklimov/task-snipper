# 007 In-app issue assistant

Frontend and transport contract.

As a workspace member, I want one chat where I can assess an issue, create an
issue, summarize a project's progress, or find related work.

- Use the current workspace context and ask for missing details when the project or issue is ambiguous.
- Use `get_issue` to assess a concrete issue. Summarize the problem, highlight
  missing information or risks, and qualify any effort estimate.
- Use `get_project_progress` for current status counts and recent visible issue
  activity. Resolve a full project title literally, including slashes. If
  several visible projects share the title, ask the user to select one.
- Use local Qwen through Ollama for tool calling. Expose `list_projects`,
  `get_issue`, `get_project_progress`, `search_issues`, and `create_issue`
  through MCP.
- Check organization, project, and issue access when each tool runs. Return a
  verified link to the saved issue once creation succeeds.

[Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling) · [MCP tools](https://modelcontextprotocol.io/specification/latest/server/tools)

## Find related issues

As a workspace member, I want to describe a problem in my own words and find
related issues, even when they use different terminology. I can ask the assistant
to find similar issues before creating one. It links to relevant matches and
lets me decide whether to reuse one or continue creating the issue.

- Add an MCP tool named `search_issues` backed by an issue search service. Resolve
  organization scope from the caller's workspace context. Search across visible
  projects in that organization and prefer the current project among similarly
  relevant matches. Apply issue visibility in the database query before
  returning the top results.
  Return issue IDs, titles, and links so the assistant can cite its matches.
- Start with one embedding per issue from its title and description. Generate
  query and issue embeddings with the same versioned Ollama embedding model,
  starting with `qwen3-embedding:0.6b`. Store the vector, model version, and
  text revision in PostgreSQL with `pgvector`. Start with exact cosine search
  over the authorized scope and keep the existing title search available while
  the index is catching up. Evaluate HNSW if measured latency warrants it.
  [Ollama embeddings](https://docs.ollama.com/api/embed) · [Qwen3 Embedding](https://ollama.com/library/qwen3-embedding:0.6b) · [pgvector](https://github.com/pgvector/pgvector#filtering)

### Keep the index current

- Enqueue a durable indexing job in the same PostgreSQL transaction as an issue
  creation or title or description change. Include tracker imports, which write
  issues outside the regular issue API. Key jobs by issue ID, text revision, and
  embedding model version, so retries and duplicate delivery can reuse the same
  job. Status changes and automatic tag updates leave the text revision alone.
- Reuse the [issue outbox pattern](issue-events.md) and Temporal dispatch used by
  [auto-tagging](006_issue_auto_tagging.md). PostgreSQL `LISTEN/NOTIFY` can wake
  a worker, with polling to pick up pending jobs after a restart. Multiple
  replicas can wake up, and the durable queue lets one claim each job. Run
  inference outside the write transaction. Save the embedding only if the
  issue and revision still match. Search matches only the current revision,
  and deleting the issue removes its embeddings.
  [PostgreSQL LISTEN](https://www.postgresql.org/docs/16/sql-listen.html)
- Use a Temporal Schedule for reconciliation. Find issues with missing or stale
  embeddings in batches and enqueue them through the same job path. Run this
  once for the initial backfill and when changing model versions. Query against
  one version at a time and switch to the new version after backfill.
  [Temporal Schedules](https://docs.temporal.io/schedule)

### Index status in organization settings

As an organization administrator, I want to see how much of the organization's
issue history is searchable by meaning and whether any issues need attention.

Read `GET /v1/organizations/{organizationId}/search/indexing-status` when the
indexing panel opens. Show the model and a progress bar for
`indexedIssues / totalIssues`, with separate counts for pending and failed
issues. Display the API's `state` as follows.

| State | Panel message |
| --- | --- |
| `disabled` | Semantic indexing is off. |
| `empty` | The organization has no issues to index. |
| `indexing` | Indexing is in progress. Show any failures alongside the pending count. |
| `needs_attention` | Pending work has finished and some issues failed to index. |
| `ready` | All current issues are indexed. |

Poll every five seconds while indexing and every thirty seconds in the other
enabled states while the panel is visible. Stop polling when the panel closes
or the page is hidden. Hide the panel on `403` and show it as unavailable on
`503`. The local demo requires the configured actor to have the `admin` role in
the requested organization.

The counts partition the current issues for the configured model. Editing or
deleting issues, switching models, and automatic retries can change the
counts between polls. Pending includes issues awaiting the first scan.
When indexing is disabled, any existing coverage is still shown. The snapshot
comes from PostgreSQL, so either API replica can serve it.
[OpenAPI](spec/openapi.yaml)

## Chat UI

Open the assistant from the workspace navigation or the current project. Show
a conversation with a text composer, user messages, and assistant replies.
Keep the selected project visible in the chat context. Show recent sessions
and let the user reopen a conversation or start a new one. Show a pending reply
while the request is in flight and keep the conversation visible when a
request fails so it can be retried.

Accept free-form requests such as “Estimate the CSV export issue” or “Summarize
progress on Billing”. Render assessment and progress as assistant replies with
verified issue links from the response. Render search matches and issue drafts
inside assistant messages. Present the
draft's confirmation action in that message. After confirmation, show the
created issue link in the conversation.

## Frontend contract

All paths below are under `/v1/organizations/{organizationId}/assistant`.

| Request | UI behavior |
| --- | --- |
| `GET /sessions` | List saved conversations for the current actor and organization. |
| `GET /sessions/{sessionId}` | Open a conversation with its project context and turns in order. |
| `POST /chat` | Send a message. The `202` response provides `sessionId`, `turnId`, and `eventsUrl`. The `Location` header points to the turn snapshot. |
| `GET /sessions/{sessionId}/turns/{turnId}` | Read the current reply, issue links, draft, or failure. |
| `GET /sessions/{sessionId}/turns/{turnId}/events` | Subscribe to progress and text fragments over SSE. |

For a new chat, omit `sessionId` and optionally pass the current project.
For a saved chat, send the session ID and just the new message. History lives
in PostgreSQL with LangGraph checkpoints keyed by session ID. Double-clicks
and retries with the same `Idempotency-Key` UUID return the same turn. Drafts
and references remain available when a session is reopened.
[OpenAPI](spec/openapi.yaml) · [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)

```json
{
  "projectId": 42,
  "message": "Find issues about accented names breaking export"
}
```

Append `assistant.reply.delta` fragments to the assistant message and show
`assistant.turn.status` as progress in the same conversation. When a turn
succeeds or fails, read its REST snapshot and close the stream. Replace the
preview with the snapshot's `reply`. Restore an active turn on page reload
from its snapshot and `lastEventId`. On network reconnect, use the browser's
`Last-Event-ID` replay. If the cursor has expired, read the snapshot and
reconnect with `after=lastEventId` while the turn is still active.
[AsyncAPI](spec/asyncapi.yaml)

Render issue cards from the verified `issues` array. Use each reference's
`projectId` and `id` to open the issue in the UI. An issue draft arrives in
`pendingIssue` with its `draftId`. On confirmation send a new turn in the
same session using a new idempotency key and `confirmedIssue` containing the
draft ID and the final fields approved by the user. A stale draft or an active
turn can return `409`. A successful confirmation returns the saved issue
in the turn snapshot. Show an access error on `403` and an inline retry option
if the turn fails.

REST uses the signed-in member of the requested organization. Session reads,
streams, and tools check the actor's organization and access to the relevant
records. Search covers visible issues across projects in that organization.
[Security guide](003_security.md)

## Structured chat components

Render known entries from the turn snapshot's `blocks` array inside the
assistant message.

- `project_choices` provides authorized project IDs and titles. Render them
  as a dropdown or choice buttons. Send the chosen ID as `selectedProjectId`
  with the next user message. The selection applies to that turn. A reply
  containing just an unambiguous full project title also selects it for
  that turn.
- `project_progress` provides the project, visible issue total, and counts
  by status for a progress card. Use the turn's `issues` for issue links.
- Issue references and the editable `pendingIssue` draft use their own
  structured fields. The frontend maps known fields to its components.
  The server builds them from tool results.

## Transport and execution

A chat turn has a durable record. Accept it in FastAPI, run the model and
tools in a worker, and persist the turn state and output so either API replica
can serve history or resume the stream. LangGraph owns conversation state.
Temporal continues to schedule and run embedding jobs.

An API restart leaves the separate assistant worker running. The client
reconnects to SSE using the turn cursor. If a worker stops before completing
a turn, another worker can claim it after its lease expires. The worker can
reuse a completed LangGraph reply checkpoint. An unfinished model or tool
round restarts from the saved turn history. The same confirmation transaction
keeps issue creation consistent when a worker restarts.

HTTP POST plus SSE covers the text composer, tool progress, final answers,
and recovery. The worker buffers each model round until it knows whether the
round is requesting a tool or returning an answer. It sends the final text
directly and sends tool progress as separate events. Consider WebSocket if a later feature needs continuous
client-to-server messages, such as live voice during a response.

The assistant uses a bounded ReAct loop. It can turn a user request into a
search query, read issue and project context through MCP tools, then use the
tool results to answer or ask for clarification. Progress reports tool stages.
The model's private reasoning stays out of the transcript.

MCP tools call the existing project and issue services for scoped reads.
The assistant resolves the actor through the user service, and semantic search
uses the shared issue search repository. In chat,
the issue creation tool prepares a draft and immediately returns it for review.
If the user delegates project selection, the tool uses the first eligible
project. If there are multiple choices and the user hasn't selected or
delegated, the tool returns a project picker. Follow-up messages retain
the draft until it is replaced or confirmed. The write requires an explicit
confirmation of the current draft ID with the approved fields. The issue
insertion and successful turn result commit together. The MCP stdio demo
exposes the same reads and draft preparation.

## Run locally

From the repository root, start the assistant profile and sign in with a
[demo account](../README.md#run-locally). Workspace administrators can inspect
semantic index coverage on the workspace settings screen.

```sh
ASSISTANT_ENABLED=true docker compose -f local/compose.yaml --profile assistant up -d --build
```

The profile downloads the Ollama models and prepares the LangGraph checkpoint
tables. The optional local MCP server uses `ASSISTANT_USER_IDS` (a JSON map of
organization IDs to local user IDs) or `ASSISTANT_USER_ID` for its actor.
Launch it from `backend/` with
`uv run python -m tasksnipper_api.features.issues.assistant.mcp_server`.
