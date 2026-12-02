"""HTTP handlers for issue links."""

from typing import override

from fastapi import HTTPException

from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.issues.links.models import InvalidIssueLink, IssueLinkCreate
from tasksnipper_api.features.issues.links.service import IssueLinkService
from tasksnipper_api.generated import models as api_models
from tasksnipper_api.generated.server.services import IssueLinksService


class IssueLinksController(IssueLinksService[AuthenticatedSession | None]):
    def __init__(self, service: IssueLinkService, authorization: Authorization) -> None:
        self.authorization = authorization
        self.service = service

    @override
    async def link_issues(
        self,
        *,
        principal: AuthenticatedSession | None,
        issue_id: int,
        body: api_models.IssuesIssueIdLinksPostRequest,
    ) -> None:
        await self.authorization.issue(principal, issue_id, write=True)
        await self.authorization.issue(principal, body.target_issue_id)
        try:
            await self.service.link_issues(
                IssueLinkCreate(
                    source_issue_id=issue_id,
                    target_issue_id=body.target_issue_id,
                    link_type=body.link_type,
                    comment=body.comment,
                )
            )
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except InvalidIssueLink as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
