from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import aclosing

from fastapi import HTTPException

from tasksnipper_api.access import Workspace
from tasksnipper_api.features.auth.authorization.repository import AuthorizationRepository
from tasksnipper_api.features.auth.models import Membership
from tasksnipper_api.features.auth.service import AuthenticatedSession, AuthService


class Authorization:
    def __init__(self, repository: AuthorizationRepository, auth: AuthService) -> None:
        self.repository = repository
        self.auth = auth

    async def memberships(self, account_id: int) -> list[Membership]:
        return await self.repository.memberships(account_id)

    async def organization(
        self,
        session: AuthenticatedSession | None,
        org: int,
        *,
        admin: bool = False,
    ) -> Membership | None:
        if session is None:
            return None
        member = await self.repository.organization(session.account_id, org, admin=admin)
        if member is None:
            raise HTTPException(403, "Organization access required")
        return member

    async def project(
        self,
        session: AuthenticatedSession | None,
        project: int,
        *,
        admin: bool = False,
    ) -> Workspace | None:
        if session is None:
            return None
        workspace = await self.repository.project(session.account_id, project, admin=admin)
        if workspace is None:
            raise HTTPException(404, "Project not found")
        return workspace

    async def issue(
        self,
        session: AuthenticatedSession | None,
        issue: int,
        *,
        write: bool = False,
    ) -> Workspace | None:
        if session is None:
            return None
        workspace = await self.repository.issue(session.account_id, issue, write=write)
        if workspace is None:
            raise HTTPException(404, "Issue not found")
        return workspace

    async def issue_exists(self, issue: int) -> bool:
        return await self.repository.issue_exists(issue)

    async def any_admin(self, session: AuthenticatedSession | None) -> None:
        if session is not None and not any(
            "admin" in membership.roles for membership in await self.memberships(session.account_id)
        ):
            raise HTTPException(403, "Organization administrator access required")

    async def stream(
        self,
        events: AsyncGenerator[str],
        session: AuthenticatedSession | None,
        check: Callable[[], Awaitable[object]],
    ) -> AsyncGenerator[str]:
        async with aclosing(events):
            async for event in events:
                if session is not None:
                    if not await self.auth.session_is_active(session):
                        return
                    try:
                        await check()
                    except HTTPException as error:
                        if error.status_code in {401, 403, 404, 503}:
                            return
                        raise
                yield event
