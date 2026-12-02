from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Project:
    id: int
    organization_id: int
    title: str
    description: str
    created_at: datetime
    updated_at: datetime
    allowed_tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProjectCreate:
    organization_id: int
    title: str
    description: str
    allowed_tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProjectUpdate:
    title: str | None = None
    description: str | None = None
    allowed_tags: tuple[str, ...] | None = None


class ProjectIdempotencyKeyConflict(Exception):
    """A project creation key was reused with a different payload."""


class ProjectOrganizationNotFound(Exception):
    """The organization specified for project creation does not exist."""
