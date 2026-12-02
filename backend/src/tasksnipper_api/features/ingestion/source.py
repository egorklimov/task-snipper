from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from pydantic import BaseModel


class SourceOrganization(BaseModel):
    id: str
    name: str


class SourceUser(BaseModel):
    id: str
    name: str
    email: str


class SourceProject(BaseModel):
    id: str
    name: str
    member_ids: list[str]


class SourceIssue(BaseModel):
    id: str
    title: str
    description: str
    status: str
    created_at: datetime
    updated_at: datetime
    reporter_id: str
    assignee_id: str | None


@dataclass(frozen=True)
class Page[T]:
    items: Sequence[T]
    next_token: str | None


class SourceUnavailable(RuntimeError):
    pass


class SourceMissing(LookupError):
    pass


class InvalidPageToken(ValueError):
    pass


class Tracker(Protocol):
    async def organizations(self, size: int, token: str | None) -> Page[SourceOrganization]: ...
    async def users(
        self, organization_id: str, size: int, token: str | None
    ) -> Page[SourceUser]: ...
    async def projects(
        self, organization_id: str, size: int, token: str | None
    ) -> Page[SourceProject]: ...
    async def issues(
        self, organization_id: str, project_id: str, size: int, token: str | None
    ) -> Page[SourceIssue]: ...
