from typing import override

from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from tasksnipper_api.event_stream import EventStream
from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.issues.updates.models import IssueEvent
from tasksnipper_api.generated.server.services import IssueUpdatesService


class IssueUpdatesController(IssueUpdatesService[AuthenticatedSession | None]):
    def __init__(self, updates: EventStream[IssueEvent], authorization: Authorization) -> None:
        self.updates = updates
        self.authorization = authorization

    @override
    async def subscribe_to_issue_events(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
    ) -> StreamingResponse:
        async def check() -> object:
            return await self.authorization.organization(principal, organization_id)

        async def allows(event: IssueEvent) -> bool:
            try:
                if event.event_type != "issue.deleted":
                    try:
                        await self.authorization.issue(principal, event.issue_id)
                    except HTTPException as error:
                        if error.status_code != 404 or await self.authorization.issue_exists(
                            event.issue_id
                        ):
                            raise
                    else:
                        return True
                workspace = await self.authorization.project(principal, event.project_id)
                return (
                    workspace is not None
                    and event.audience is not None
                    and (not event.audience or workspace.user_id in event.audience)
                )
            except HTTPException as error:
                if error.status_code == 404:
                    return False
                raise

        await check()
        events = self.updates.subscribe(organization_id, allows=allows if principal else None)
        return StreamingResponse(
            self.authorization.stream(events, principal, check),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
