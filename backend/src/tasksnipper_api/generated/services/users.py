"""Implement UsersService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Users from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from pydantic import EmailStr
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import UsersService


class Users(UsersService):
    """Implement the users operations."""

    async def create_user(
        self,
        *,
        idempotency_key: UUID | None,
        body: models.UserCreate,
    ) -> models.User | HTTPResult[models.User] | Response:
        """
        Handle POST /users.
        """
        raise NotImplementedError

    async def find_user_by_email(
        self,
        *,
        organization_id: int,
        email: EmailStr,
    ) -> models.User | HTTPResult[models.User] | Response:
        """
        Handle GET /users:by-email.
        """
        raise NotImplementedError
