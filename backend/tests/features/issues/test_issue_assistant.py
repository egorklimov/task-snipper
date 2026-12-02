import asyncio
import json
from collections.abc import Callable
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver
from mcp.shared.memory import create_connected_server_and_client_session
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from testcontainers.community.postgres import PostgresContainer

from tasksnipper_api.access import Workspace
from tasksnipper_api.features.issues.assistant.access import AssistantAccess
from tasksnipper_api.features.issues.assistant.chat import AssistantChat
from tasksnipper_api.features.issues.assistant.graph import AssistantGraph
from tasksnipper_api.features.issues.assistant.sessions import (
    AssistantSessions,
    ClaimLost,
    SessionConflict,
    TurnResult,
)
from tasksnipper_api.features.issues.assistant.stream import stream_turn
from tasksnipper_api.features.issues.assistant.tools.registry import (
    AssistantTools,
    ToolResult,
)
from tasksnipper_api.features.issues.assistant.worker import AssistantWorker
from tasksnipper_api.features.issues.models import IssueCreate
from tasksnipper_api.features.issues.repository import IssueRepository
from tasksnipper_api.features.issues.search.embeddings import OllamaEmbeddings
from tasksnipper_api.features.issues.search.repository import IssueSearch
from tasksnipper_api.features.issues.search.worker import EmbeddingActivities
from tasksnipper_api.features.issues.service import IssueService
from tasksnipper_api.features.projects.repository import ProjectRepository
from tasksnipper_api.features.projects.service import ProjectService
from tasksnipper_api.features.users.repository import PostgresUserRepository
from tasksnipper_api.features.users.service import UserService
from tasksnipper_api.generated import models as api
from tasksnipper_api.tables.assistant import TurnRow


def _assistant_mock(
    model: str, title: str, secondary_title: str, secondary_project: int
) -> Callable[[httpx.Request], httpx.Response]:
    named_message = f"Project name: {secondary_title}"
    create_message = f'Choose any project and create "{title}" with an empty description.'
    missing_project = f'Create "{title}".'

    def respond(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        if request.url.path == "/api/embed":
            assert payload["model"] == model
            return httpx.Response(200, json={"embeddings": [[1.0, 0.0, 0.0]]})
        assert request.url.path == "/api/chat"
        assert payload["stream"] is True
        assert payload["tools"]
        last = payload["messages"][-1]
        if last == {"role": "user", "content": "Sounds good"}:
            assert title in payload["messages"][0]["content"]
            frames = [
                {"content": "Select Create task"},
                {"content": " to save the draft."},
            ]
        elif last["role"] == "user":
            match last["content"]:
                case "Show available projects":
                    name, arguments = "list_projects", {"show_to_user": True}
                case text if text == named_message:
                    assert (
                        f"project {secondary_title!r} with ID {secondary_project}"
                        in payload["messages"][0]["content"]
                    )
                    name, arguments = "get_project_progress", {}
                case text if text == create_message:
                    name, arguments = "create_issue_in_any_project", {"title": title}
                case text if text == missing_project:
                    name, arguments = "create_issue", {"title": title}
                case _:
                    name, arguments = "search_issues", {"query": "Exporting a file fails"}
            frames = [
                {"content": "Please wait while I work."},
                {"tool_calls": [{"function": {"name": name, "arguments": arguments}}]},
            ]
        else:
            assert last["role"] == "tool"
            frames = [{"content": "I found a "}, {"content": "related issue."}]
        chunks = [{"message": frame, "done": False} for frame in frames] + [
            {"message": {}, "done": True}
        ]
        return httpx.Response(200, content="".join(json.dumps(chunk) + "\n" for chunk in chunks))

    return respond


def test_assistant_tools_scope_search_and_require_creation_approval(
    client: TestClient, postgres: PostgresContainer
) -> None:
    def organization(name: str) -> int:
        return (
            client.post("/v1/organizations", json={"title": name}).raise_for_status().json()["id"]
        )

    def project(org: int, name: str) -> int:
        return (
            client.post("/v1/projects", json={"organizationId": org, "title": name})
            .raise_for_status()
            .json()["id"]
        )

    def issue(project_id: int, title: str) -> int:
        return (
            client.post(
                "/v1/issues", json={"projectId": project_id, "title": title, "description": ""}
            )
            .raise_for_status()
            .json()["id"]
        )

    # Given two workspaces and issues with different visibility
    org = organization("Workspace")
    other_org = organization("Other")
    visible_project = project(org, "Audit Evidence / Operations")
    secondary_title = "Compliance Reporting / Operations"
    secondary_project = project(org, secondary_title)
    named_message = f"Project name: {secondary_title}"
    foreign_project = project(other_org, "Outside")
    related = issue(secondary_project, "Related download error")
    exposed = issue(visible_project, "Document download error")
    hidden = issue(visible_project, "Restricted document download")
    other = issue(foreign_project, "Other tenant download error")
    model = "qwen3-embedding:0.6b"

    title = "Read more about OAuth2"
    create_message = f'Choose any project and create "{title}" with an empty description.'
    missing_project = f'Create "{title}".'

    async def verify() -> None:
        engine = create_async_engine(postgres.get_connection_url())
        try:
            async with engine.begin() as conn:
                add_user = text("""
                    INSERT INTO users (organization_id, name, email, account_type)
                    VALUES (:org, :name, :email, 'person') RETURNING id
                """)
                member = await conn.scalar(
                    add_user, {"org": org, "name": "Member", "email": "m@x.test"}
                )
                reader = await conn.scalar(
                    add_user, {"org": org, "name": "Reader", "email": "r@x.test"}
                )
                await conn.execute(
                    text("""
                    INSERT INTO project_members (organization_id, project_id, user_id)
                    VALUES (:org, :project, :member), (:org, :secondary, :member)
                """),
                    {
                        "org": org,
                        "project": visible_project,
                        "secondary": secondary_project,
                        "member": member,
                    },
                )
                await conn.execute(
                    text("""
                    INSERT INTO issue_access_policies (issue_id, user_id, access_level)
                    VALUES (:issue, :reader, 'reader')
                """),
                    {"issue": hidden, "reader": reader},
                )

            async with httpx.AsyncClient(
                base_url="http://ollama",
                transport=httpx.MockTransport(
                    _assistant_mock(model, title, secondary_title, secondary_project)
                ),
            ) as http:
                embeddings = OllamaEmbeddings(http, model)
                index = EmbeddingActivities(engine, embeddings)
                assert await index.reconcile_batch(0) == other
                async with engine.connect() as conn:
                    jobs = (
                        await conn.scalars(text("SELECT id FROM issue_embedding_jobs ORDER BY id"))
                    ).all()
                assert len(jobs) == 4
                for job in jobs:
                    await index.index(job)

                project_repository = ProjectRepository(engine)
                projects = ProjectService(project_repository)
                service = IssueService(IssueRepository(engine), projects=projects)
                access = AssistantAccess(UserService(PostgresUserRepository(engine)), projects)
                tools = AssistantTools(projects, service, IssueSearch(engine, embeddings), "/v1")
                scope = await access.workspace(member, org, visible_project)
                server = tools.server(scope)
                async with create_connected_server_and_client_session(server) as mcp:
                    assert {tool.name for tool in (await mcp.list_tools()).tools} == {
                        "search_issues",
                        "list_projects",
                        "get_issue",
                        "get_project_progress",
                        "create_issue",
                        "create_issue_in_any_project",
                    }
                    # When the assistant searches with the member's MCP tools
                    result = await mcp.call_tool(
                        "search_issues", {"query": "Exporting a file fails"}
                    )
                    # Then it finds visible issues and enforces the workspace scope
                    assert not result.isError
                    assert [
                        item.id
                        for item in ToolResult.model_validate_json(result.content[0].text).issues
                    ] == [exposed, related]
                    detail = await mcp.call_tool("get_issue", {"issue_id": related})
                    assert not detail.isError
                    assert (
                        ToolResult.model_validate_json(detail.content[0].text).issue_details.title
                        == "Related download error"
                    )
                    assert (await mcp.call_tool("get_issue", {"issue_id": hidden})).isError
                    assert (await mcp.call_tool("get_issue", {"issue_id": other})).isError
                    summary = await mcp.call_tool("get_project_progress", {})
                    assert not summary.isError
                    progress = ToolResult.model_validate_json(
                        summary.content[0].text
                    ).project_progress
                    assert progress.total_issues == 1
                    assert progress.counts_by_status == {"open": 1}
                    assert [item.id for item in progress.recently_updated] == [exposed]
                    named = await mcp.call_tool(
                        "get_project_progress", {"project_title": secondary_title.lower()}
                    )
                    assert not named.isError
                    assert (
                        ToolResult.model_validate_json(
                            named.content[0].text
                        ).project_progress.project_id
                        == secondary_project
                    )
                    assert (
                        await mcp.call_tool("get_project_progress", {"project_id": foreign_project})
                    ).isError

                    draft = await mcp.call_tool(
                        "create_issue", {"project_id": visible_project, "title": "Draft only"}
                    )
                    assert not draft.isError
                    assert (
                        ToolResult.model_validate_json(draft.content[0].text).pending_issue.title
                        == "Draft only"
                    )

                result = await AssistantChat(http, "qwen3:1.7b").reply(
                    [{"role": "user", "content": "Find a match for export failure"}], server
                )
                assert result.text == "I found a related issue."
                assert [item.id for item in result.issues] == [exposed, related]

                assert all(
                    item.title != "Draft only"
                    for item in (
                        await service.list_issues(
                            project_id=visible_project, title=None, page=1, page_size=20
                        )
                    )[0]
                )
                choices = await AssistantChat(http, "qwen3:1.7b").reply(
                    [{"role": "user", "content": "Show available projects"}], server
                )
                assert [project.id for project in choices.projects] == [
                    visible_project,
                    secondary_project,
                ]

                # Given similar slashed titles, a name-only follow-up scopes the next tool call.
                turns = AssistantSessions(engine)
                await turns.submit(scope, uuid4(), api.AssistantChatRequest(message=named_message))
                claim = await turns.claim_next(90)
                assert claim is not None
                reply_parts = []

                async def stage(_: api.AssistantTurnStage) -> None:
                    pass

                async def delta(fragment: str) -> None:
                    reply_parts.append(fragment)

                graph = AssistantGraph(AssistantChat(http, "qwen3:1.7b"), tools, InMemorySaver())
                named_reply = await graph.run(
                    claim,
                    [{"role": "user", "content": "Summarize project progress."}],
                    stage,
                    delta,
                )
                (progress_block,) = named_reply.blocks
                assert isinstance(progress_block.root, api.AssistantProjectProgress)
                assert progress_block.root.project_id == secondary_project
                assert progress_block.root.title == secondary_title
                assert [reference.id for reference in named_reply.issues] == [related]
                assert "".join(reply_parts) == named_reply.text

                # Given a workspace chat, let the assistant choose a visible project.
                worker = AssistantWorker(turns, graph, access, service, 90, "/v1")
                workspace = Workspace(member, org)

                async def run_turn(request: api.AssistantChatRequest) -> TurnRow:
                    row = await turns.submit(workspace, uuid4(), request)
                    claim = await turns.claim_next(90)
                    assert claim is not None and claim.turn_id == row.turn_id
                    await worker.process(claim)
                    completed = await turns.turn(row.session_id, row.turn_id)
                    assert completed.status == "succeeded", completed.failure_reason
                    return completed

                unspecified = await run_turn(api.AssistantChatRequest(message=missing_project))
                assert unspecified.pending_issue is None
                assert unspecified.blocks[0]["type"] == "project_choices"

                created = await run_turn(api.AssistantChatRequest(message=create_message))
                pending = api.AssistantIssueDraft.model_validate(created.pending_issue)
                assert pending.project_id == visible_project
                assert pending.title == title
                assert pending.description == ""
                assert "Create task" in created.reply
                assert "Please wait" not in created.reply

                # A subsequent read and a text acknowledgement leave the draft available.
                listed = await run_turn(
                    api.AssistantChatRequest(
                        sessionId=created.session_id, message="Show available projects"
                    )
                )
                assert listed.blocks[0]["type"] == "project_choices"
                assert listed.pending_issue == created.pending_issue
                acknowledged = await run_turn(
                    api.AssistantChatRequest(sessionId=created.session_id, message="Sounds good")
                )
                assert acknowledged.pending_issue == created.pending_issue
                assert all(
                    item.title != title
                    for item in (
                        await service.list_issues(
                            project_id=visible_project, title=None, page=1, page_size=20
                        )
                    )[0]
                )

                # When the user explicitly confirms the proposal in the UI
                confirmed = await run_turn(
                    api.AssistantChatRequest(
                        sessionId=created.session_id,
                        message="Create task",
                        confirmedIssue=pending,
                    )
                )
                # Then the issue is created and the proposal is cleared
                assert confirmed.pending_issue is None
                assert [issue["title"] for issue in confirmed.issues] == [title]
                assert "Created issue" in confirmed.reply

                async with AsyncSession(engine) as session:
                    with pytest.raises(PermissionError):
                        await service.create_issue(
                            IssueCreate(foreign_project, "Denied", ""),
                            workspace=scope,
                            session=session,
                        )
                    async with session.begin():
                        issue = await service.create_issue(
                            IssueCreate(visible_project, "Create from assistant", ""),
                            workspace=scope,
                            session=session,
                        )
                    assert (await service.get_issue(issue.id, workspace=scope)).title == issue.title

                async with engine.begin() as conn:
                    await conn.execute(
                        text("UPDATE projects SET title = :title WHERE id = :id"),
                        {"title": secondary_title, "id": visible_project},
                    )
                await turns.submit(
                    scope, uuid4(), api.AssistantChatRequest(message=secondary_title)
                )
                claim = await turns.claim_next(90)
                assert claim is not None
                duplicate_reply = await graph.run(claim, [], stage, delta)
                (choices_block,) = duplicate_reply.blocks
                assert isinstance(choices_block.root, api.AssistantProjectChoices)
                assert {option.project_id for option in choices_block.root.options} == {
                    visible_project,
                    secondary_project,
                }
        finally:
            await engine.dispose()

    asyncio.run(verify())


def test_assistant_turns_are_idempotent_and_recover_with_a_new_sse_snapshot(
    client: TestClient, postgres: PostgresContainer
) -> None:
    # Given an assistant session with a client-generated turn ID
    organization = (
        client.post("/v1/organizations", json={"title": "Assistant stream"})
        .raise_for_status()
        .json()
    )
    actor = (
        client.post(
            "/v1/users",
            json={
                "organizationId": organization["id"],
                "name": "Assistant actor",
                "email": "assistant-stream@example.com",
                "accountType": "person",
                "roles": ["admin"],
            },
        )
        .raise_for_status()
        .json()
    )

    async def verify() -> None:
        engine = create_async_engine(postgres.get_connection_url())
        try:
            sessions = AssistantSessions(engine)
            scope = Workspace(actor["id"], organization["id"])
            key = uuid4()
            request = api.AssistantChatRequest(message="Show me what is open")
            # When the same turn is submitted concurrently
            first, second = await asyncio.gather(
                sessions.submit(scope, key, request), sessions.submit(scope, key, request)
            )
            # Then both submissions refer to one saved turn
            assert first.id == second.id
            with pytest.raises(SessionConflict):
                await sessions.submit(
                    scope,
                    uuid4(),
                    api.AssistantChatRequest(
                        sessionId=first.session_id, message="A concurrent turn"
                    ),
                )
            claim = await sessions.claim_next(timeout=5)
            assert claim is not None
            await sessions.delta(claim, "Old partial reply")
            old = await sessions.turn(first.session_id, first.turn_id)

            # When the first worker's lease expires and a new worker claims the turn
            async with engine.begin() as connection:
                await connection.execute(
                    text("UPDATE assistant_turns SET claim_until = now() WHERE id = :id"),
                    {"id": claim.id},
                )
            recovered = await sessions.claim_next(timeout=5)
            assert recovered is not None and recovered.token != claim.token
            with pytest.raises(ClaimLost):
                await sessions.delta(claim, "Old worker must not be able to append")

            row = await sessions.turn(first.session_id, first.turn_id)
            expired = "".join([event async for event in stream_turn(sessions, row, 0)])
            # Then the stream asks the client to reload the snapshot
            assert "event: assistant.snapshot.required" in expired
            assert row.replay_floor == old.last_event_id
            assert row.reply == ""

            await sessions.delta(recovered, "Current answer")

            async def finish(_: AsyncSession) -> TurnResult:
                return TurnResult("Current answer", [])

            await sessions.complete(recovered, finish)
            completed = await sessions.turn(first.session_id, first.turn_id)
            replayed = "".join(
                [event async for event in stream_turn(sessions, completed, row.last_event_id)]
            )
            assert "Current answer" in replayed
            assert '"status":"succeeded"' in replayed
            assert "Old partial reply" not in replayed
        finally:
            await engine.dispose()

    asyncio.run(verify())
