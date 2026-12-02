"""Implement OrganizationsService of tasksnipper_api.generated.server.services; tasksnipper_api.generated.server.main imports Organizations from this module.

datamodel-code-generator wrote this module once, with a stub for each method, and never overwrites it. Generating the
server again updates the Protocol, so type checkers point at the methods to change.
"""

from __future__ import annotations

from uuid import UUID

from fastapi.responses import Response
from tasksnipper_api.generated import models
from tasksnipper_api.generated.server import HTTPResult
from tasksnipper_api.generated.server.services import OrganizationsService


class Organizations(OrganizationsService):
    """Implement the organizations operations."""

    async def list_organizations(
        self,
        *,
        page: int,
        page_size: int,
    ) -> models.OrganizationPage | HTTPResult[models.OrganizationPage] | Response:
        """
        Handle GET /organizations.
        """
        raise NotImplementedError

    async def create_organization(
        self,
        *,
        idempotency_key: UUID | None,
        body: models.OrganizationCreate,
    ) -> models.Organization | HTTPResult[models.Organization] | Response:
        """
        Handle POST /organizations.
        """
        raise NotImplementedError

    async def get_organization(
        self,
        *,
        organization_id: int,
    ) -> models.Organization | HTTPResult[models.Organization] | Response:
        """
        Handle GET /organizations/{organizationId}.
        """
        raise NotImplementedError

    async def update_organization(
        self,
        *,
        organization_id: int,
        body: models.OrganizationUpdate,
    ) -> models.Organization | HTTPResult[models.Organization] | Response:
        """
        Handle PATCH /organizations/{organizationId}.
        """
        raise NotImplementedError

    async def delete_organization(
        self,
        *,
        organization_id: int,
    ) -> None | HTTPResult[None] | Response:
        """
        Handle DELETE /organizations/{organizationId}.
        """
        raise NotImplementedError
