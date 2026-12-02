from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Issue:
    id: int
    project_id: int
    short_id: str
    title: str
    description: str
    status: str
    created_at: datetime
    updated_at: datetime
    manual_tags: tuple[str, ...] = ()
    automatic_tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProjectIssueProgress:
    counts_by_status: dict[str, int]
    recently_updated: list[Issue]


class IssueConflict(ValueError):
    pass


@dataclass(frozen=True)
class IssueCreate:
    project_id: int
    title: str
    description: str
    creator_id: int | None = None
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ImportedIssue:
    title: str
    description: str
    status: str
    creator_id: int
    assignee_id: int | None
    created_at: datetime
    updated_at: datetime
    linked_id: int | None = None


@dataclass(frozen=True)
class IssueUpdate:
    title: str | None = None
    description: str | None = None
    tags: tuple[str, ...] | None = None


@dataclass(frozen=True)
class IssueStatusChange:
    status: str
