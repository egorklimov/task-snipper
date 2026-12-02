from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, NotRequired, TypedDict, cast
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph  # pyright: ignore[reportMissingTypeStubs]
from langgraph.runtime import Runtime
from pydantic import BaseModel

from tasksnipper_api.access import Workspace
from tasksnipper_api.features.issues.assistant.chat import AssistantChat, ChatReply
from tasksnipper_api.features.issues.assistant.sessions import Claim, Stage, TurnResult
from tasksnipper_api.features.issues.assistant.tools.registry import (
    AssistantTools,
    IssueDraft,
    api_issue_reference,
)
from tasksnipper_api.generated import models as api
from tasksnipper_api.observability.telemetry import tracer


class _ChatState(TypedDict):
    messages: list[dict[str, object]]
    turn_id: str
    finished_turn_id: NotRequired[str]
    result: NotRequired[dict[str, object]]


class _CompletedReply(BaseModel):
    text: str
    issues: list[api.AssistantIssueReference]
    pending: api.AssistantIssueDraft | None
    blocks: list[api.AssistantTurnBlock]


@dataclass(frozen=True)
class _RuntimeContext:
    scope: Workspace
    message: str
    resolve_project_title: bool
    pending_draft: api.AssistantIssueDraft | None
    stage: Callable[[Stage], Awaitable[None]]
    delta: Callable[[str], Awaitable[None]]


class AssistantGraph:
    def __init__(
        self, chat: AssistantChat, tools: AssistantTools, checkpointer: BaseCheckpointSaver[Any]
    ) -> None:
        self.chat = chat
        self.tools = tools
        graph = StateGraph(_ChatState, context_schema=_RuntimeContext)
        graph.add_node("reply", self._reply)  # pyright: ignore[reportUnknownMemberType]
        graph.add_edge(START, "reply")
        graph.add_edge("reply", END)
        self.graph = graph.compile(checkpointer=checkpointer)  # pyright: ignore[reportUnknownMemberType]

    async def run(
        self,
        claim: Claim,
        history: list[dict[str, object]],
        stage: Callable[[Stage], Awaitable[None]],
        delta: Callable[[str], Awaitable[None]],
        *,
        pending_draft: api.AssistantIssueDraft | None = None,
    ) -> TurnResult:
        config: RunnableConfig = {"configurable": {"thread_id": str(claim.session_id)}}
        values = cast(
            "_ChatState",
            await self.graph.ainvoke(  # pyright: ignore[reportUnknownMemberType]
                {
                    "messages": [*history, {"role": "user", "content": claim.request.message}],
                    "turn_id": str(claim.turn_id),
                },
                config,
                context=_RuntimeContext(
                    claim.scope,
                    claim.request.message,
                    claim.request.selected_project_id is None,
                    pending_draft,
                    stage,
                    delta,
                ),
                durability="sync",
            ),
        )
        result = _CompletedReply.model_validate(values.get("result"))
        return TurnResult(result.text, result.issues, result.pending, result.blocks)

    async def _reply(self, state: _ChatState, runtime: Runtime[_RuntimeContext]) -> _ChatState:
        current = runtime.context
        if state.get("finished_turn_id") == state["turn_id"]:
            saved = _CompletedReply.model_validate(state.get("result"))
            await current.stage(Stage.replying)
            await current.delta(saved.text)
            return state

        result = await self._reply_with_project(state["messages"], current)
        pending = result.pending_issue
        saved = _CompletedReply(
            text=result.text,
            blocks=_turn_blocks(result),
            issues=[api_issue_reference(issue) for issue in result.issues],
            pending=api.AssistantIssueDraft(
                draftId=UUID(state["turn_id"]),
                projectId=pending.project_id,
                title=pending.title,
                description=pending.description,
            )
            if pending is not None
            else current.pending_draft,
        )
        return {
            **state,
            "finished_turn_id": state["turn_id"],
            "result": saved.model_dump(mode="json", by_alias=True),
        }

    async def _reply_with_project(
        self, messages: list[dict[str, object]], current: _RuntimeContext
    ) -> ChatReply:
        scope = current.scope
        selected_title = None
        if current.resolve_project_title:
            title = _project_title(current.message)
            if title:
                with tracer.start_as_current_span(
                    "assistant.project.resolve", record_exception=False
                ) as span:
                    matches = await self.tools.find_projects(
                        Workspace(scope.user_id, scope.organization_id), title=title
                    )
                    span.set_attribute("tasksnipper.tool.result.count", len(matches))
                    if len(matches) == 1:
                        project = matches[0]
                        scope = Workspace(scope.user_id, scope.organization_id, project.id)
                        selected_title = project.title
                        span.set_attribute("tasksnipper.project.id", project.id)

                if len(matches) > 1:
                    text = "Several projects have that name. Select the project you mean."
                    await current.stage(Stage.replying)
                    await current.delta(text)
                    return ChatReply(text, [], projects=matches)

        return await self.chat.reply(
            messages,
            self.tools.server(scope, focus_project=selected_title is not None),
            stage=current.stage,
            delta=current.delta,
            project_id=scope.project_id,
            project_title=selected_title,
            pending_draft=(
                IssueDraft(
                    project_id=current.pending_draft.project_id,
                    title=current.pending_draft.title,
                    description=current.pending_draft.description,
                )
                if current.pending_draft is not None
                else None
            ),
        )


def _turn_blocks(reply: ChatReply) -> list[api.AssistantTurnBlock]:
    if reply.project_progress:
        return [
            api.AssistantTurnBlock(
                api.AssistantProjectProgress(
                    type="project_progress",
                    projectId=progress.project_id,
                    title=progress.title,
                    totalIssues=progress.total_issues,
                    countsByStatus={
                        key: api.CountsByStatus(count)
                        for key, count in progress.counts_by_status.items()
                    },
                )
            )
            for progress in reply.project_progress
        ]
    if reply.projects and reply.pending_issue is None:
        return [
            api.AssistantTurnBlock(
                api.AssistantProjectChoices(
                    type="project_choices",
                    options=[
                        api.AssistantProjectOption(projectId=project.id, title=project.title)
                        for project in reply.projects
                    ],
                )
            )
        ]
    return []


def _project_title(message: str) -> str:
    label, separator, value = message.partition(":")
    if separator and label.strip().casefold() in {
        "project name",
        "project",
        "название проекта",
        "проект",
    }:
        return value.strip()
    return message.strip()
