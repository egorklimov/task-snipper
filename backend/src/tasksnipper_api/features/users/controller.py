"""HTTP handlers for users."""

from __future__ import annotations

from typing import override
from uuid import UUID

from fastapi import HTTPException
from pydantic import AnyUrl, EmailStr

from tasksnipper_api.features.auth.authorization import Authorization
from tasksnipper_api.features.auth.service import AuthenticatedSession
from tasksnipper_api.features.users.models import User, UserCreate
from tasksnipper_api.features.users.repository import UserIdempotencyKeyConflict
from tasksnipper_api.features.users.service import UserService
from tasksnipper_api.generated import models as api_models
from tasksnipper_api.generated.server.services import UsersService


class UsersController(UsersService[AuthenticatedSession | None]):
    """Implement the users operations."""

    def __init__(self, service: UserService, authorization: Authorization) -> None:
        self.authorization = authorization
        self.service = service

    @override
    async def create_user(
        self,
        *,
        principal: AuthenticatedSession | None,
        body: api_models.UserCreate,
        idempotency_key: UUID | None = None,
    ) -> api_models.User:
        await self.authorization.organization(principal, body.organization_id, admin=True)
        user = UserCreate(
            organization_id=body.organization_id,
            name=body.name,
            email=str(body.email),
            avatar_url=str(body.avatar_url) if body.avatar_url else None,
            account_type=body.account_type.value,
            roles=tuple(body.roles or ()),
        )
        try:
            saved_user = await self.service.create_user(user, idempotency_key=idempotency_key)
        except UserIdempotencyKeyConflict as error:
            raise HTTPException(
                status_code=409,
                detail="Idempotency-Key has already been used with a different payload.",
            ) from error
        return _to_api_user(saved_user)

    @override
    async def find_user_by_email(
        self,
        *,
        principal: AuthenticatedSession | None,
        organization_id: int,
        email: EmailStr,
    ) -> api_models.User:
        await self.authorization.organization(principal, organization_id, admin=True)
        try:
            user = await self.service.find_user_by_email(organization_id, str(email))
        except LookupError as error:
            raise HTTPException(status_code=404, detail="User not found") from error
        return _to_api_user(user)


def _to_api_user(user: User) -> api_models.User:
    return api_models.User(
        id=user.id,
        organizationId=user.organization_id,
        name=user.name,
        email=user.email,
        avatarUrl=AnyUrl(user.avatar_url) if user.avatar_url else None,
        accountType=api_models.AccountType(user.account_type),
        roles=list(user.roles),
    )
