from dataclasses import dataclass
from datetime import datetime

from tasksnipper_api.access import Workspace


class InvalidCredentials(ValueError):
    pass


class InvitationConflict(ValueError):
    pass


@dataclass(frozen=True)
class Invitation:
    id: int
    email: str
    role: str
    expires_at: datetime
    target_user_id: int | None
    accepted_at: datetime | None = None
    revoked_at: datetime | None = None


@dataclass(frozen=True)
class Membership:
    user_id: int
    organization_id: int
    roles: list[str]

    @property
    def workspace(self) -> Workspace:
        return Workspace(self.user_id, self.organization_id)
