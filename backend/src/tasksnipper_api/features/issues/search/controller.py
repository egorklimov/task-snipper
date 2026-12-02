from typing import override

from fastapi import HTTPException

from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.issues.search.queue import EmbeddingQueue, IndexCoverage
from tasksnipper_api.features.users.service import UserService
from tasksnipper_api.generated.models import IssueIndexState, IssueIndexStatus
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import IssueSearchService
from tasksnipper_api.settings import AssistantSettings


class IssueSearchController(IssueSearchService[AuthenticatedSession | None]):
    def __init__(
        self,
        settings: AssistantSettings,
        users: UserService,
        queue: EmbeddingQueue,
        authorization: Authorization,
    ) -> None:
        self.authorization = authorization
        self.settings = settings
        self.users = users
        self.queue = queue

    @override
    async def get_issue_index_status(
        self, *, principal: AuthenticatedSession | None, organization_id: int
    ) -> HTTPResult[IssueIndexStatus]:
        member = await self.authorization.organization(principal, organization_id, admin=True)
        user_id = member.user_id if member else self.settings.user_id_for(organization_id)
        if user_id is None:
            raise HTTPException(503, "Configure the local assistant user")
        try:
            await self.users.require_organization_admin(user_id, organization_id)
        except PermissionError as error:
            raise HTTPException(403, str(error)) from error

        coverage = await self.queue.organization_coverage(organization_id)
        return HTTPResult(
            status_code=200,
            body=IssueIndexStatus(
                model=self.settings.embedding_model,
                state=self._state(coverage),
                totalIssues=coverage.total,
                indexedIssues=coverage.indexed,
                pendingIssues=coverage.pending,
                failedIssues=coverage.failed,
            ),
            headers={"Cache-Control": "no-store"},
        )

    def _state(self, coverage: IndexCoverage) -> IssueIndexState:
        if not self.settings.enabled:
            return IssueIndexState.disabled
        if not coverage.total:
            return IssueIndexState.empty
        if coverage.pending:
            return IssueIndexState.indexing
        if coverage.failed:
            return IssueIndexState.needs_attention
        return IssueIndexState.ready
