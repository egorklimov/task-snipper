from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Comment:
    id: int
    issue_id: int
    author_id: int | None
    body: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class CommentCreate:
    issue_id: int
    body: str
    author_id: int | None = None


@dataclass(frozen=True)
class CommentUpdate:
    body: str
