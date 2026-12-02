from typing import override
from uuid import UUID

from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from tasksnipper_api.access import Workspace
from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.issues.assistant.access import AssistantAccess
from tasksnipper_api.features.issues.assistant.sessions import (
    AssistantSessions,
    SessionConflict,
    snapshot,
)
from tasksnipper_api.features.issues.assistant.stream import stream_turn
from tasksnipper_api.generated import models as api
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueAssistantService
from tasksnipper_api.settings import AssistantSettings
from tasksnipper_api.tables.assistant import AssistantSessionRow, TurnRow


class AssistantController(IssueAssistantService[AuthenticatedSession | None]):
    def __init__(
        self,
        settings: AssistantSettings,
        access: AssistantAccess,
        sessions: AssistantSessions,
        prefix: str,
        authorization: Authorization,
    ) -> None:
        self.authorization = authorization
        self.settings = settings
        self.access = access
        self.sessions = sessions
        self.prefix = prefix

    @override
    async def submit_assistant_turn(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        idempotency_key: UUID,
        body: api.AssistantChatRequest,
    ) -> HTTPResult[api.AssistantTurnAccepted]:
        if not body.message.strip():
            raise HTTPException(422, "Send a non-empty message")
        if body.confirmed_issue is not None and not body.confirmed_issue.title.strip():
            raise HTTPException(422, "The confirmed issue needs a title")
        scope = await self._workspace(principal, organization_id, body.project_id)
        if body.selected_project_id is not None:
            await self._workspace(principal, organization_id, body.selected_project_id)
        if body.session_id is not None:
            await self._session(principal, scope, body.session_id)
        try:
            row = await self.sessions.submit(scope, idempotency_key, body)
        except SessionConflict as error:
            raise HTTPException(409, str(error)) from error
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        path = (
            f"{self.prefix}/organizations/{organization_id}/assistant/sessions/"
            f"{row.session_id}/turns/{row.turn_id}"
        )
        return HTTPResult(
            status_code=202,
            body=api.AssistantTurnAccepted(
                sessionId=row.session_id, turnId=row.turn_id, eventsUrl=f"{path}/events"
            ),
            headers={"Location": path},
        )

    @override
    async def list_assistant_sessions(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        page: int,
        page_size: int,
    ) -> api.AssistantSessionPage:
        scope = await self._workspace(principal, organization_id, None)
        rows, has_next = await self.sessions.list(scope, page, page_size)
        return api.AssistantSessionPage(
            items=[_summary(row) for row in rows], page=page, pageSize=page_size, hasNext=has_next
        )

    @override
    async def get_assistant_session(
        self, *, principal: AuthenticatedSession | None, organization_id: int, session_id: UUID
    ) -> api.AssistantSessionDetail:
        scope = await self._workspace(principal, organization_id, None)
        row = await self._session(principal, scope, session_id)
        return api.AssistantSessionDetail(
            session=_summary(row), turns=await self.sessions.turns(session_id)
        )

    @override
    async def get_assistant_turn(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        session_id: UUID,
        turn_id: UUID,
    ) -> api.AssistantSessionTurn:
        return snapshot(await self._turn(principal, organization_id, session_id, turn_id))

    @override
    async def subscribe_to_assistant_turn(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        session_id: UUID,
        turn_id: UUID,
        after: str | None,
        last_event_id: str | None,
    ) -> StreamingResponse:
        row = await self._turn(principal, organization_id, session_id, turn_id)
        try:
            cursor = int(last_event_id if last_event_id is not None else after or "0")
        except ValueError as error:
            raise HTTPException(422, "Invalid event cursor") from error

        async def check() -> object:
            scope = await self._workspace(principal, organization_id, None)
            return await self._session(principal, scope, session_id)

        return StreamingResponse(
            self.authorization.stream(stream_turn(self.sessions, row, cursor), principal, check),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    async def _workspace(
        self, principal: AuthenticatedSession | None, organization_id: int, project_id: int | None
    ) -> Workspace:
        member = await self.authorization.organization(principal, organization_id)
        user_id = member.user_id if member else self.settings.user_id_for(organization_id)
        if not self.settings.enabled or user_id is None:
            raise HTTPException(503, "Configure the local assistant user")
        try:
            return await self.access.workspace(user_id, organization_id, project_id)
        except PermissionError as error:
            raise HTTPException(403, str(error)) from error

    async def _session(
        self, principal: AuthenticatedSession | None, scope: Workspace, session_id: UUID
    ) -> AssistantSessionRow:
        try:
            row = await self.sessions.get(scope, session_id)
        except LookupError as error:
            raise HTTPException(404, str(error)) from error
        if row.project_id is not None and row.project_id != scope.project_id:
            await self._workspace(principal, scope.organization_id, row.project_id)
        return row

    async def _turn(
        self,
        principal: AuthenticatedSession | None,
        organization_id: int,
        session_id: UUID,
        turn_id: UUID,
    ) -> TurnRow:
        scope = await self._workspace(principal, organization_id, None)
        await self._session(principal, scope, session_id)
        try:
            return await self.sessions.turn(session_id, turn_id)
        except LookupError as error:
            raise HTTPException(404, str(error)) from error


def _summary(row: AssistantSessionRow) -> api.AssistantSession:
    return api.AssistantSession(
        sessionId=row.id,
        projectId=row.project_id,
        title=row.title,
        createdAt=row.created_at,
        updatedAt=row.updated_at,
    )
