from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Organization:
    id: int
    title: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class OrganizationCreate:
    title: str


@dataclass(frozen=True)
class OrganizationUpdate:
    title: str


class IdempotencyKeyConflict(Exception):
    """An organization creation key was reused with a different title."""
