from datetime import datetime
from urllib.parse import quote

import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator

from tasksnipper_api.features.ingestion.limiter import ProviderLimiter, ProviderQuotaExceeded
from tasksnipper_api.features.ingestion.source import (
    InvalidPageToken,
    Page,
    SourceIssue,
    SourceMissing,
    SourceOrganization,
    SourceProject,
    SourceUnavailable,
    SourceUser,
)


class JiraUser(SourceUser):
    id: str = Field(validation_alias="accountId")
    name: str = Field(validation_alias="displayName")
    email: str = Field(validation_alias="emailAddress")


class JiraProject(SourceProject):
    member_ids: list[str] = Field(validation_alias="memberAccountIds")


class JiraIssue(SourceIssue):
    title: str = Field(validation_alias="summary")
    created_at: datetime = Field(validation_alias="created")
    updated_at: datetime = Field(validation_alias="updated")
    reporter_id: str = Field(validation_alias="reporterAccountId")
    assignee_id: str | None = Field(validation_alias="assigneeAccountId")

    @field_validator("status")
    @classmethod
    def translate_status(cls, status: str) -> str:
        return {
            "To Do": "open",
            "In Progress": "in_progress",
            "In Review": "in_review",
            "Done": "done",
        }.get(status, status)


class JiraPage(BaseModel):
    values: list[dict[str, object]]
    total: int


class JiraClient:
    def __init__(
        self,
        client: httpx.AsyncClient,
        limiter: ProviderLimiter,
        account: str,
    ) -> None:
        self.client = client
        self.limiter = limiter
        self.account = account

    async def organizations(self, size: int, token: str | None) -> Page[SourceOrganization]:
        return await self._page("/organizations", size, token, SourceOrganization)

    async def users(self, organization_id: str, size: int, token: str | None) -> Page[SourceUser]:
        return await self._page(
            f"/organizations/{quote(organization_id, safe='')}/users", size, token, JiraUser
        )

    async def projects(
        self, organization_id: str, size: int, token: str | None
    ) -> Page[SourceProject]:
        return await self._page(
            f"/organizations/{quote(organization_id, safe='')}/projects", size, token, JiraProject
        )

    async def issues(
        self, organization_id: str, project_id: str, size: int, token: str | None
    ) -> Page[SourceIssue]:
        path = (
            f"/organizations/{quote(organization_id, safe='')}"
            f"/projects/{quote(project_id, safe='')}/issues"
        )
        return await self._page(path, size, token, JiraIssue)

    async def _page[T: BaseModel](
        self,
        path: str,
        size: int,
        token: str | None,
        model: type[T],
    ) -> Page[T]:
        try:
            offset = int(token) if token is not None else 0
            if offset < 0:
                raise ValueError
        except ValueError as error:
            raise InvalidPageToken("Invalid Jira page token") from error

        async def send() -> httpx.Response:
            response = await self.client.get(
                path,
                params={"startAt": offset, "maxResults": size},
                headers={"X-Mock-Account": self.account},
            )
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After", "1")
                raise ProviderQuotaExceeded(
                    int(retry_after) * 1000 if retry_after.isdecimal() else 1000
                )
            return response

        try:
            response = await self.limiter.request(send)
            if response.status_code == 404:
                raise SourceMissing("Resource not found in Jira")
            response.raise_for_status()
            page = JiraPage.model_validate_json(response.content)
            items = [model.model_validate(value) for value in page.values]
        except (httpx.HTTPError, ValidationError) as error:
            raise SourceUnavailable("Jira request failed") from error
        next_offset = offset + len(page.values)
        return Page(items, str(next_offset) if page.values and next_offset < page.total else None)
