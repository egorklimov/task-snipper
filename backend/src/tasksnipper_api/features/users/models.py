from dataclasses import dataclass


@dataclass(frozen=True)
class UserCreate:
    organization_id: int
    name: str
    email: str
    account_type: str
    roles: tuple[str, ...]
    avatar_url: str | None = None


@dataclass(frozen=True, kw_only=True)
class User(UserCreate):
    id: int
