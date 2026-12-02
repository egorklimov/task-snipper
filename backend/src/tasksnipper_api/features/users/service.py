from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from tasksnipper_api.features.users.models import User, UserCreate
from tasksnipper_api.features.users.repository import (
    PostgresUserRepository,
)


class UserService:
    def __init__(self, repository: PostgresUserRepository) -> None:
        self.repository = repository

    @classmethod
    def from_engine(cls, engine: AsyncEngine) -> UserService:
        return cls(PostgresUserRepository(engine))

    async def get_user(self, user_id: int) -> User:
        user = await self.repository.get(user_id)
        if user is None:
            raise LookupError(f"User {user_id} was not found")
        return user

    async def require_organization_admin(self, user_id: int, organization_id: int) -> None:
        try:
            user = await self.get_user(user_id)
        except LookupError as error:
            raise PermissionError("Organization administrator access required") from error
        if user.organization_id != organization_id or "admin" not in user.roles:
            raise PermissionError("Organization administrator access required")

    async def find_user_by_email(self, organization_id: int, email: str) -> User:
        user = await self.repository.find_by_email(organization_id, email)
        if user is None:
            raise LookupError(f"User with email {email} was not found")
        return user

    async def import_person(
        self,
        organization_id: int,
        *,
        name: str,
        email: str,
        linked_id: int | None,
        session: AsyncSession,
    ) -> int:
        return await self.repository.import_person(
            organization_id, name=name, email=email, linked_id=linked_id, session=session
        )

    async def create_user(self, user: UserCreate, *, idempotency_key: UUID | None = None) -> User:
        return await self.repository.create(user, idempotency_key=idempotency_key)
